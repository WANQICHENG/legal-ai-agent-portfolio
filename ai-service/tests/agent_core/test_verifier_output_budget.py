"""Provider-output mode only: prompts, gates and decisions remain unchanged."""
import unittest

from app.agent_core.nodes.verifier import SemanticVerifier
from app.services.llm_service import LLMEmptyResponseError
from tests.agent_core.test_verifier import FakeLLM, candidate, decision, state_with


class OutputModeLLM(FakeLLM):
    def __init__(self, responses):
        super().__init__(responses)
        self.options = []

    async def chat_json(self, message, *, thinking_mode=None):
        self.options.append(thinking_mode)
        return await super().chat_json(message)


class VerifierOutputBudgetTest(unittest.IsolatedAsyncioTestCase):
    async def test_provider_mode_disabled_without_prompt_or_decision_change(self):
        legacy = FakeLLM([decision('supported')])
        modern = OutputModeLLM([decision('supported')])
        before = await SemanticVerifier(legacy).verify(state_with())
        after = await SemanticVerifier(modern).verify(state_with())
        self.assertEqual(modern.options, ['disabled'])
        self.assertEqual(modern.messages, legacy.messages)
        self.assertEqual(after['verification'], before['verification'])
        self.assertEqual(after['final_result'], before['final_result'])

    async def test_unsupported_decision_still_rejected(self):
        llm = OutputModeLLM([decision('unsupported')])
        result = await SemanticVerifier(llm).verify(state_with())
        self.assertEqual(result['verification'].supported_count, 0)
        self.assertEqual(result['final_result'].issues, [])

    async def test_deterministic_gate_does_not_call_provider(self):
        llm = OutputModeLLM([])
        await SemanticVerifier(llm).verify(state_with(issue=candidate().model_copy(update={'evidence_ids': []})))
        self.assertEqual(llm.options, [])

    async def test_empty_provider_response_still_fails_closed(self):
        class EmptyLLM:
            async def chat_json(self, message, *, thinking_mode=None):
                raise LLMEmptyResponseError()
        with self.assertRaises(LLMEmptyResponseError):
            await SemanticVerifier(EmptyLLM()).verify(state_with())
