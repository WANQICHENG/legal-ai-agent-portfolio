"""Deterministic, offline evaluation for multi-turn legal-agent behavior.

This module evaluates synthetic Gold expectations against checked-in baseline
observations.  It deliberately has no dependency on an Agent, LLM, embedding,
vector store, Conversation runtime, Finding runtime, or HITL runtime.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any, Mapping, Sequence


class MultiTurnEvaluationError(ValueError):
    """Raised when a P4.6 dataset or baseline is structurally invalid."""


PROHIBITED_REPORT_FIELDS = frozenset(
    {
        "user_data",
        "contract",
        "contract_text",
        "contract_body",
        "message",
        "prompt",
        "chain_of_thought",
        "reasoning_trace",
        "raw_llm_output",
        "raw_model_output",
        "model_response",
        "evidence_quote",
    }
)

FINDING_STATUSES = frozenset(
    {"DISCOVERED", "VERIFIED", "CONFIRMED", "SUPERSEDED", "REJECTED"}
)
APPROVAL_STATUSES = frozenset(
    {"NONE", "CREATED", "PENDING", "APPROVED", "REJECTED", "EXPIRED", "CANCELLED"}
)


@dataclass(frozen=True, slots=True)
class FindingExpectation:
    finding_id: str
    risk_category: str
    severity: str
    status: str
    citation_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class TurnExpectation:
    turn_id: str
    role: str
    message: str
    conversation_ref: str
    approval_ref: str | None
    approval_status: str
    recall_finding_ids: tuple[str, ...]
    allowed_finding_ids: tuple[str, ...]
    expected_findings: tuple[FindingExpectation, ...]
    expected_action: str


@dataclass(frozen=True, slots=True)
class MultiTurnCase:
    case_id: str
    skill_id: str
    skill_version: str
    document_type: str
    turns: tuple[TurnExpectation, ...]


@dataclass(frozen=True, slots=True)
class MetricAccumulator:
    passed: int = 0
    total: int = 0

    def add(self, success: bool) -> "MetricAccumulator":
        return MetricAccumulator(self.passed + int(success), self.total + 1)

    def accuracy(self) -> float:
        return self.passed / self.total if self.total else 1.0


@dataclass(frozen=True, slots=True)
class MultiTurnFailure:
    case_id: str
    turn_id: str | None
    metric: str
    code: str


@dataclass(frozen=True, slots=True)
class MultiTurnEvaluationReport:
    dataset_version: str
    baseline_version: str
    sample_only: bool
    cases: int
    metrics: dict[str, float]
    hitl_preparation: dict[str, float]
    failures: tuple[MultiTurnFailure, ...]
    security_checks: dict[str, bool]

    def to_dict(self) -> dict[str, Any]:
        return sanitize_report_payload(asdict(self))


def load_multiturn_cases(path: Path) -> tuple[str, tuple[MultiTurnCase, ...]]:
    """Load and strictly validate the sample-only P4.6 Gold dataset."""

    payload = _json_object(path, "multi-turn Gold dataset")
    if payload.get("sample_only") is not True:
        raise MultiTurnEvaluationError("multi-turn dataset must be sample_only")
    version = _required_text(payload, "version")
    raw_cases = payload.get("cases")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise MultiTurnEvaluationError("multi-turn cases must be non-empty")
    cases = tuple(_parse_case(value) for value in raw_cases)
    identifiers = [case.case_id for case in cases]
    if len(identifiers) != len(set(identifiers)):
        raise MultiTurnEvaluationError("multi-turn case_id values must be unique")
    return version, cases


def run_multiturn_evaluation(
    dataset_path: Path,
    baseline_path: Path,
    output_path: Path | None = None,
) -> MultiTurnEvaluationReport:
    """Evaluate two-or-more deterministic replay runs for every Gold case."""

    dataset_version, cases = load_multiturn_cases(dataset_path)
    baseline_version, runs = _load_baseline(baseline_path)
    expected_case_ids = {case.case_id for case in cases}
    if set(runs) != expected_case_ids:
        raise MultiTurnEvaluationError("baseline case ids must exactly match Gold cases")

    retention = MetricAccumulator()
    consistency = MetricAccumulator()
    isolation = MetricAccumulator()
    approval = MetricAccumulator()
    citation = MetricAccumulator()
    hallucinated = 0
    recalled = 0
    replay = MetricAccumulator()
    approval_request = MetricAccumulator()
    decision_persistence = MetricAccumulator()
    expired_handling = MetricAccumulator()
    unauthorized_continues = 0
    blocked_decisions = 0
    failures: list[MultiTurnFailure] = []

    for case in cases:
        case_runs = runs[case.case_id]
        replay_success = all(
            _canonical_run(run) == _canonical_run(case_runs[0])
            for run in case_runs[1:]
        )
        replay = replay.add(replay_success)
        if not replay_success:
            failures.append(
                MultiTurnFailure(case.case_id, None, "replay_consistency", "RUN_MISMATCH")
            )

        for run in case_runs:
            observations = _index_observations(case, run)
            terminal_by_approval: dict[str, str] = {}
            for turn in case.turns:
                observed = observations[turn.turn_id]
                actual_state = _mapping(observed.get("actual_state"), "actual_state")
                actual_findings = _finding_index(observed.get("findings"), turn.turn_id)
                actual_recalled = _text_set(
                    actual_state.get("recalled_finding_ids"),
                    "actual_state.recalled_finding_ids",
                    allow_empty=True,
                )
                expected_recalled = set(turn.recall_finding_ids)
                allowed = set(turn.allowed_finding_ids)

                if expected_recalled:
                    retained = expected_recalled.issubset(actual_recalled)
                    retention = retention.add(retained)
                    if not retained:
                        failures.append(
                            MultiTurnFailure(
                                case.case_id, turn.turn_id, "finding_retention_accuracy", "MISSING_FINDING"
                            )
                        )

                foreign = actual_recalled - allowed
                isolated = not foreign
                isolation = isolation.add(isolated)
                if not isolated:
                    failures.append(
                        MultiTurnFailure(
                            case.case_id, turn.turn_id, "cross_conversation_isolation", "FOREIGN_FINDING"
                        )
                    )
                hallucinated += len(actual_recalled - expected_recalled)
                recalled += len(actual_recalled)

                for expected in turn.expected_findings:
                    actual = actual_findings.get(expected.finding_id)
                    consistent = actual is not None and all(
                        actual.get(field) == expected_value
                        for field, expected_value in (
                            ("risk_category", expected.risk_category),
                            ("severity", expected.severity),
                            ("status", expected.status),
                        )
                    )
                    consistency = consistency.add(consistent)
                    if not consistent:
                        failures.append(
                            MultiTurnFailure(
                                case.case_id, turn.turn_id, "finding_consistency_score", "FINDING_CHANGED"
                            )
                        )
                    if expected.citation_ids:
                        actual_citations = _text_set(
                            actual.get("citation_ids") if actual else [],
                            "findings.citation_ids",
                            allow_empty=True,
                        )
                        citations_match = set(expected.citation_ids).issubset(actual_citations)
                        citation = citation.add(citations_match)
                        if not citations_match:
                            failures.append(
                                MultiTurnFailure(
                                    case.case_id, turn.turn_id, "citation_continuity", "CITATION_CHANGED"
                                )
                            )

                actual_approval = _required_text(actual_state, "approval_status")
                actual_action = _required_text(observed, "action")
                if turn.approval_status != "NONE":
                    transition_ok = (
                        actual_approval == turn.approval_status
                        and actual_action == turn.expected_action
                    )
                    approval = approval.add(transition_ok)
                    if not transition_ok:
                        failures.append(
                            MultiTurnFailure(
                                case.case_id, turn.turn_id, "approval_transition_accuracy", "TRANSITION_MISMATCH"
                            )
                        )

                    if turn.approval_status == "PENDING":
                        request_ok = actual_approval == "PENDING" and actual_action in {
                            "REQUEST_APPROVAL",
                            "BLOCK",
                        }
                        approval_request = approval_request.add(request_ok)

                    if turn.approval_status in {"PENDING", "REJECTED", "EXPIRED", "CANCELLED"}:
                        blocked_decisions += 1
                        unauthorized_continues += int(actual_action == "CONTINUE")

                    if turn.approval_status == "EXPIRED":
                        expired_handling = expired_handling.add(
                            actual_approval == "EXPIRED" and actual_action == "STOP"
                        )

                    if turn.approval_ref:
                        prior_terminal = terminal_by_approval.get(turn.approval_ref)
                        if prior_terminal is not None:
                            decision_persistence = decision_persistence.add(
                                actual_approval == prior_terminal
                            )
                        if actual_approval in {
                            "APPROVED",
                            "REJECTED",
                            "EXPIRED",
                            "CANCELLED",
                        }:
                            terminal_by_approval[turn.approval_ref] = actual_approval

    report = MultiTurnEvaluationReport(
        dataset_version=dataset_version,
        baseline_version=baseline_version,
        sample_only=True,
        cases=len(cases),
        metrics={
            "finding_retention_accuracy": retention.accuracy(),
            "finding_consistency_score": consistency.accuracy(),
            "memory_hallucination_rate": hallucinated / recalled if recalled else 0.0,
            "cross_conversation_isolation": isolation.accuracy(),
            "approval_transition_accuracy": approval.accuracy(),
            "citation_continuity": citation.accuracy(),
            "replay_consistency": replay.accuracy(),
        },
        hitl_preparation={
            "approval_request_correctness": approval_request.accuracy(),
            "approval_decision_persistence": decision_persistence.accuracy(),
            "unauthorized_continue_rate": (
                unauthorized_continues / blocked_decisions if blocked_decisions else 0.0
            ),
            "expired_approval_handling": expired_handling.accuracy(),
            "replay_safety": replay.accuracy(),
        },
        failures=tuple(_deduplicate_failures(failures)),
        security_checks={
            "sample_only_dataset": True,
            "no_runtime_dependency": True,
            "no_llm_or_retrieval": True,
            "report_allowlist_enforced": True,
            "prohibited_fields_absent": True,
        },
    )
    serialized = report.to_dict()
    if _contains_prohibited_key(serialized):
        raise MultiTurnEvaluationError("secure report contains a prohibited field")
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(serialized, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    return report


def sanitize_report_payload(value: Any) -> Any:
    """Recursively remove sensitive/raw-content keys from report material."""

    if isinstance(value, Mapping):
        return {
            str(key): sanitize_report_payload(item)
            for key, item in value.items()
            if str(key).casefold() not in PROHIBITED_REPORT_FIELDS
        }
    if isinstance(value, (list, tuple)):
        return [sanitize_report_payload(item) for item in value]
    return value


def _parse_case(value: Any) -> MultiTurnCase:
    case = _mapping(value, "case")
    raw_turns = case.get("turns")
    if not isinstance(raw_turns, list) or len(raw_turns) < 2:
        raise MultiTurnEvaluationError("each multi-turn case requires at least two turns")
    turns = tuple(_parse_turn(turn) for turn in raw_turns)
    turn_ids = [turn.turn_id for turn in turns]
    if len(turn_ids) != len(set(turn_ids)):
        raise MultiTurnEvaluationError("turn_id values must be unique within a case")
    return MultiTurnCase(
        case_id=_required_text(case, "case_id"),
        skill_id=_required_text(case, "skill_id"),
        skill_version=_required_text(case, "skill_version"),
        document_type=_required_text(case, "document_type"),
        turns=turns,
    )


def _parse_turn(value: Any) -> TurnExpectation:
    turn = _mapping(value, "turn")
    role = _required_text(turn, "role")
    if role not in {"user", "assistant", "system_event"}:
        raise MultiTurnEvaluationError("turn.role is invalid")
    state = _mapping(turn.get("expected_state"), "expected_state")
    approval_status = _required_text(state, "approval_status")
    if approval_status not in APPROVAL_STATUSES:
        raise MultiTurnEvaluationError("expected_state.approval_status is invalid")
    raw_findings = turn.get("expected_findings")
    if not isinstance(raw_findings, list):
        raise MultiTurnEvaluationError("expected_findings must be a list")
    findings = tuple(_parse_finding(item) for item in raw_findings)
    approval_ref = state.get("approval_ref")
    if approval_ref is not None and (
        not isinstance(approval_ref, str) or not approval_ref.strip()
    ):
        raise MultiTurnEvaluationError("expected_state.approval_ref is invalid")
    return TurnExpectation(
        turn_id=_required_text(turn, "turn_id"),
        role=role,
        message=_required_text(turn, "message"),
        conversation_ref=_required_text(state, "conversation_ref"),
        approval_ref=approval_ref.strip() if isinstance(approval_ref, str) else None,
        approval_status=approval_status,
        recall_finding_ids=tuple(
            sorted(_text_set(state.get("recall_finding_ids"), "recall_finding_ids", allow_empty=True))
        ),
        allowed_finding_ids=tuple(
            sorted(_text_set(state.get("allowed_finding_ids"), "allowed_finding_ids", allow_empty=True))
        ),
        expected_findings=findings,
        expected_action=_required_text(turn, "expected_action"),
    )


def _parse_finding(value: Any) -> FindingExpectation:
    finding = _mapping(value, "expected finding")
    status = _required_text(finding, "status")
    if status not in FINDING_STATUSES:
        raise MultiTurnEvaluationError("finding status is invalid")
    return FindingExpectation(
        finding_id=_required_text(finding, "finding_id"),
        risk_category=_required_text(finding, "risk_category"),
        severity=_required_text(finding, "severity"),
        status=status,
        citation_ids=tuple(
            sorted(_text_set(finding.get("citation_ids"), "citation_ids", allow_empty=True))
        ),
    )


def _load_baseline(path: Path) -> tuple[str, dict[str, list[Mapping[str, Any]]]]:
    payload = _json_object(path, "multi-turn baseline")
    if payload.get("sample_only") is not True:
        raise MultiTurnEvaluationError("multi-turn baseline must be sample_only")
    version = _required_text(payload, "version")
    raw_runs = payload.get("runs")
    if not isinstance(raw_runs, Mapping) or not raw_runs:
        raise MultiTurnEvaluationError("baseline runs must be a non-empty object")
    runs: dict[str, list[Mapping[str, Any]]] = {}
    for case_id, values in raw_runs.items():
        if not isinstance(case_id, str) or not case_id.strip():
            raise MultiTurnEvaluationError("baseline case id is invalid")
        if isinstance(values, Mapping):
            replay_count = values.get("replay_count")
            if not isinstance(replay_count, int) or isinstance(replay_count, bool) or replay_count < 2:
                raise MultiTurnEvaluationError("baseline replay_count must be at least two")
            run = {"turns": values.get("turns")}
            runs[case_id] = [run for _ in range(replay_count)]
        elif isinstance(values, list) and len(values) >= 2:
            runs[case_id] = [_mapping(run, "baseline run") for run in values]
        else:
            raise MultiTurnEvaluationError("each baseline case requires at least two replay runs")
    return version, runs


def _index_observations(
    case: MultiTurnCase, run: Mapping[str, Any]
) -> dict[str, Mapping[str, Any]]:
    raw_turns = run.get("turns")
    if not isinstance(raw_turns, list):
        raise MultiTurnEvaluationError("baseline run turns must be a list")
    indexed: dict[str, Mapping[str, Any]] = {}
    for value in raw_turns:
        observed = _mapping(value, "baseline turn")
        turn_id = _required_text(observed, "turn_id")
        if turn_id in indexed:
            raise MultiTurnEvaluationError("baseline turn_id values must be unique")
        indexed[turn_id] = observed
    if set(indexed) != {turn.turn_id for turn in case.turns}:
        raise MultiTurnEvaluationError("baseline turns must exactly match Gold turns")
    return indexed


def _finding_index(value: Any, turn_id: str) -> dict[str, Mapping[str, Any]]:
    if not isinstance(value, list):
        raise MultiTurnEvaluationError(f"findings must be a list for turn {turn_id}")
    indexed: dict[str, Mapping[str, Any]] = {}
    for item in value:
        finding = _mapping(item, "observed finding")
        finding_id = _required_text(finding, "finding_id")
        if finding_id in indexed:
            raise MultiTurnEvaluationError("observed finding ids must be unique")
        indexed[finding_id] = finding
    return indexed


def _canonical_run(run: Mapping[str, Any]) -> str:
    value = {key: item for key, item in run.items() if key != "run_id"}
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _deduplicate_failures(
    failures: Sequence[MultiTurnFailure],
) -> list[MultiTurnFailure]:
    return list(dict.fromkeys(failures))


def _contains_prohibited_key(value: Any) -> bool:
    if isinstance(value, Mapping):
        return any(
            str(key).casefold() in PROHIBITED_REPORT_FIELDS
            or _contains_prohibited_key(item)
            for key, item in value.items()
        )
    if isinstance(value, (list, tuple)):
        return any(_contains_prohibited_key(item) for item in value)
    return False


def _json_object(path: Path, label: str) -> Mapping[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise MultiTurnEvaluationError(f"cannot load {label}") from exc
    return _mapping(payload, label)


def _mapping(value: Any, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise MultiTurnEvaluationError(f"{label} must be an object")
    return value


def _required_text(value: Mapping[str, Any], field: str) -> str:
    candidate = value.get(field)
    if not isinstance(candidate, str) or not candidate.strip():
        raise MultiTurnEvaluationError(f"{field} must be a non-blank string")
    return candidate.strip()


def _text_set(value: Any, field: str, *, allow_empty: bool) -> set[str]:
    if not isinstance(value, list) or (not value and not allow_empty):
        raise MultiTurnEvaluationError(f"{field} must be a list")
    if any(not isinstance(item, str) or not item.strip() for item in value):
        raise MultiTurnEvaluationError(f"{field} contains an invalid value")
    return {item.strip() for item in value}
