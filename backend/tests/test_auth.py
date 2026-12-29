import time

import pytest
from fastapi.testclient import TestClient
from helpers import SECRET, bearer

from app.api import auth
from app.main import create_app

LOGIN = {"username": "ana", "password": "senha-de-teste"}


@pytest.fixture
def anonymous(root, monkeypatch):
    monkeypatch.setattr(auth, "FAILURE_DELAY", 0)
    with TestClient(create_app(root), base_url="http://localhost", follow_redirects=False) as test_client:
        yield test_client


def test_everything_needs_token(anonymous, client):
    paths = client.get("/openapi.json").json()["paths"]
    assert {"/api/jobs", "/api/week", "/api/voice"} <= paths.keys()
    for path, methods in paths.items():
        for method in methods:
            url = path.replace("{job_id}", "ab12cd34").replace("{slot}", "0")
            assert anonymous.request(method, url).status_code == 401, (method, path)
    assert anonymous.get("/openapi.json").status_code == 401
    assert anonymous.get("/redoc").status_code == 404
    docs = anonymous.get("/docs")
    assert (docs.status_code, docs.headers["location"]) == (303, "/login")


def test_swagger_authorizes_with_bearer(anonymous, client):
    schema = client.get("/openapi.json").json()
    [(name, scheme)] = schema["components"]["securitySchemes"].items()
    assert scheme["type"] == "oauth2" and scheme["flows"]["password"]["tokenUrl"] == "/token"
    for path, methods in schema["paths"].items():
        for method, operation in methods.items():
            assert operation["security"] == [{name: []}], (method, path)

    response = anonymous.post("/token", data={**LOGIN, "grant_type": "password"})
    token = response.json()
    assert token["token_type"] == "bearer" and token["expires_in"] == 3600
    assert "set-cookie" not in response.headers
    headers = {"Authorization": f"Bearer {token['access_token']}"}
    assert anonymous.get("/api/jobs", headers=headers).status_code == 200


def test_login_opens_swagger(anonymous):
    assert "Entrar" in anonymous.get("/login").text
    response = anonymous.post("/login", data=LOGIN)
    assert (response.status_code, response.headers["location"]) == (303, "/docs")
    cookie = response.headers["set-cookie"]
    assert all(part in cookie for part in ("HttpOnly", "SameSite=strict", "Max-Age=3600"))
    assert [anonymous.get(path).status_code for path in ("/docs", "/openapi.json", "/api/jobs")] == [200] * 3


@pytest.mark.parametrize("wrong", [{"username": "bia"}, {"password": "errada"}, {"password": "sênha"}])
def test_wrong_login(anonymous, wrong):
    response = anonymous.post("/login", data={**LOGIN, **wrong})
    assert response.status_code == 401 and "Usuário ou senha incorretos." in response.text
    assert "set-cookie" not in response.headers
    refused = anonymous.post("/token", data={**LOGIN, **wrong})
    assert refused.status_code == 401 and "access_token" not in refused.text


@pytest.mark.parametrize(
    "headers",
    [
        bearer(exp=int(time.time()) - 60),
        bearer(exp=None),
        bearer(sub=None),
        bearer(secret="outro-segredo-com-mais-de-32-caracteres"),
        bearer(secret=None, algorithm="none"),
        {"Authorization": "Bearer abc"},
        {"Authorization": f"Basic {SECRET}"},
        {"Cookie": "clipscript_token=abc"},
    ],
)
def test_bad_tokens(anonymous, headers):
    assert anonymous.get("/api/jobs", headers=headers).status_code == 401


@pytest.mark.parametrize(
    ("name", "value"),
    [("API_JWT_SECRET", ""), ("API_JWT_SECRET", "x" * 31), ("API_USER", ""), ("API_PASSWORD", "curta-demais")],
)
def test_refuses_weak_setup(root, monkeypatch, name, value):
    value = value[:11] if name == "API_PASSWORD" else value
    monkeypatch.setenv(name, value)
    with pytest.raises(RuntimeError, match=name) as error:
        create_app(root)
    assert not value or value not in str(error.value)
