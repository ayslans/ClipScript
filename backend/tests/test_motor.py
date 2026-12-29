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


def sources(*terms):
    """script.json do motor; cada item é (posição entre os termos com vídeo, termo)."""
    records = [{"provider": "pexels", "search_term": term, "keyword_position": position} for position, term in terms]
    return httpx.Response(200, json={"search_terms": [], "material_sources": records})


def fake_motor(monkeypatch, states, *, created=None, download=None, deleted=None, scripts=(), **task):
    """Responde pelo motor. Cada item de `states` é um estado, uma resposta pronta ou um erro de conexão.

    `scripts` traz o script.json de cada montagem; sem ele, todos os termos tiveram cena.
    """
    calls = []
    scripts = iter(scripts)
    states = iter(states)

    def handler(request):
        calls.append(request)
        if request.method == "POST":
            return created or httpx.Response(200, json={"status": 200, "data": {"task_id": "t1"}})
        if request.method == "DELETE":
            return deleted or httpx.Response(200, json={"status": 200})
        if request.url.path.endswith("/script.json"):
            sent = json.loads(next(c for c in reversed(calls) if c.method == "POST").content)["video_terms"]
            return next(scripts, None) or sources(*enumerate(sent))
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
        data = {"task_id": "t1", "state": state, "audio_duration": 10, **task}
        return httpx.Response(200, json={"status": 200, "data": data})

    # Troca só o transporte: endereço e chave continuam vindo do motor_client real.
    client = functools.partial(httpx.Client, transport=httpx.MockTransport(handler))
    monkeypatch.setattr(motor.httpx, "Client", client)
    monkeypatch.setattr(motor, "POLL_SECONDS", 0)
    monkeypatch.setenv("MOTOR_KEY", KEY)
    monkeypatch.delenv("MOTOR_URL", raising=False)
    return calls


def create(tmp_path, *terms):
    out = str(tmp_path / "cenas.mp4")
    return create_footage_video_impl("ab12cd34", "Oi. Tudo bem?", list(terms or ("desk", "exam")), out, str(tmp_path))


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
        ("GET", "/api/v1/download/t1/script.json"),
        ("GET", "/api/v1/download/t1/final-1.mp4"),
        ("DELETE", "/api/v1/tasks/t1"),
    ]
    assert calls[0].url.host == "motor"
    assert json.loads(calls[0].content) == {
        "video_subject": "ab12cd34",
        "video_script": "Oi. Tudo bem?",
        "video_terms": ["desk", "exam"],
        "video_aspect": "9:16",
        "video_source": "pexels",
        "video_clip_duration": 5,
        "video_concat_mode": "sequential",
        "match_materials_to_script": True,
        "voice_name": "chatterbox:ab12cd34",
        "bgm_type": "",
        "subtitle_enabled": False,
        "n_threads": 6,
    }


def test_every_call_sends_the_key(tmp_path, monkeypatch):
    calls = fake_motor(monkeypatch, [1])
    create(tmp_path)
    assert [call.headers["x-api-key"] for call in calls] == [KEY] * 5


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


def sent_terms(calls):
    return [json.loads(call.content)["video_terms"] for call in calls if call.method == "POST"]


@pytest.mark.parametrize(
    ("terms", "found", "again"),
    [
        # O motor descarta "b" e completa o fim com outra cena de "a".
        ("abcd", [(0, "a"), (1, "c"), (2, "d"), (0, "a")], "aacd"),
        ("abcd", [(0, "b"), (1, "c"), (2, "d"), (0, "b")], "bbcd"),
        ("abcd", [(0, "a"), (1, "b"), (2, "c"), (0, "a")], "abcc"),
        ("abcd", [(0, "a"), (1, "d"), (0, "a"), (1, "d")], "aadd"),
        # Termo repetido, com um só vídeo: a segunda vez também some.
        ("aacd", [(0, "a"), (2, "c"), (3, "d"), (2, "c")], "accd"),
        ("abac", [(0, "b"), (1, "a"), (2, "c"), (0, "b")], "bbac"),
    ],
)
def test_scene_without_video_never_shifts_the_others(tmp_path, monkeypatch, terms, found, again):
    calls = fake_motor(monkeypatch, [1, 1], scripts=[sources(*found)], audio_duration=20)
    assert Path(create(tmp_path, *terms)).read_bytes() == b"mp4"
    assert sent_terms(calls) == [list(terms), list(again)]
    # A primeira montagem é apagada, sem baixar o vídeo, antes de criar a outra.
    assert methods(calls) == ["POST", "GET", "GET", "DELETE", "POST", "GET", "GET", "GET", "DELETE"]


def test_scenes_missing_twice_are_an_error(tmp_path, monkeypatch):
    lost = [sources((0, "a"), (1, "c")), sources((0, "a"), (2, "c"))]
    calls = fake_motor(monkeypatch, [1, 1], scripts=lost, audio_duration=15)
    with pytest.raises(UserError, match="Pexels"):
        create(tmp_path, "a", "b", "c")
    assert methods(calls).count("POST") == methods(calls).count("DELETE") == 2
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(("audio_duration", "attempts"), [(10, 1), (11, 2)])
def test_last_term_is_needed_only_when_it_appears(tmp_path, monkeypatch, audio_duration, attempts):
    calls = fake_motor(
        monkeypatch, [1, 1], scripts=[sources((0, "a"), (1, "b"))], audio_duration=audio_duration
    )
    create(tmp_path, "a", "b", "c")
    assert methods(calls).count("POST") == attempts


def test_single_subject_has_nothing_to_shift(tmp_path, monkeypatch):
    calls = fake_motor(monkeypatch, [1], scripts=[sources((0, "a"))])
    create(tmp_path, "a", "a")
    assert methods(calls).count("POST") == 1


@pytest.mark.parametrize(
    "script",
    [
        httpx.Response(404, json={"status": 404}),
        httpx.Response(200, text="<html>"),
        httpx.Response(200, json=[]),
        httpx.Response(200, json={"search_terms": []}),
        httpx.Response(200, json={"material_sources": None}),
        sources(),
        httpx.Response(200, json={"material_sources": [{"search_term": "desk"}]}),
        sources((0, "outro")),
    ],
)
def test_unreadable_script_keeps_the_video(tmp_path, monkeypatch, caplog, script):
    calls = fake_motor(monkeypatch, [1], scripts=[script])
    with caplog.at_level(logging.WARNING, logger="uvicorn.error"):
        assert Path(create(tmp_path)).read_bytes() == b"mp4"
    assert "conferir as cenas" in caplog.text and methods(calls).count("POST") == 1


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
    [("audio", "narração"), ("materials", "Pexels"), ("video", "montar"), (["audio"], "montar")],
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
