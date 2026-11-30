"""Offline presentation-policy tests; not evidence of real model quality."""
import json
import pytest
from pydantic import ValidationError
from app.schemas.follow_up import FollowUpContext
from tests.conversation.test_follow_up_answer import request, setup_service

@pytest.fixture
def anyio_backend():
    return 'asyncio'

@pytest.mark.anyio
async def test_natural_assistant_policy_keeps_existing_final_response_contract():
    service, _ = setup_service()
    answer = await service.answer(request(), '42')
    prompt = service.llm.chat_json.call_args.args[0]
    assert '先给简短结论' in prompt and '不要机械重复整份风险报告' in prompt
    assert answer.response_type == 'follow_up_answer'
    assert isinstance(answer.answer, str)
    assert not {'analysis', 'issues', 'findings', 'prompt', 'reasoning'} & answer.model_dump().keys()

@pytest.mark.anyio
async def test_revision_policy_uses_context_and_does_not_reconstruct_original_clause():
    service, evidence = setup_service(dict(answer='建议替换：提高赔偿责任上限，具体金额由双方协商。', kind='revision_example', contract_reference_ids=['C1'], legal_citation_ids=[]))
    turns = [{'role':'USER','content':'这个责任限制条款有什么问题？'}, {'role':'ASSISTANT','content':'约定的责任上限可能不足。'}, {'role':'USER','content':'那如果我是甲方应该怎么改？'}, {'role':'ASSISTANT','content':'从甲方角度建议协商提高上限。'}]
    result = await service.answer(request(question='给我一个可以直接替换的版本。', follow_up={'recent_turns': turns}), '42')
    prompt = service.llm.chat_json.call_args.args[0]
    context = json.loads(prompt.rsplit('\n数据：',1)[1])
    assert context['recent_relevant_turns'] == turns
    assert '不在 answer 中重造“原条款”' in prompt
    assert '不是合同现有原文' in result.answer
    assert result.contract_references[0].quote == evidence.quote
    assert result.contract_references[0].verification_status is None

def test_polish_does_not_relax_context_budget():
    with pytest.raises(ValidationError):
        FollowUpContext(recent_turns=[{'role':'USER','content':'x'}]*7)
    with pytest.raises(ValidationError):
        FollowUpContext(recent_turns=[{'role':'ASSISTANT','content':'x'*2000}]*5)

@pytest.mark.anyio
async def test_no_grounding_remains_insufficient_not_a_polished_fake_answer():
    service, _ = setup_service()
    service.retriever.search_evidence.return_value = []
    result = await service.answer(request(question='直接生成修改版本'), '42')
    assert '依据不足' in result.answer
    assert not result.contract_references and not result.legal_citations
    service.llm.chat_json.assert_not_called()
