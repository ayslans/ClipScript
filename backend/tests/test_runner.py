import time

import httpx
import openai
import pytest

from app.agent import graph, llm, runner
from app.agent.tools import voice
from app.core.errors import UserError

OFFLINE = openai.APIConnectionError(request=httpx.Request("POST", "https://api.openai.com"))


@pytest.fixture
def run(monkeypatch, tmp_path):
    """Executa um roteiro com a etapa do som falhando `failures` vezes; devolve as chamadas, em ordem."""

    def start(failures, error=OFFLINE):
        calls, left = [], [error] * failures

        def fake(name, **result):
            def node(state):
                calls.append(name)
                if name == "som" and left:
                    raise left.pop()
                return result

            return node

        monkeypatch.setattr(graph, "prepare_speech_node", fake("fala", mood=""))
        monkeypatch.setattr(graph, "narrate_node", fake("voz", mood=""))
        monkeypatch.setattr(graph, "direct_sound_node", fake("som", mood=""))
        monkeypatch.setattr(graph, "plan_animation_node", fake("cenas", mood=""))
        monkeypatch.setattr(graph, "animate_node", fake("video", status="completed", output_video_path="v.mp4"))
        monkeypatch.setattr(runner, "release_models", lambda: calls.append("libera"))
        monkeypatch.setattr(time, "sleep", lambda seconds: calls.append("espera"))
        try:
            return runner.run_job(tmp_path, "abc", str(tmp_path / "roteiro.txt"), tmp_path), calls
        except Exception as raised:  # noqa: BLE001 - o teste confere o tipo
            return raised, calls

    return start


def test_lost_connection_repeats_only_the_step(run):
    result, calls = run(failures=2)
    assert result == "v.mp4"
    assert calls == ["fala", "voz", "som", "espera", "som", "espera", "som", "cenas", "video", "libera"]


def test_long_outage_is_explained(run):
    result, calls = run(failures=99)
    assert isinstance(result, UserError) and "conexão com a OpenAI" in str(result)
    assert calls.count("voz") == 1 and calls.count("espera") == graph.CONNECTION_RETRY.max_attempts - 1
    assert calls[-1] == "libera"


def test_other_errors_are_not_repeated(run):
    error = ValueError("defeito")
    result, calls = run(failures=1, error=error)
    assert result is error  # UserError também é ValueError
    assert calls.count("som") == 1


def test_openai_has_three_minutes_to_answer(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "teste")
    assert llm.get_llm().request_timeout == 180


def test_released_models_return_memory_to_the_system(monkeypatch):
    calls = []
    monkeypatch.setattr(voice, "return_free_memory", lambda: calls.append("devolve"))
    voice.release_models()
    assert calls == ["devolve"]


def test_free_memory_goes_back_to_the_system():
    def used():
        with open("/proc/self/statm") as file:
            return int(file.read().split()[1]) * 4096

    blocks = [bytes(100_000) for _ in range(1500)]
    keep = blocks[::100]  # impede que o topo do heap seja devolvido sozinho
    full = used()
    del blocks
    voice.return_free_memory()
    assert full - used() > 100_000_000
    assert keep
