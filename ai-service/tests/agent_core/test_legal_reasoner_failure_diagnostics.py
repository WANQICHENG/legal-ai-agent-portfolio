from __future__ import annotations

import json
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

import httpx
from openai import APIConnectionError, APIStatusError, APITimeoutError
from pydantic import ValidationError

from app.agent_core.errors import AgentReasoningError
from app.agent_core.execution_trace import classify_error
from app.agent_core.nodes.legal_reasoner import (
    LegalReasoner,
    ProfessionalCandidatePolicyError,
)
from app.agent_core.profiles import COMMERCIAL_LEGAL_REVIEW_PROFILE
from app.agent_core.schemas import AgentPlan, AgentRuntimeContext, EvidenceEntry, ModelCandidateAnalysis
from app.agent_core.state import AgentState, create_agent_state
from app.core.config import Settings
from app.observability.llm_failure_diagnostics import (
    LegalReasonerFailureDiagnosticCollector,
    diagnose_llm_failure,
)
from app.schemas.evidence import ContractEvidence
from app.services.llm_service import LLMEmptyResponseError, LLMService, LLMServiceError

SENSITIVE_MESSAGE = "SENSITIVE_EXCEPTION_OR_PROVIDER_CONTENT"
SENSITIVE_PROMPT = "SENSITIVE_USER_QUESTION"
SENSITIVE_EVIDENCE = "SENSITIVE_CONTRACT_EVIDENCE"


def _request() -> httpx.Request:
    return httpx.Request("POST", "https://api.deepseek.com/chat/completions")


def _wrapped(cause: BaseException) -> LLMServiceError:
    wrapper = LLMServiceError(SENSITIVE_MESSAGE)
    wrapper.__cause__ = cause
    return wrapper


def _state() -> AgentState:
    state = create_agent_state(
        runtime=AgentRuntimeContext(
            run_id="diagnostic-run",
            user_id=1,
            document_id="private-document",
            skill="commercial-legal.review",
        ),
        question=SENSITIVE_PROMPT,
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
                document_id="private-document",
                filename="private.pdf",
                page=1,
                chunk_index=0,
                quote=SENSITIVE_EVIDENCE,
            ),
        )
    ]
    return state


class _FailingLLM:
    def __init__(self, failure: BaseException) -> None:
        self.failure = failure
        self.calls = 0

    async def chat_json(
        self, message: str, *, max_tokens: int = 4096, timeout_seconds: float = 60.0
    ) -> str:
        self.calls += 1
        raise self.failure


class LegalReasonerFailureDiagnosticsTest(unittest.IsolatedAsyncioTestCase):
    def test_transport_cause_chain_preserves_root_class(self) -> None:
        root = httpx.RemoteProtocolError(SENSITIVE_MESSAGE)
        sdk_error = APIConnectionError(message=SENSITIVE_MESSAGE, request=_request())
        sdk_error.__cause__ = root

        details = diagnose_llm_failure(_wrapped(sdk_error))

        self.assertEqual(details.safe_category, "llm_transport")
        self.assertEqual(details.exception_class, "LLMServiceError")
        self.assertEqual(details.root_cause_class, "RemoteProtocolError")
        self.assertEqual(classify_error(_wrapped(sdk_error)), "LLM_ERROR")

    def test_timeout_is_distinct_from_transport(self) -> None:
        root = httpx.ReadTimeout(SENSITIVE_MESSAGE, request=_request())
        sdk_error = APITimeoutError(_request())
        sdk_error.__cause__ = root
        details = diagnose_llm_failure(_wrapped(sdk_error))

        self.assertEqual(details.safe_category, "llm_timeout")
        self.assertEqual(details.root_cause_class, "ReadTimeout")
        self.assertEqual(classify_error(_wrapped(APITimeoutError(_request()))), "TIMEOUT")

    def test_http_5xx_is_upstream_and_records_only_status(self) -> None:
        response = httpx.Response(503, request=_request())
        sdk_error = APIStatusError(SENSITIVE_MESSAGE, response=response, body={"secret": SENSITIVE_MESSAGE})

        details = diagnose_llm_failure(_wrapped(sdk_error))

        self.assertEqual(details.safe_category, "llm_upstream")
        self.assertEqual(details.http_status, 503)
        self.assertNotIn(SENSITIVE_MESSAGE, repr(details))

    def test_empty_response_has_explicit_subtype_and_category(self) -> None:
        with self.assertRaises(LLMServiceError) as raised:
            LLMService._require_content("  ")

        self.assertIsInstance(raised.exception, LLMEmptyResponseError)
        self.assertEqual(
            diagnose_llm_failure(raised.exception).safe_category,
            "llm_empty_response",
        )

    def test_invalid_json_is_structured_output(self) -> None:
        with self.assertRaises(ValidationError) as raised:
            ModelCandidateAnalysis.model_validate_json("{")

        details = diagnose_llm_failure(raised.exception)

        self.assertEqual(details.safe_category, "llm_structured_output")
        self.assertEqual(details.validation_error_count, 1)
        self.assertIn("json_invalid", details.error_codes)

    def test_schema_validation_reports_safe_paths_and_codes(self) -> None:
        with self.assertRaises(ValidationError) as raised:
            ModelCandidateAnalysis.model_validate_json('{"issues":[{}]}')

        details = diagnose_llm_failure(raised.exception)

        self.assertEqual(details.safe_category, "llm_schema_validation")
        self.assertGreater(details.validation_error_count, 0)
        self.assertTrue(all(path.startswith("response") for path in details.field_paths))
        self.assertIn("missing", details.error_codes)

    def test_policy_internal_and_unknown_are_distinct(self) -> None:
        self.assertEqual(
            diagnose_llm_failure(ProfessionalCandidatePolicyError(SENSITIVE_MESSAGE)).safe_category,
            "llm_policy",
        )
        self.assertEqual(
            diagnose_llm_failure(RuntimeError(SENSITIVE_MESSAGE), stage="internal").safe_category,
            "internal",
        )
        self.assertEqual(
            diagnose_llm_failure(RuntimeError(SENSITIVE_MESSAGE)).safe_category,
            "unknown",
        )

    async def test_reasoner_records_wrapped_transport_without_behavior_change(self) -> None:
        sdk_error = APIConnectionError(message=SENSITIVE_MESSAGE, request=_request())
        failure = _wrapped(sdk_error)
        llm = _FailingLLM(failure)
        collector = LegalReasonerFailureDiagnosticCollector()

        with self.assertRaises(LLMServiceError) as raised:
            await LegalReasoner(llm, failure_diagnostics=collector).reason(_state())

        self.assertIs(raised.exception, failure)
        self.assertEqual(llm.calls, 1)
        event = collector.events()[0]
        self.assertEqual(event.safe_category, "llm_transport")
        self.assertEqual(event.stage, "llm_call")
        self.assertEqual(event.exception_class, "LLMServiceError")

    async def test_invalid_json_still_raises_agent_reasoning_error(self) -> None:
        llm = _FailingLLM(RuntimeError("unused"))

        async def invalid_json(
            _: str, *, max_tokens: int = 4096, timeout_seconds: float = 60.0
        ) -> str:
            llm.calls += 1
            return "{"

        llm.chat_json = invalid_json  # type: ignore[method-assign]
        collector = LegalReasonerFailureDiagnosticCollector()

        with self.assertRaises(AgentReasoningError) as raised:
            await LegalReasoner(llm, failure_diagnostics=collector).reason(_state())

        self.assertIsInstance(raised.exception.__cause__, ValidationError)
        self.assertEqual(collector.events()[0].safe_category, "llm_structured_output")

    async def test_diagnostic_log_excludes_messages_and_runtime_content(self) -> None:
        collector = LegalReasonerFailureDiagnosticCollector()
        sdk_error = APIConnectionError(message=SENSITIVE_MESSAGE, request=_request())

        with self.assertLogs(
            "app.observability.llm_failure_diagnostics",
            level="WARNING",
        ) as captured:
            collector.record_failure(
                _wrapped(sdk_error),
                run_id="safe-run-id",
                stage="llm_call",
                duration_ms=12.5,
            )

        output = "\n".join(captured.output)
        self.assertIn("safe_category=llm_transport", output)
        self.assertNotIn(SENSITIVE_MESSAGE, output)
        self.assertNotIn(SENSITIVE_PROMPT, output)
        self.assertNotIn(SENSITIVE_EVIDENCE, output)
        self.assertNotIn("api.deepseek.com", output)


class LLMResponseEnvelopeDiagnosticsTest(unittest.IsolatedAsyncioTestCase):
    def _service(self) -> LLMService:
        return LLMService(
            Settings(
                deepseek_api_key="test-key",
                deepseek_base_url="https://example.test",
                deepseek_model="deepseek-v4-flash",
            )
        )

    @staticmethod
    def _completion(
        *,
        choices: list[object],
        usage: object | None = None,
    ) -> object:
        return SimpleNamespace(
            choices=choices,
            usage=usage,
            model="deepseek-v4-flash",
            _request_id="req_safe_123",
        )

    async def _empty_diagnostic(self, completion: object):
        service = self._service()
        service._client.chat.completions.create = AsyncMock(
            return_value=completion
        )
        with self.assertRaises(LLMEmptyResponseError) as raised:
            await service.chat_json_with_metadata(SENSITIVE_PROMPT)
        self.assertEqual(
            service._client.chat.completions.create.await_count,
            1,
        )
        diagnostic = raised.exception.diagnostic
        self.assertIsNotNone(diagnostic)
        return diagnostic

    async def test_no_choices_subtype(self) -> None:
        diagnostic = await self._empty_diagnostic(
            self._completion(choices=[])
        )

        self.assertEqual(diagnostic.empty_response_subtype, "NO_CHOICES")
        self.assertEqual(diagnostic.choice_count, 0)
        self.assertFalse(diagnostic.first_choice_present)
        self.assertFalse(diagnostic.message_present)
        self.assertFalse(diagnostic.content_present)

    async def test_content_null_with_reasoning_and_usage_is_safe(self) -> None:
        message = SimpleNamespace(
            content=None,
            reasoning_content="SENSITIVE_REASONING_CONTENT",
            refusal=None,
            tool_calls=None,
        )
        usage = SimpleNamespace(
            prompt_tokens=1234,
            completion_tokens=57,
            total_tokens=1291,
        )
        diagnostic = await self._empty_diagnostic(
            self._completion(
                choices=[SimpleNamespace(message=message, finish_reason="stop")],
                usage=usage,
            )
        )

        self.assertEqual(diagnostic.empty_response_subtype, "CONTENT_NULL")
        self.assertEqual(diagnostic.choice_count, 1)
        self.assertTrue(diagnostic.message_present)
        self.assertTrue(diagnostic.content_field_present)
        self.assertFalse(diagnostic.content_present)
        self.assertIsNone(diagnostic.content_length)
        self.assertEqual(diagnostic.finish_reason, "stop")
        self.assertTrue(diagnostic.usage_present)
        self.assertEqual(diagnostic.input_tokens, 1234)
        self.assertEqual(diagnostic.output_tokens, 57)
        self.assertEqual(diagnostic.total_tokens, 1291)
        self.assertTrue(diagnostic.reasoning_content_present)
        self.assertEqual(diagnostic.reasoning_content_length, 27)
        serialized = json.dumps(diagnostic.to_safe_dict(), sort_keys=True)
        self.assertNotIn("SENSITIVE_REASONING_CONTENT", serialized)
        self.assertNotIn(SENSITIVE_PROMPT, serialized)

    async def test_empty_string_subtype(self) -> None:
        message = SimpleNamespace(
            content="",
            reasoning_content=None,
            refusal=None,
            tool_calls=None,
        )
        diagnostic = await self._empty_diagnostic(
            self._completion(
                choices=[SimpleNamespace(message=message, finish_reason="stop")]
            )
        )

        self.assertEqual(
            diagnostic.empty_response_subtype,
            "CONTENT_EMPTY_STRING",
        )
        self.assertTrue(diagnostic.content_present)
        self.assertEqual(diagnostic.content_length, 0)
        self.assertEqual(diagnostic.content_type, "str")

    async def test_whitespace_only_subtype(self) -> None:
        message = SimpleNamespace(
            content="   ",
            reasoning_content=None,
            refusal=None,
            tool_calls=None,
        )
        diagnostic = await self._empty_diagnostic(
            self._completion(
                choices=[SimpleNamespace(message=message, finish_reason="length")]
            )
        )

        self.assertEqual(
            diagnostic.empty_response_subtype,
            "CONTENT_WHITESPACE_ONLY",
        )
        self.assertEqual(diagnostic.content_length, 3)
        self.assertEqual(diagnostic.finish_reason, "length")

    async def test_missing_message_and_content_field_are_distinct(self) -> None:
        no_message = await self._empty_diagnostic(
            self._completion(
                choices=[SimpleNamespace(message=None, finish_reason="stop")]
            )
        )
        no_content_field = await self._empty_diagnostic(
            self._completion(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(
                            reasoning_content=None,
                            refusal=None,
                            tool_calls=None,
                        ),
                        finish_reason="stop",
                    )
                ]
            )
        )

        self.assertEqual(no_message.empty_response_subtype, "NO_MESSAGE")
        self.assertEqual(
            no_content_field.empty_response_subtype,
            "NO_CONTENT_FIELD",
        )

    async def test_non_text_response_subtype(self) -> None:
        message = SimpleNamespace(
            content=[{"type": "not-serialized"}],
            reasoning_content=None,
            refusal=None,
            tool_calls=None,
        )
        diagnostic = await self._empty_diagnostic(
            self._completion(
                choices=[SimpleNamespace(message=message, finish_reason="stop")]
            )
        )

        self.assertEqual(diagnostic.empty_response_subtype, "NON_TEXT_RESPONSE")
        self.assertEqual(diagnostic.content_type, "list")
        self.assertIsNone(diagnostic.content_length)
        self.assertNotIn("not-serialized", json.dumps(diagnostic.to_safe_dict()))

    async def test_normal_json_passes_without_failure(self) -> None:
        service = self._service()
        message = SimpleNamespace(
            content='{"foo":"bar"}',
            reasoning_content=None,
            refusal=None,
            tool_calls=None,
        )
        service._client.chat.completions.create = AsyncMock(
            return_value=self._completion(
                choices=[SimpleNamespace(message=message, finish_reason="stop")],
                usage=SimpleNamespace(
                    prompt_tokens=10,
                    completion_tokens=5,
                    total_tokens=15,
                ),
            )
        )

        response = await service.chat_json_with_metadata(SENSITIVE_PROMPT)

        self.assertEqual(response.content, '{"foo":"bar"}')
        self.assertEqual(response.input_tokens, 10)
        self.assertEqual(response.output_tokens, 5)
        self.assertEqual(response.total_tokens, 15)

    async def test_envelope_propagates_through_safe_failure_details(self) -> None:
        envelope = await self._empty_diagnostic(
            self._completion(choices=[])
        )
        wrapper = LLMServiceError(SENSITIVE_MESSAGE)
        wrapper.__cause__ = LLMEmptyResponseError(envelope)

        details = diagnose_llm_failure(wrapper)

        self.assertEqual(details.safe_category, "llm_empty_response")
        self.assertIs(details.response_envelope, envelope)
        self.assertEqual(
            details.response_envelope.empty_response_subtype,
            "NO_CHOICES",
        )

    async def test_safe_serialization_has_no_payload_fields_or_values(self) -> None:
        message = SimpleNamespace(
            content=None,
            reasoning_content="SENSITIVE_REASONING_TEXT",
            refusal="SENSITIVE_REFUSAL_TEXT",
            tool_calls=[SimpleNamespace(arguments="SENSITIVE_TOOL_PAYLOAD")],
        )
        diagnostic = await self._empty_diagnostic(
            self._completion(
                choices=[
                    SimpleNamespace(message=message, finish_reason="tool_calls")
                ]
            )
        )
        payload = diagnostic.to_safe_dict()
        serialized = json.dumps(payload, sort_keys=True)
        forbidden_keys = {
            "prompt",
            "messages",
            "content",
            "reasoning_content",
            "raw_response",
            "response_body",
            "question",
            "evidence",
            "contract",
            "authorization",
            "api_key",
            "jwt",
        }

        self.assertTrue(forbidden_keys.isdisjoint(payload))
        for marker in (
            "SENSITIVE_REASONING_TEXT",
            "SENSITIVE_REFUSAL_TEXT",
            "SENSITIVE_TOOL_PAYLOAD",
            SENSITIVE_PROMPT,
            SENSITIVE_EVIDENCE,
        ):
            self.assertNotIn(marker, serialized)
        self.assertTrue(payload["reasoning_content_present"])
        self.assertEqual(payload["reasoning_content_length"], 24)
        self.assertTrue(payload["tool_calls_present"])
        self.assertEqual(payload["tool_call_count"], 1)
        self.assertTrue(payload["refusal_present"])
        self.assertEqual(payload["refusal_length"], 22)


if __name__ == "__main__":
    unittest.main()
