from fastapi.testclient import TestClient

from backend.main import create_app


def test_portal_redirect_stays_on_current_https_origin() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/portal", follow_redirects=False)

    assert response.status_code == 307
    assert response.headers["location"] == "/portal/"
