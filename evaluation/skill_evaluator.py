"""Deterministic, sample-only benchmark for N5.3 Legal Skill execution."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from app.agent_core.nodes.skill_selection import SkillSelectionNode
from app.agent_core.profiles import COMMERCIAL_LEGAL_REVIEW_PROFILE
from app.agent_core.schemas import AgentPlan, AgentRuntimeContext
from app.agent_core.state import create_agent_state
from legal_skills.models import ContractEvidenceFragment
from legal_skills.service import LegalSkillExecutionService, build_default_execution_service

from .skill_models import (
    SkillBenchmarkReport,
    SkillEvaluationError,
    SkillEvaluationResult,
    SkillGoldCase,
    load_skill_gold_cases,
)


def load_sample_fixtures(directory: Path) -> dict[str, ContractEvidenceFragment]:
    path = directory / "fixtures.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SkillEvaluationError("cannot read sample Skill fixtures") from exc
    if not isinstance(payload, dict) or payload.get("sample_only") is not True:
        raise SkillEvaluationError("Skill fixtures must be marked sample_only")
    raw_fixtures = payload.get("fixtures")
    if not isinstance(raw_fixtures, list) or not raw_fixtures:
        raise SkillEvaluationError("Skill fixtures must be a non-empty list")
    fixtures: dict[str, ContractEvidenceFragment] = {}
    for item in raw_fixtures:
        if not isinstance(item, dict):
            raise SkillEvaluationError("Skill fixture must be an object")
        fixture_id = item.get("fixture_id")
        evidence_id = item.get("evidence_id")
        quote = item.get("quote")
        if not isinstance(fixture_id, str) or not fixture_id.strip() or not isinstance(evidence_id, str) or not isinstance(quote, str):
            raise SkillEvaluationError("Skill fixture fields are invalid")
        if fixture_id in fixtures:
            raise SkillEvaluationError("Skill fixture_id values must be unique")
        fixtures[fixture_id] = ContractEvidenceFragment(evidence_id=evidence_id, quote=quote)
    return fixtures


class SkillEvaluator:
    """Evaluate Selection + Executor behavior with no Agent API or LLM call."""

    def __init__(self, service: LegalSkillExecutionService | None = None, selector: SkillSelectionNode | None = None) -> None:
        self._service = service or build_default_execution_service()
        self._selector = selector or SkillSelectionNode()

    def evaluate_case(self, case: SkillGoldCase, *, fixtures: dict[str, ContractEvidenceFragment]) -> SkillEvaluationResult:
        evidence = tuple(self._resolve_reference(reference.fixture_id, reference.evidence_id, fixtures) for reference in case.input_evidence)
        state = create_agent_state(
            runtime=AgentRuntimeContext(
                run_id=f"skill-eval-{case.case_id}",
                user_id=1,
                document_id="sample-skill-fixture",
                skill=COMMERCIAL_LEGAL_REVIEW_PROFILE.name,
            ),
            question=case.selection_question,
            skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
        )
        state["plan"] = AgentPlan(
            intent="contract_review",
            party_role=None,
            jurisdiction="中国",
            review_scope=[case.review_scope],
            assumptions=[],
            missing_context=[],
            steps=[],
        )
        selection_update = asyncio.run(self._selector.select(state))
        selected_skill = selection_update["selected_skill"]
        if selected_skill is not None and not isinstance(selected_skill, str):
            raise SkillEvaluationError("Skill selector returned an invalid value")
        if selected_skill is None:
            actual_risks: set[str] = set()
            actual_evidence_ids: set[str] = set()
            status = "selection_failed"
        else:
            result = self._service.execute(selected_skill, contract_evidence=evidence)
            actual_risks = {item.risk_category for item in result.risk_items}
            actual_evidence_ids = {evidence_id for item in result.risk_items for evidence_id in item.evidence_ids}
            status = "passed" if selected_skill == case.skill_id else "wrong_skill"
        selection_score = int(selected_skill == case.skill_id)
        risk_score = int(set(case.expected_risk_types).issubset(actual_risks))
        evidence_score = int(set(case.expected_evidence_ids) == actual_evidence_ids)
        overall = (selection_score + risk_score + evidence_score) / 3
        if overall != 1.0 and status == "passed":
            status = "failed"
        return SkillEvaluationResult(
            case_id=case.case_id,
            skill_id=case.skill_id,
            selected_skill=selected_skill,
            skill_selection_score=selection_score,
            risk_detection_score=risk_score,
            evidence_binding_score=evidence_score,
            overall_skill_score=overall,
            status=status,
        )

    @staticmethod
    def _resolve_reference(fixture_id: str, evidence_id: str, fixtures: dict[str, ContractEvidenceFragment]) -> ContractEvidenceFragment:
        fixture = fixtures.get(fixture_id)
        if fixture is None:
            raise SkillEvaluationError("input evidence fixture is not registered")
        if fixture.evidence_id != evidence_id:
            raise SkillEvaluationError("input evidence reference does not match fixture evidence_id")
        return fixture


def run_skill_benchmark(case_directory: Path, output_path: Path, *, evaluator: SkillEvaluator | None = None) -> SkillBenchmarkReport:
    cases = load_skill_gold_cases(case_directory)
    fixtures = load_sample_fixtures(case_directory)
    active_evaluator = evaluator or SkillEvaluator()
    report = SkillBenchmarkReport.create(tuple(active_evaluator.evaluate_case(case, fixtures=fixtures) for case in cases))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report.to_dict(), ensure_ascii=False, indent=2) + chr(10),
        encoding="utf-8",
    )
    return report
