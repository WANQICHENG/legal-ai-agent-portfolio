from unittest.mock import AsyncMock
from fastapi.testclient import TestClient
from app.main import app
from app.api.conversation_runtime import get_follow_up_service
from app.schemas.follow_up import FollowUpAnswer
from tests.conversation.test_conversation_runtime import _request, HEADERS


def test_follow_up_uses_pinned_context_and_never_report_executor():
    service = AsyncMock()
    service.answer.return_value = FollowUpAnswer(answer='当前合同依据不足。')
    app.dependency_overrides[get_follow_up_service] = lambda: service
    try:
        result = TestClient(app).post('/agent/conversation/follow-up', headers=HEADERS,
                                     json=_request(follow_up={'recent_turns': []}))
        assert result.status_code == 200
        assert result.json()['response_type'] == 'follow_up_answer'
        assert 'analysis' not in result.json()
        assert service.answer.call_args.args[1] == '101'
        assert service.answer.call_args.args[0].skill_id == 'service_agreement_review'
    finally:
        app.dependency_overrides.clear()


def test_pending_approval_and_bad_scope_and_missing_auth_never_execute():
    service = AsyncMock()
    app.dependency_overrides[get_follow_up_service] = lambda: service
    try:
        client = TestClient(app)
        payload = _request(follow_up={}, approval={'status': 'PENDING',
            'approval_id': '00000000-0000-0000-0000-000000000001', 'requested_action': 'FURTHER_ANALYSIS'})
        assert client.post('/agent/conversation/follow-up', headers=HEADERS, json=payload).status_code == 409
        payload = _request(follow_up={}, skill_id='generic')
        assert client.post('/agent/conversation/follow-up', headers=HEADERS, json=payload).status_code == 400
        assert client.post('/agent/conversation/follow-up', json=_request(follow_up={})).status_code in (401, 403)
        service.answer.assert_not_called()
    finally:
        app.dependency_overrides.clear()
