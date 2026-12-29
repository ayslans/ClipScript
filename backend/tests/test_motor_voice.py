import pytest
from fastapi.testclient import TestClient
from helpers import bearer

PATH = "/motor/v1/audio/speech"
KEY = {"Authorization": "Bearer chave-do-motor-com-32-caracteres!"}


@pytest.fixture
def motor(client, root):
    intermediate = root / "jobs" / "ab12cd34" / "intermediate"
    intermediate.mkdir(parents=True)
    (intermediate / "voz.mp3").write_bytes(b"mp3")
    # Sem o JWT que a fixture client envia, e com o Host que o motor usa na rede do Compose.
    return TestClient(client.app, base_url="http://api:8000")


def test_motor_receives_ready_narration(motor):
    response = motor.post(PATH, json={"voice": "ab12cd34", "input": "Oi", "model": "x"}, headers=KEY)
    assert (response.status_code, response.content) == (200, b"mp3")
    assert response.headers["content-type"] == "audio/mpeg"


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer errada"},
        {"Authorization": "Bearer "},
        {"Authorization": KEY["Authorization"].removeprefix("Bearer ")},
        {"Authorization": "Bearer sênha".encode()},
        {"Authorization": b"Bearer \xff"},
        bearer(),
        {"Cookie": f"clipscript_token={bearer()['Authorization'].removeprefix('Bearer ')}"},
    ],
)
def test_voice_requires_the_motor_key(motor, headers):
    assert motor.post(PATH, json={"voice": "ab12cd34"}, headers=headers).status_code == 401


@pytest.mark.parametrize("key", [None, "", " ", "x" * 31])
def test_missing_or_weak_motor_key_never_authorizes(motor, monkeypatch, key):
    monkeypatch.delenv("MOTOR_KEY") if key is None else monkeypatch.setenv("MOTOR_KEY", key)
    for sent in (key or "", str(key)):
        response = motor.post(PATH, json={"voice": "ab12cd34"}, headers={"Authorization": f"Bearer {sent}"})
        assert response.status_code == 401


@pytest.mark.parametrize(
    "voice", ["../../voices", "/etc/passwd", "AB12CD34", "", "ab12cd34\n", "ab12cd34/..", "ab12cd3٤", None]
)
def test_voice_rejects_other_paths(motor, voice):
    assert motor.post(PATH, json={"voice": voice}, headers=KEY).status_code == 422


def test_missing_narration_is_404(motor):
    response = motor.post(PATH, json={"voice": "00000000"}, headers=KEY)
    assert (response.status_code, response.json()["detail"]) == (404, "A narração ainda não está pronta.")


def test_voice_route_is_hidden(client):
    assert PATH not in client.get("/openapi.json").json()["paths"]
