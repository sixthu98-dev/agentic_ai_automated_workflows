from __future__ import annotations

import json

from fastapi.testclient import TestClient

from orchestration.runtime_app import create_app


class _FakeResponse:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self) -> bytes:
        return json.dumps({
            "principal_id": "principal-a",
            "tenant_id": "tenant-a",
            "database_verified_tenant_id": "tenant-a",
            "connection_context_cleared": True,
        }).encode("utf-8")


def test_orchestrator_forwards_identity_jwt_only_after_its_own_auth(monkeypatch, tmp_path):
    token_file = tmp_path / "broker-token"
    token_file.write_text("internal-broker-token", encoding="utf-8")
    monkeypatch.setenv("TRUSTED_CONNECTION_BROKER_URL", "http://trusted-broker:8002")
    monkeypatch.setenv("BROKER_SERVICE_TOKEN_FILE", str(token_file))

    seen = {}

    def fake_urlopen(request, timeout):
        seen["url"] = request.full_url
        seen["headers"] = request.headers
        seen["timeout"] = timeout
        return _FakeResponse()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    app = create_app(api_key="orchestrator-test-key")
    with TestClient(app) as client:
        denied = client.post(
            "/v1/security/tenant-context/inspect",
            headers={"X-Identity-Token": "identity-jwt"},
        )
        assert denied.status_code == 401
        assert "url" not in seen

        response = client.post(
            "/v1/security/tenant-context/inspect",
            headers={
                "Authorization": "Bearer orchestrator-test-key",
                "X-Identity-Token": "identity-jwt",
            },
        )
        assert response.status_code == 200
        assert response.json()["database_verified_tenant_id"] == "tenant-a"

    assert seen["url"] == "http://trusted-broker:8002/v1/tenant-context/inspect"
    assert seen["headers"]["X-broker-service-token"] == "internal-broker-token"
    assert seen["headers"]["X-identity-token"] == "identity-jwt"
