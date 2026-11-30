from unittest.mock import AsyncMock, Mock
import json
import pytest
from legal_knowledge.retriever import LegalArticleResult
from app.services.follow_up_answer_service import FollowUpAnswerService
from tests.conversation.test_follow_up_answer import request, setup_service

@pytest.fixture
def anyio_backend():
    return 'asyncio'

@pytest.mark.anyio
async def test_selected_legal_citation_is_built_from_existing_source_not_model_metadata():
    service, _ = setup_service(dict(answer='请对照提供的合成法条核对。', kind='explanation',
                                    contract_reference_ids=['C1'], legal_citation_ids=['LC1']))
    service.legal_retriever.search.return_value = [LegalArticleResult(
        article_id='synthetic-article', law_name='合成测试法', article_number='第一条', content='仅用于离线引用映射测试。',
        score=0.8, metadata={'category':'contract','status':'active','effective_date':'2026-01-01','source':'Synthetic fixture'})]
    result = await service.answer(request(question='法律依据是什么？'), '42', ('合成测试法',))
    assert result.legal_citations[0].citation_id == 'LC1'
    assert result.legal_citations[0].article_id == 'synthetic-article'
    assert result.legal_citations[0].law_name == '合成测试法'
    assert '仅用于离线引用映射测试' not in result.model_dump_json()
    service.legal_retriever.search.assert_called_once()
    assert service.legal_retriever.search.call_args.kwargs['law_scope'] == ('合成测试法',)

@pytest.mark.anyio
async def test_missing_contract_reference_and_model_internal_fields_reject():
    service, _ = setup_service(dict(answer='无依据断言', kind='explanation', contract_reference_ids=[], legal_citation_ids=[]))
    with pytest.raises(ValueError, match='grounding required'):
        await service.answer(request(), '42')
    service.llm.chat_json = AsyncMock(return_value=json.dumps({'answer':'回答','kind':'explanation','contract_reference_ids':['C1'],'reasoning':'INTERNAL'}))
    with pytest.raises(ValueError):
        await service.answer(request(), '42')
