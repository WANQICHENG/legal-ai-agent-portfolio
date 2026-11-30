from fastapi.testclient import TestClient
from app.main import app
from legal_skills.product_integration import SCENE_SKILL_VERSION, product_review_options

HEADERS = {"X-Service-Token": "development-only-change-me", "X-User-Id": "101"}

def test_internal_configuration_is_metadata_only():
    response = TestClient(app).get("/agent/conversation/configuration", headers=HEADERS)
    assert response.status_code == 200
    data = response.json()
    assert set(data) == {"skill_version", "skills", "review_modes"}
    assert data["skill_version"] == SCENE_SKILL_VERSION
    assert data["skills"] == [item["id"] for item in product_review_options()["skills"] if item["professional"]]
    assert "generic" not in data["skills"]
    assert "custom" not in data["review_modes"]

def test_internal_configuration_requires_service_authentication():
    assert TestClient(app).get("/agent/conversation/configuration").status_code in (401, 403)
