"""Black-box Evaluation runners that only observe existing Agent APIs."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import os
from pathlib import Path
from typing import Any, Callable, Mapping, Protocol
from urllib import error, request

from .benchmark_models import BenchmarkSuiteReport
from .benchmarking import aggregate_benchmark, build_benchmark_suite
from .models import EvaluationCase, ExpectedResult, load_cases
from .n2_models import (
    AUTHORIZED_CONTRACT,
    AuthorizedContractBinding,
    BoundEvaluationCase,
    load_selected_bound_cases,
)
from .n2_reporting import (
    RealEvaluationReport,
    build_real_report,
    write_real_report,
)
from .reporting import (
    EvaluationReport,
    build_report,
    generate_benchmark_report,
    write_report,
)
from .scoring import (
    score_case,
    score_evidence_keyword_match,
    score_evidence_page_match,
)


class AgentEvaluationError(RuntimeError):
    """Raised when the existing Agent endpoint cannot produce an eval response."""


class MissingEvaluationAuthenticationToken(AgentEvaluationError):
    """Raised when EVALUATION_JWT_TOKEN is absent."""


class UnauthorizedEvaluationContract(AgentEvaluationError):
    """Raised before any request can target a contract outside the allowlist."""


class AgentClient(Protocol):
    def evaluate(self, case: EvaluationCase) -> Mapping[str, Any]: ...


class RealAgentClient(Protocol):
    def evaluate(self, case: BoundEvaluationCase) -> Mapping[str, Any]: ...


UrlOpen = Callable[..., Any]


@dataclass(frozen=True)
class BackendAgentClient:
    """JWT client for the existing Spring Boot Agent security proxy."""

    jwt_token: str
    base_url: str = "http://127.0.0.1:8080"
    timeout_seconds: float = 180.0
    binding: AuthorizedContractBinding = AUTHORIZED_CONTRACT
    urlopen: UrlOpen = field(default=request.urlopen, repr=False, compare=False)

    def __post_init__(self) -> None:
        if not self.jwt_token.strip():
            raise MissingEvaluationAuthenticationToken(
                "Missing evaluation authentication token"
            )
        if self.binding != AUTHORIZED_CONTRACT:
            raise UnauthorizedEvaluationContract(
                "Unauthorized evaluation contract binding"
            )

    @classmethod
    def from_environment(
        cls,
        *,
        base_url: str = "http://127.0.0.1:8080",
        timeout_seconds: float = 180.0,
        environ: Mapping[str, str] | None = None,
        urlopen: UrlOpen = request.urlopen,
    ) -> BackendAgentClient:
        environment = os.environ if environ is None else environ
        token = environment.get("EVALUATION_JWT_TOKEN", "").strip()
        if not token:
            raise MissingEvaluationAuthenticationToken(
                "Missing evaluation authentication token"
            )
        return cls(
            token,
            base_url=base_url,
            timeout_seconds=timeout_seconds,
            urlopen=urlopen,
        )

    def evaluate(self, case: BoundEvaluationCase) -> Mapping[str, Any]:
        if case.contract != AUTHORIZED_CONTRACT or case.contract != self.binding:
            raise UnauthorizedEvaluationContract(
                "Unauthorized evaluation document_id; request not sent"
            )

        body = json.dumps(
            {"question": case.gold.question},
            ensure_ascii=False,
        ).encode("utf-8")
        endpoint = (
            f"{self.base_url.rstrip('/')}/api/documents/"
            f"{self.binding.database_document_id}/agent"
        )
        http_request = request.Request(
            endpoint,
            data=body,
            method="POST",
            headers={
                "Authorization": f"Bearer {self.jwt_token}",
                "Content-Type": "application/json",
            },
        )
        try:
            with self.urlopen(
                http_request,
                timeout=self.timeout_seconds,
            ) as response:
                result = json.loads(response.read().decode("utf-8"))
        except (error.HTTPError, error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise AgentEvaluationError(
                f"Agent request failed for case {case.gold.case_id}: "
                f"{type(exc).__name__}"
            ) from exc
        if not isinstance(result, dict):
            raise AgentEvaluationError(
                f"Agent response for {case.gold.case_id} is not an object"
            )
        return result


def extract_agent_report(response: Mapping[str, Any]) -> Mapping[str, Any]:
    """Accept the Backend ApiResponse envelope or direct AI response in mocks."""

    candidate: Any = response
    data = response.get("data")
    if isinstance(data, dict):
        candidate = data
    if not isinstance(candidate, dict):
        raise AgentEvaluationError("Agent response envelope is invalid")
    analysis = candidate.get("analysis")
    if not isinstance(analysis, dict):
        raise AgentEvaluationError(
            "Agent response does not contain an analysis object"
        )
    return analysis


class EvaluationRunner:
    """Phase N1 generic runner retained for deterministic Mock evaluation."""

    def __init__(self, client: AgentClient) -> None:
        self._client = client

    def run(
        self,
        case_directory: Path,
        output_path: Path,
    ) -> EvaluationReport:
        scored_cases = []
        for case in load_cases(case_directory):
            response = self._client.evaluate(case)
            report = extract_agent_report(response)
            scored_cases.append((case.case_id, score_case(case, report)))
        evaluation_report = build_report(scored_cases)
        write_report(evaluation_report, output_path)
        return evaluation_report


def _scoring_case(case: BoundEvaluationCase) -> EvaluationCase:
    """Adapt N2 Gold data to the existing deterministic N1 scorer."""

    return EvaluationCase(
        case_id=case.gold.case_id,
        contract_file=case.contract.filename,
        question=case.gold.question,
        expected=ExpectedResult(
            risk_categories=(case.gold.category,),
            expected_pages=case.gold.expected.expected_pages,
            required_keywords=case.gold.expected.risk_keywords,
        ),
        document_id=case.contract.vector_document_id,
        user_id=case.contract.user_id,
    )


RuntimeMetricsProvider = Callable[
    [BoundEvaluationCase],
    Mapping[str, int | float | str | None] | None,
]
BenchmarkObservationProvider = Callable[
    [BoundEvaluationCase],
    tuple[object | None, object | None] | None,
]


class RealEvaluationRunner:
    """Run only the three N2.3 Gold Cases against Document 18."""

    def __init__(
        self,
        client: RealAgentClient,
        *,
        runtime_metrics_provider: RuntimeMetricsProvider | None = None,
        benchmark_observation_provider: BenchmarkObservationProvider | None = None,
    ) -> None:
        self._client = client
        self._runtime_metrics_provider = runtime_metrics_provider
        self._benchmark_observation_provider = benchmark_observation_provider

    def run(
        self,
        case_directory: Path,
        output_path: Path,
    ) -> RealEvaluationReport:
        bound_cases = load_selected_bound_cases(case_directory)
        scored_cases = []
        runtime_metrics_by_case: dict[
            str,
            Mapping[str, int | float | str | None],
        ] = {}

        # Nothing is written until every selected Agent call and score succeeds.
        for case in bound_cases:
            response = self._client.evaluate(case)
            agent_report = extract_agent_report(response)
            scores = score_case(_scoring_case(case), agent_report)
            page_score = score_evidence_page_match(
                case.gold.expected.expected_pages,
                agent_report,
            )
            keyword_score = score_evidence_keyword_match(
                case.gold.expected.expected_keywords,
                agent_report,
            )
            scored_cases.append(
                (
                    case.gold.case_id,
                    case.gold.question,
                    scores,
                    page_score,
                    keyword_score,
                )
            )
            if self._runtime_metrics_provider is not None:
                runtime_metrics = self._runtime_metrics_provider(case)
                if runtime_metrics is not None:
                    runtime_metrics_by_case[case.gold.case_id] = runtime_metrics

        report = build_real_report(
            AUTHORIZED_CONTRACT,
            scored_cases,
            runtime_metrics_by_case,
        )
        write_real_report(report, output_path)
        return report

    def run_benchmark(
        self,
        case_directory: Path,
        output_path: Path,
    ) -> BenchmarkSuiteReport:
        """Run existing scoring and aggregate optional safe runtime observations."""

        bound_cases = load_selected_bound_cases(case_directory)
        scored_cases = []
        observations: dict[str, tuple[object | None, object | None]] = {}

        # As with score mode, do not write a partial report after a failed call.
        for case in bound_cases:
            response = self._client.evaluate(case)
            agent_report = extract_agent_report(response)
            scores = score_case(_scoring_case(case), agent_report)
            page_score = score_evidence_page_match(
                case.gold.expected.expected_pages,
                agent_report,
            )
            keyword_score = score_evidence_keyword_match(
                case.gold.expected.expected_keywords,
                agent_report,
            )
            scored_cases.append(
                (
                    case.gold.case_id,
                    case.gold.question,
                    scores,
                    page_score,
                    keyword_score,
                )
            )
            if self._benchmark_observation_provider is not None:
                observation = self._benchmark_observation_provider(case)
                if observation is not None:
                    observations[case.gold.case_id] = observation

        score_report = build_real_report(AUTHORIZED_CONTRACT, scored_cases)
        benchmarks = []
        for result in score_report.cases:
            trace, metrics = observations.get(result.case_id, (None, None))
            benchmarks.append(
                aggregate_benchmark(
                    evaluation_result=result,
                    contract_id=AUTHORIZED_CONTRACT.contract_id,
                    trace=trace,
                    run_metrics=metrics,
                    created_at=score_report.timestamp,
                )
            )
        report = build_benchmark_suite(
            benchmarks,
            created_at=score_report.timestamp,
        )
        generate_benchmark_report(report, output_path)
        return report
