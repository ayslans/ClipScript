import functools
import itertools
import json
import logging
from pathlib import Path

import httpx
import pytest

from app.agent.tools import motor
from app.agent.tools.motor import create_footage_video_impl
from app.core.errors import UserError

KEY = "chave-do-motor-com-32-caracteres!"
DOWN = httpx.ConnectError("sem conexão")


def fake_motor(monkeypatch, states, *, created=None, download=None, deleted=None, **task):
    """Responde pelo motor. Cada item de `states` é um estado, uma resposta pronta ou um erro de conexão."""
    calls = []
    states = iter(states)

    def handler(request):
        calls.append(request)
        if request.method == "POST":
            return created or httpx.Response(200, json={"status": 200, "data": {"task_id": "t1"}})
        if request.method == "DELETE":
            return deleted or httpx.Response(200, json={"status": 200})
        if "/download/" in request.url.path:
            return download or httpx.Response(200, content=b"mp4")
        state = next(states)
        if isinstance(state, Exception):
            raise state
        if isinstance(state, httpx.Response):
            return state
        if request.url.path == "/api/v1/tasks":  # aqui, `state` é a lista de estados das tarefas
            tasks = [{"task_id": f"t{index}", "state": item} for index, item in enumerate(state)]
            return httpx.Response(200, json={"status": 200, "data": {"tasks": tasks, "total": len(tasks)}})
        data = {"task_id": "t1", "state": state, **task}
        return httpx.Response(200, json={"status": 200, "data": data})

    # Troca só o transporte: endereço e chave continuam vindo do motor_client real.
    client = functools.partial(httpx.Client, transport=httpx.MockTransport(handler))
    monkeypatch.setattr(motor.httpx, "Client", client)
    monkeypatch.setattr(motor, "POLL_SECONDS", 0)
    monkeypatch.setenv("MOTOR_KEY", KEY)
    monkeypatch.delenv("MOTOR_URL", raising=False)
    return calls


def create(tmp_path):
    out = str(tmp_path / "cenas.mp4")
    clips = ["/app/scenes/ab12cd34/000-pixabay.mp4", "/app/scenes/ab12cd34/001-coverr.mp4"]
    return create_footage_video_impl("ab12cd34", "Oi. Tudo bem?", clips, out, str(tmp_path))


def fails(tmp_path, match):
    with pytest.raises(UserError, match=match) as error:
        create(tmp_path)
    assert KEY not in str(error.value)
    assert list(tmp_path.iterdir()) == []
    return str(error.value)


def methods(calls):
    return [call.method for call in calls]


def test_creates_waits_downloads_and_deletes(tmp_path, monkeypatch):
    calls = fake_motor(monkeypatch, [4, 4, 1])
    out = create(tmp_path)
    assert Path(out).read_bytes() == b"mp4"
    assert list(tmp_path.iterdir()) == [Path(out)]
    assert [(r.method, r.url.path) for r in calls] == [
        ("POST", "/api/v1/videos"),
        *[("GET", "/api/v1/tasks/t1")] * 3,
        ("GET", "/api/v1/download/t1/final-1.mp4"),
        ("DELETE", "/api/v1/tasks/t1"),
    ]
    assert calls[0].url.host == "motor"
    assert json.loads(calls[0].content) == {
        "video_subject": "ab12cd34",
        "video_script": "Oi. Tudo bem?",
        "video_aspect": "9:16",
        "video_source": "local",
        "video_materials": [
            {"provider": "local", "url": "ab12cd34/000-pixabay.mp4"},
            {"provider": "local", "url": "ab12cd34/001-coverr.mp4"},
        ],
        "video_clip_duration": 5,
        "video_concat_mode": "sequential",
        "voice_name": "chatterbox:ab12cd34",
        "bgm_type": "",
        "subtitle_enabled": False,
        "n_threads": 6,
    }


def test_every_call_sends_the_key(tmp_path, monkeypatch):
    calls = fake_motor(monkeypatch, [1])
    create(tmp_path)
    assert [call.headers["x-api-key"] for call in calls] == [KEY] * 4


@pytest.mark.parametrize(
    "failure", [DOWN, httpx.Response(503), httpx.Response(200, text="<html>"), httpx.Response(200, json={"data": []})]
)
def test_survives_brief_poll_failures(failure, tmp_path, monkeypatch):
    # Duas sequências de 4 falhas: uma resposta boa zera a contagem.
    fake_motor(monkeypatch, [*[failure] * 4, 4, *[failure] * 4, 1])
    assert Path(create(tmp_path)).read_bytes() == b"mp4"


def test_gives_up_when_motor_disappears(tmp_path, monkeypatch):
    calls = fake_motor(monkeypatch, [DOWN] * 5)
    fails(tmp_path, "não respondeu")
    assert methods(calls) == ["POST", *["GET"] * 5, "DELETE"]


def test_lost_task_is_reported(tmp_path, monkeypatch):
    calls = fake_motor(monkeypatch, [4, httpx.Response(404, json={"status": 404})])
    fails(tmp_path, "foi reiniciado")
    assert methods(calls) == ["POST", "GET", "GET", "DELETE"]


def test_waits_for_abandoned_tasks(monkeypatch):
    calls = fake_motor(monkeypatch, [[1, 4], DOWN, [1, 4], [1, -1]])
    motor.wait_until_idle()
    assert [(c.method, c.url.path) for c in calls] == [("GET", "/api/v1/tasks")] * 4
    # A lista vem da mais antiga para a mais nova, com 10 por página: a tarefa ativa pode estar na segunda.
    assert {c.url.params["page_size"] for c in calls} == {"1000"}


def test_idle_motor_does_not_wait(monkeypatch):
    assert len(fake_motor(monkeypatch, [[]])) == 0
    motor.wait_until_idle()


@pytest.mark.parametrize(
    "failure", [DOWN, httpx.Response(404), httpx.Response(200, json={"data": {}}), httpx.Response(401)]
)
def test_motor_off_is_reported_before_the_work(monkeypatch, failure):
    fake_motor(monkeypatch, [failure] * motor.MAX_START_FAILURES)
    with pytest.raises(UserError, match="não respondeu"):
        motor.wait_until_idle()


def test_waits_for_a_motor_that_is_still_starting(monkeypatch):
    # Ao religar o computador, a API pode subir um minuto antes do motor.
    calls = fake_motor(monkeypatch, [*[DOWN] * 20, []])
    motor.wait_until_idle()
    assert len(calls) == 21


def test_endless_task_is_reported(monkeypatch):
    fake_motor(monkeypatch, itertools.repeat([4]))
    clock = itertools.count(step=1000)
    monkeypatch.setattr(motor.time, "monotonic", lambda: next(clock))
    with pytest.raises(UserError, match="passou de 1 hora"):
        motor.wait_until_idle()


def test_timeout(tmp_path, monkeypatch):
    calls = fake_motor(monkeypatch, itertools.repeat(4))
    clock = itertools.count(step=1000)
    monkeypatch.setattr(motor.time, "monotonic", lambda: next(clock))
    fails(tmp_path, "passou de 1 hora")
    assert methods(calls).count("GET") == 4  # uma consulta a cada 1000 s
    assert methods(calls)[-1] == "DELETE"


def test_interrupted_download_leaves_no_file(tmp_path, monkeypatch):
    def broken():
        yield b"mp"
        raise httpx.ReadError("interrompido")

    calls = fake_motor(monkeypatch, [1], download=httpx.Response(200, content=broken()))
    fails(tmp_path, "não respondeu")
    assert methods(calls)[-1] == "DELETE"


def test_failed_cleanup_keeps_the_video(tmp_path, monkeypatch):
    fake_motor(monkeypatch, [1], deleted=httpx.Response(409))
    assert Path(create(tmp_path)).read_bytes() == b"mp4"


@pytest.mark.parametrize(
    ("stage", "message"),
    [("audio", "narração"), ("materials", "volume de cenas"), ("video", "montar"), (["audio"], "montar")],
)
def test_failure_reason_is_readable(stage, message, tmp_path, monkeypatch, caplog):
    calls = fake_motor(monkeypatch, [-1], failed_stage=stage, error="segredo abc")
    with caplog.at_level(logging.WARNING, logger="uvicorn.error"):
        assert "segredo" not in fails(tmp_path, message)
    assert "segredo abc" in caplog.text and KEY not in caplog.text
    assert methods(calls) == ["POST", "GET", "DELETE"]


@pytest.mark.parametrize(
    "created",
    [
        httpx.Response(401, json={"status": 401}),
        httpx.Response(200, text="<html>"),
        httpx.Response(200, json=[]),
        httpx.Response(200, json={"data": {}}),
        httpx.Response(200, json={"data": {"task_id": 7}}),
        httpx.Response(200, json={"data": {"task_id": "../../musics"}}),
    ],
)
def test_unexpected_creation_response(created, tmp_path, monkeypatch):
    calls = fake_motor(monkeypatch, [], created=created)
    fails(tmp_path, "não respondeu")
    assert methods(calls) == ["POST"]
