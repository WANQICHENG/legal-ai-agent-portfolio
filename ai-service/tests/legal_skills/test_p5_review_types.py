import json
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.api.agent_skill import get_skill_execution_service
from app.schemas.legal_report import LegalRiskReport
from app.skill.executor import SkillExecutionResult
from legal_skills.review_types import review_types, resolve_review_type
from legal_skills.product_integration import resolve_product_review

HEADERS = {"X-Service-Token": "development-only-change-me", "X-User-Id": "101"}
SKILLS = ["saas_contract_review", "nda_review", "service_agreement_review"]


def test_public_catalog_uses_existing_definitions_and_no_private_configuration():
    response = TestClient(app).get('/agent/skill/review-types', headers=HEADERS)
    assert response.status_code == 200
    catalog = response.json()
    assert [item['default_skill_id'] for item in catalog] == SKILLS
    for item in catalog:
        assert item['review_type_id'] == item['default_skill_id']
        assert item['supported_contract_types']
        assert 'revision_advice' not in item['available_review_modes']
        assert item['review_modes'][-1]['enabled'] is False
    assert all(word not in json.dumps(catalog).lower() for word in
               ['prompt', 'api_key', 'password', 'token', 'hidden', 'model_config'])


@pytest.mark.parametrize('skill', SKILLS)
@pytest.mark.parametrize('mode', ['comprehensive', 'risk_scan', 'clause_focused'])
def test_selection_preserves_existing_skill_context(skill, mode):
    item = next(item for item in review_types() if item['review_type_id'] == skill)
    focus = (item['review_dimensions'][0]['id'],) if mode == 'clause_focused' else ()
    selected = resolve_review_type(skill, mode, focus)
    expected_mode = 'comprehensive' if mode == 'risk_scan' else mode
    assert selected['reviewMode'] == expected_mode
    resolved = resolve_product_review(skill_id=selected['skillId'], review_mode=selected['reviewMode'],
                                      focus_dimensions=tuple(selected['focusDimensions']))
    assert resolved.execution_context.skill_id == skill
    assert resolved.execution_context.review_execution_policy.review_mode.value == expected_mode
    if focus:
        assert resolved.execution_context.review_execution_policy.effective_review_dimensions == focus


@pytest.mark.parametrize('skill,mode,focus', [
    ('unknown_review', 'comprehensive', []),
    ('generic', 'comprehensive', []),
    ('nda_review', 'revision_advice', []),
    ('nda_review', 'unknown_mode', []),
    ('nda_review', 'clause_focused', []),
    ('nda_review', 'clause_focused', ['sla']),
    ('nda_review', 'risk_scan', ['duration']),
])
def test_invalid_selection_is_rejected(skill, mode, focus):
    response = TestClient(app).post(f'/agent/skill/review-types/{skill}/selection', headers=HEADERS,
                                    json={'review_mode': mode, 'focus_dimensions': focus})
    assert response.status_code == 400


def test_unknown_metadata_injection_rejected_and_auth_required():
    client = TestClient(app)
    assert client.get('/agent/skill/review-types').status_code == 401
    response = client.post('/agent/skill/review-types/nda_review/selection', headers=HEADERS,
                           json={'review_mode': 'comprehensive', 'prompt': 'override'})
    assert response.status_code == 422


def test_product_selection_reaches_unchanged_execution_boundary():
    calls = []

    class Executor:
        async def execute(self, definition, question, context):
            calls.append(context)
            return SkillExecutionResult(
                skill=definition.name,
                analysis=LegalRiskReport(summary='Synthetic boundary check', risk_level='unknown',
                                         issues=[], recommendations=[], sources=[]),
                sources=[], retrieved_documents=[])

    app.dependency_overrides[get_skill_execution_service] = lambda: Executor()
    try:
        client = TestClient(app)
        selection = client.post('/agent/skill/review-types/service_agreement_review/selection',
                                headers=HEADERS, json={'review_mode': 'clause_focused',
                                                      'focus_dimensions': ['payment']}).json()
        response = client.post('/agent/skill/chat', headers=HEADERS, json={
            'skill': 'commercial-legal.review', 'question': 'Synthetic review',
            'context': {'document_id': 'synthetic-owned-document'},
            'skill_id': selection['skillId'], 'review_mode': selection['reviewMode'],
            'focus_dimensions': selection['focusDimensions'], 'custom_topics': [],
        })
        assert response.status_code == 200
        assert len(calls) == 1
        context = calls[0]['execution_context']
        assert context.skill_id == 'service_agreement_review'
        assert context.review_execution_policy.effective_review_dimensions == ('payment',)
    finally:
        app.dependency_overrides.clear()
