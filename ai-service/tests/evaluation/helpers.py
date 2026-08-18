from __future__ import annotations

from app.evaluation.schemas import (
    EvalCase,
    EvalDocument,
    GoldEvidence,
    GoldMatchRules,
    GoldRisk,
)
from app.schemas.evidence import ContractEvidence
from app.schemas.legal_report import LegalRiskIssue, LegalRiskReport


DOCUMENT_ID = "doc-gold"


def evidence(
    quote: str = "付款期限为九十日。",
    *,
    document_id: str = DOCUMENT_ID,
    page: int | None = 2,
    chunk_index: int = 1,
) -> ContractEvidence:
    return ContractEvidence(
        document_id=document_id,
        filename="gold.pdf",
        page=page,
        chunk_index=chunk_index,
        quote=quote,
    )


def gold_evidence(
    quote: str = "付款期限为九十日。",
    *,
    document_id: str = DOCUMENT_ID,
    page: int | None = 2,
    chunk_index: int | None = 1,
) -> GoldEvidence:
    return GoldEvidence(
        document_id=document_id,
        filename="gold.pdf",
        page=page,
        chunk_index=chunk_index,
        quote=quote,
    )


def gold_risk(
    risk_id: str = "PAYMENT_001",
    *,
    expected: GoldEvidence | None = None,
    risk_keywords: list[str] | None = None,
    clause_keywords: list[str] | None = None,
) -> GoldRisk:
    return GoldRisk(
        risk_id=risk_id,
        dimension="payment",
        title="付款期限过长",
        description="九十日账期可能带来现金流压力",
        severity="medium",
        expected_evidence=[expected or gold_evidence()],
        match_rules=GoldMatchRules(
            required_dimension="payment",
            risk_any_keywords=risk_keywords or ["九十日", "现金流"],
            clause_any_keywords=clause_keywords or ["付款"],
        ),
    )


def issue(
    *,
    clause: str = "付款条款",
    risk: str = "九十日账期可能影响现金流",
    citations: list[ContractEvidence] | None = None,
) -> LegalRiskIssue:
    return LegalRiskIssue(
        clause=clause,
        risk=risk,
        severity="medium",
        evidence=citations or [evidence()],
        suggestion="缩短付款期限",
    )


def case(
    *,
    expected_risks: list[GoldRisk] | None = None,
    forbidden_claims: list[str] | None = None,
) -> EvalCase:
    return EvalCase(
        case_id="case-1",
        name="Synthetic contract",
        document=EvalDocument(document_id=DOCUMENT_ID, filename="gold.pdf"),
        user_id=1,
        question="请审查合同",
        skill="commercial-legal.review",
        expected_risks=expected_risks if expected_risks is not None else [gold_risk()],
        forbidden_claims=forbidden_claims or [],
    )


def report(issues: list[LegalRiskIssue]) -> LegalRiskReport:
    return LegalRiskReport(
        summary="测试报告",
        risk_level="medium" if issues else "unknown",
        issues=issues,
        recommendations=["律师复核"],
        sources=[],
    )
