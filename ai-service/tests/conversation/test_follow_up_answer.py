import json
from unittest.mock import AsyncMock, Mock
import pytest
from pydantic import ValidationError
from app.schemas.evidence import ContractEvidence
from app.schemas.follow_up import FollowUpRequest, FollowUpContext, AnswerDraft
from app.services.follow_up_answer_service import FollowUpAnswerService, MISSING


@pytest.fixture
def anyio_backend():
    return 'asyncio'


def request(**changes):
    data = dict(skill='commercial-legal.review', question='这个责任限制条款有什么问题？',
                conversation_id='00000000-0000-0000-0000-000000000001',
                agent_run_id='00000000-0000-0000-0000-000000000002',
                skill_version='v1.0', context={'document_id': 'owned-doc'}, follow_up={})
    data.update(changes)
    return FollowUpRequest(**data)


def setup_service(draft=None):
    evidence = ContractEvidence(document_id='owned-doc', filename='sample.pdf', page=2,
                                chunk_index=3, quote='第七条：赔偿以一个月费用为限。')
    retriever = Mock()
    retriever.search_evidence.return_value = [evidence]
    legal = Mock()
    legal.search.return_value = []
    llm = Mock()
    llm.chat_json = AsyncMock(return_value=json.dumps(draft or dict(
        answer='该限额可能不足以覆盖甲方损失，可考虑提高责任上限。', kind='explanation',
        contract_reference_ids=['C1'], legal_citation_ids=[]), ensure_ascii=False))
    return FollowUpAnswerService(retriever, legal, llm), evidence


@pytest.mark.anyio
async def test_natural_answer_materializes_only_existing_owned_references():
    service, evidence = setup_service()
    result = await service.answer(request(), '42')
    assert result.response_type == 'follow_up_answer'
    assert result.contract_references[0].quote == evidence.quote
    assert result.contract_references[0].verification_status is None
    assert not {'issues', 'risk_level', 'recommendations', 'reasoning', 'prompt'} & result.model_dump().keys()
    service.retriever.search_evidence.assert_called_once_with(request().question, '42', 6, 'owned-doc')


@pytest.mark.anyio
async def test_second_round_restores_discussion_and_recent_context():
    service, evidence = setup_service()
    context = dict(recent_turns=[{'role': 'USER', 'content': '责任上限有什么问题？'},
                                {'role': 'ASSISTANT', 'content': '上限是一个月服务费。'}],
                   discussion=dict(finding_id='task:50:issue:1', finding_index=1, clause='第七条责任限制',
                                   risk='限额不足', risk_category='liability', severity='high', evidence=[evidence.model_dump()]))
    result = await service.answer(request(question='那如果我是甲方应该怎么改？', follow_up=context), '42')
    payload = json.loads(service.llm.chat_json.call_args.args[0].rsplit('\n数据：', 1)[1])
    assert payload['recent_relevant_turns'] == context['recent_turns']
    assert payload['current_discussion']['finding_id'] == 'task:50:issue:1'
    assert result.related_finding_id == 'task:50:issue:1'
    assert len(payload['contract_evidence']) <= 6


@pytest.mark.anyio
async def test_no_contract_evidence_is_honest_and_does_not_call_model():
    service, _ = setup_service()
    service.retriever.search_evidence.return_value = []
    result = await service.answer(request(), '42')
    assert result.answer == MISSING and result.contract_references == []
    service.llm.chat_json.assert_not_called()


@pytest.mark.anyio
async def test_no_legal_evidence_never_invents_law_or_citation():
    service, _ = setup_service()
    result = await service.answer(request(question='中国法律依据是什么？'), '42')
    assert '无法确认具体法条' in result.answer
    assert result.legal_citations == []
    service.llm.chat_json.assert_not_called()


@pytest.mark.anyio
async def test_document_scope_rejects_foreign_search_result():
    service, evidence = setup_service()
    service.retriever.search_evidence.return_value = [evidence.model_copy(update={'document_id': 'other-doc'})]
    with pytest.raises(ValueError, match='document mismatch'):
        await service.answer(request(), '42')
    service.llm.chat_json.assert_not_called()


@pytest.mark.anyio
@pytest.mark.parametrize('field,value', [('contract_reference_ids', ['invented']), ('legal_citation_ids', ['invented'])])
async def test_unknown_references_fail_closed(field, value):
    draft = dict(answer='回答', kind='explanation', contract_reference_ids=['C1'], legal_citation_ids=[])
    draft[field] = value
    service, _ = setup_service(draft)
    with pytest.raises(ValueError, match='Unknown answer references'):
        await service.answer(request(), '42')


@pytest.mark.anyio
async def test_revision_is_explicitly_not_original_text():
    service, _ = setup_service(dict(answer='建议条款：赔偿上限为年度费用。', kind='revision_example',
                                   contract_reference_ids=['C1'], legal_citation_ids=[]))
    result = await service.answer(request(question='给我一个可以直接替换的版本。'), '42')
    assert '不是合同现有原文' in result.answer


@pytest.mark.anyio
async def test_locator_reuses_page_chunk_quote_without_model_or_verification():
    service, evidence = setup_service()
    result = await service.answer(request(question='合同原文在哪里？'), '42')
    assert result.contract_references[0].page == 2
    assert result.contract_references[0].chunk_index == 3
    assert result.contract_references[0].quote == evidence.quote
    assert result.contract_references[0].verification_status is None
    service.llm.chat_json.assert_not_called()


def test_context_budget_and_roles_and_final_output_are_strict():
    with pytest.raises(ValidationError):
        FollowUpContext(recent_turns=[dict(role='USER', content='x')] * 7)
    with pytest.raises(ValidationError):
        FollowUpContext(recent_turns=[dict(role='USER', content='x' * 2000)] * 5)
    with pytest.raises(ValidationError):
        FollowUpContext(recent_turns=[dict(role='SYSTEM_EVENT', content='hidden')])
    for field in ['reasoning', 'prompt', 'analysis', 'provider_response']:
        with pytest.raises(ValidationError):
            AnswerDraft(answer='回答', kind='explanation', **{field: 'hidden'})
