from __future__ import annotations

import json
import unittest

from pydantic import ValidationError

from app.agent_core.errors import AgentReasoningError
from app.agent_core.nodes.legal_reasoner import LegalReasoner
from app.agent_core.profiles import COMMERCIAL_LEGAL_REVIEW_PROFILE
from app.agent_core.schemas import (
    AgentPlan,
    AgentRuntimeContext,
    EvidenceEntry,
    ModelCandidateAnalysis,
)
from app.agent_core.state import AgentState, create_agent_state
from app.observability.llm_failure_diagnostics import (
    LegalReasonerFailureDiagnosticCollector,
    diagnose_llm_failure,
)
from app.observability.llm_response_envelope import LLMResponseEnvelopeDiagnostic
from app.observability.structured_output_diagnostics import (
    diagnose_structured_output,
)
from app.schemas.evidence import ContractEvidence

SENSITIVE_TEXT = "SENSITIVE_CONTRACT_OR_MODEL_TEXT"


def _diagnostic(
    content: str,
    envelope: LLMResponseEnvelopeDiagnostic | None = None,
):
    with unittest.TestCase().assertRaises(ValidationError) as raised:
        ModelCandidateAnalysis.model_validate_json(content)
    return diagnose_structured_output(
        content,
        raised.exception,
        response_envelope=envelope,
    )


def _issue(**changes: object) -> dict[str, object]:
    issue: dict[str, object] = {
        "clause": "synthetic clause",
        "risk": "synthetic risk",
        "severity": "high",
        "evidence_ids": ["E1"],
        "suggestion": "synthetic suggestion",
        "risk_category": "OTHER_RELEVANT_RISK",
    }
    issue.update(changes)
    return issue


def _envelope() -> LLMResponseEnvelopeDiagnostic:
    return LLMResponseEnvelopeDiagnostic(
        choice_count=1,
        first_choice_present=True,
        message_present=True,
        content_field_present=True,
        content_present=True,
        content_length=12,
        content_type="str",
        finish_reason="length",
        usage_present=True,
        input_tokens=100,
        output_tokens=4096,
        total_tokens=4196,
        response_model="deepseek-chat",
        provider="deepseek",
        duration_ms=10.0,
        reasoning_content_present=False,
        reasoning_content_length=None,
        tool_calls_present=False,
        tool_call_count=None,
        refusal_present=False,
        refusal_length=None,
        request_id="req_safe",
        empty_response_subtype=None,
    )


def _state() -> AgentState:
    state = create_agent_state(
        runtime=AgentRuntimeContext(
            run_id="structured-output-run",
            user_id=1,
            document_id="synthetic-document",
            skill="commercial-legal.review",
        ),
        question="synthetic question",
        skill_profile=COMMERCIAL_LEGAL_REVIEW_PROFILE,
    )
    state["plan"] = AgentPlan.model_validate(
        {
            "intent": "contract_review",
            "party_role": None,
            "jurisdiction": "CN",
            "review_scope": ["payment"],
            "assumptions": [],
            "missing_context": [],
            "steps": [],
        }
    )
    state["evidence_pool"] = [
        EvidenceEntry(
            evidence_id="E1",
            evidence=ContractEvidence(
                document_id="synthetic-document",
                filename="synthetic.pdf",
                page=1,
                chunk_index=0,
                quote="synthetic evidence",
            ),
        )
    ]
    return state


class _RawLLM:
    def __init__(self, content: str) -> None:
        self.content = content
        self.calls = 0

    async def chat_json(
        self, message: str, *, max_tokens: int = 4096, timeout_seconds: float = 60.0
    ) -> str:
        self.calls += 1
        return self.content


class StructuredOutputClassificationTest(unittest.TestCase):
    def test_json_decode_subtypes(self) -> None:
        cases = {
            "这是分析结果……": "NON_JSON_TEXT",
            '```json\n{"issues":[]}\n```': "MARKDOWN_FENCED_JSON",
            'analysis follows\n{"issues":[]}': "JSON_WITH_LEADING_TEXT",
            '{"issues":[]} trailing': "JSON_WITH_TRAILING_TEXT",
            '{"issues":[': "TRUNCATED_JSON",
            '{"issues":[]} {"issues":[]}': "MULTIPLE_JSON_VALUES",
            '{"issues":,}': "INVALID_JSON_SYNTAX",
        }
        for content, subtype in cases.items():
            with self.subTest(subtype=subtype):
                diagnostic = _diagnostic(content)
                self.assertEqual(diagnostic.parse_stage, "json_decode")
                self.assertEqual(diagnostic.subtype, subtype)
                self.assertEqual(diagnostic.json_error_code, "json_invalid")

    def test_schema_subtypes_and_top_level_type(self) -> None:
        cases = (
            ('{"issues":[{}]}', "SCHEMA_MISSING_FIELD", "object"),
            ('{"issues":{}}', "SCHEMA_TYPE_ERROR", "object"),
            (json.dumps({"issues": [_issue(severity="urgent")]}), "SCHEMA_ENUM_ERROR", "object"),
            ('{"issues":[],"extra":true}', "SCHEMA_EXTRA_FIELD", "object"),
            ('[]', "SCHEMA_TYPE_ERROR", "array"),
        )
        for content, subtype, top_level_type in cases:
            with self.subTest(subtype=subtype, top_level_type=top_level_type):
                diagnostic = _diagnostic(content)
                self.assertEqual(diagnostic.parse_stage, "schema_validation")
                self.assertEqual(diagnostic.subtype, subtype)
                self.assertEqual(diagnostic.top_level_type, top_level_type)

    def test_truncated_response_includes_only_safe_provider_metadata(self) -> None:
        diagnostic = _diagnostic('{"issues":[', _envelope())
        self.assertEqual(diagnostic.subtype, "TRUNCATED_JSON")
        self.assertEqual(diagnostic.finish_reason, "length")
        self.assertEqual(diagnostic.output_tokens, 4096)

    def test_safe_serialization_excludes_content_and_forbidden_fields(self) -> None:
        diagnostic = _diagnostic(f"{SENSITIVE_TEXT}\n{{\"issues\":[]}}")
        payload = diagnostic.to_safe_dict()
        serialized = json.dumps(payload, sort_keys=True)
        self.assertNotIn(SENSITIVE_TEXT, serialized)
        forbidden = {
            "raw_content",
            "content_prefix",
            "content_suffix",
            "model_response",
            "reasoning_text",
            "prompt",
            "contract",
            "evidence",
            "legal_text",
        }
        self.assertTrue(forbidden.isdisjoint(payload))
        self.assertTrue(all(path.startswith("response") for path in diagnostic.validation_field_paths))

    def test_model_generated_extra_key_is_redacted_from_field_path(self) -> None:
        content = json.dumps({"issues": [], SENSITIVE_TEXT: True})
        diagnostic = _diagnostic(content)
        serialized = json.dumps(diagnostic.to_safe_dict(), sort_keys=True)
        self.assertEqual(diagnostic.subtype, "SCHEMA_EXTRA_FIELD")
        self.assertIn("response.<unrecognized_field>", diagnostic.validation_field_paths)
        self.assertNotIn(SENSITIVE_TEXT, serialized)

    def test_valid_model_output_needs_no_diagnostic(self) -> None:
        content = json.dumps({"issues": [_issue()]})
        parsed = ModelCandidateAnalysis.model_validate_json(content)
        self.assertEqual(len(parsed.issues), 1)


class LegalReasonerStructuredOutputIntegrationTest(unittest.IsolatedAsyncioTestCase):
    async def test_same_failure_adds_safe_subtype_without_retry(self) -> None:
        llm = _RawLLM('{"issues":[')
        collector = LegalReasonerFailureDiagnosticCollector()

        with self.assertRaises(AgentReasoningError) as raised:
            await LegalReasoner(llm, failure_diagnostics=collector).reason(_state())

        self.assertEqual(llm.calls, 1)
        self.assertIsInstance(raised.exception.__cause__, ValidationError)
        details = diagnose_llm_failure(raised.exception)
        self.assertEqual(details.safe_category, "llm_structured_output")
        self.assertIsNotNone(details.structured_output)
        self.assertEqual(details.structured_output.subtype, "TRUNCATED_JSON")
        event = collector.events()[0]
        self.assertEqual(event.stage, "structured_output")
        self.assertEqual(event.structured_output.subtype, "TRUNCATED_JSON")

    async def test_valid_model_output_passes_without_failure_event(self) -> None:
        llm = _RawLLM(json.dumps({"issues": [_issue()]}))
        collector = LegalReasonerFailureDiagnosticCollector()

        result = await LegalReasoner(llm, failure_diagnostics=collector).reason(_state())

        self.assertEqual(llm.calls, 1)
        self.assertEqual(len(result["candidate_issues"]), 1)
        self.assertEqual(collector.events(), ())
