import functools
import logging
import re
import shutil
import subprocess
from pathlib import Path

import httpx
import pytest

from app.agent.tools import scenes
from app.agent.tools.ffmpeg import inspect_media_impl
from app.agent.tools.scenes import fetch_scenes_impl, uses_coverr
from app.core.errors import UserError

PIXABAY_KEY, COVERR_KEY = "chave-do-pixabay", "chave-do-coverr"
needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg ausente")


def pixabay(name, width=1080, height=1920, duration=9, **sizes):
    """Resultado do Pixabay; `sizes` acrescenta outros tamanhos do mesmo vídeo."""
    files = {"medium": (width, height), **sizes}
    videos = {
        size: {"url": f"https://cdn.pixabay.com/{name}-{w}.mp4", "width": w, "height": h}
        for size, (w, h) in files.items()
    }
    return {"id": name, "duration": duration, "videos": videos}


def coverr(name, duration="9.5", **fields):
    hit = {"id": name, "duration": duration, "is_vertical": True, "is_premium": False}
    return hit | {"urls": {"mp4_download": f"https://storage.coverr.co/{name}.mp4?token=segredo"}} | fields


@pytest.fixture
def banks(monkeypatch):
    """Responde pelos dois bancos: `found[(banco, termo)]` é a lista de resultados ou uma resposta pronta."""
    found, calls = {}, []

    def handler(request):
        calls.append(request)
        host, params = request.url.host, request.url.params
        if host == "pixabay.com":
            answer, field = found.get(("pixabay", params["q"]), []), "hits"
        elif host == "api.coverr.co":
            answer, field = found.get(("coverr", params["query"]), []), "hits"
        else:
            return found.get(request.url.path, httpx.Response(200, content=request.url.path.encode()))
        return httpx.Response(200, json={field: answer}) if isinstance(answer, list) else answer

    monkeypatch.setattr(scenes.httpx, "Client", functools.partial(httpx.Client, transport=httpx.MockTransport(handler)))
    monkeypatch.setenv("PIXABAY_API_KEY", PIXABAY_KEY)
    monkeypatch.setenv("COVERR_API_KEY", COVERR_KEY)
    scenes._pixabay_cache.clear()
    return found, calls


@pytest.fixture
def no_ffmpeg(monkeypatch):
    """A preparação da cena só copia o arquivo, para o teste ver de onde ela veio."""
    monkeypatch.setattr(scenes, "_prepare", lambda src, dst, root, log_path: shutil.copy(src, dst))


def fetch(tmp_path, *terms):
    clips = fetch_scenes_impl(list(terms), str(tmp_path / "cenas"), str(tmp_path))
    assert sorted(Path(clip) for clip in clips) == sorted((tmp_path / "cenas").iterdir())  # sem sobras
    assert len(set(clips)) == len(terms)
    return [re.sub(r"(-\d+)?\.mp4$", "", Path(clip).read_text().strip("/")) for clip in clips]


def hosts(calls):
    return [call.url.host for call in calls]


def test_pixabay_comes_first(banks, no_ffmpeg, tmp_path):
    found, calls = banks
    found["pixabay", "desk"], found["pixabay", "exam"] = [pixabay("p1")], [pixabay("p2")]
    assert fetch(tmp_path, "desk", "exam") == ["p1", "p2"]
    assert "api.coverr.co" not in hosts(calls)
    assert calls[0].url.params["key"] == PIXABAY_KEY and calls[0].url.params["safesearch"] == "true"
    assert calls[0].url.params["video_type"] == "film"  # sem desenhos
    assert not uses_coverr(str(tmp_path / "cenas"))


@pytest.mark.parametrize(
    "answer", [[], httpx.Response(400, text="[ERROR 400]"), httpx.Response(429), httpx.Response(200, text="<html>")]
)
def test_coverr_covers_only_the_missing_term(banks, no_ffmpeg, tmp_path, answer):
    found, calls = banks
    found["pixabay", "desk"], found["pixabay", "exam"] = [pixabay("p1")], answer
    found["coverr", "exam"] = [coverr("c1")]
    assert fetch(tmp_path, "desk", "exam") == ["p1", "c1"]
    [search] = [call for call in calls if call.url.host == "api.coverr.co"]
    assert search.headers["x-api-key"] == COVERR_KEY and COVERR_KEY not in str(search.url)
    assert search.url.params["urls"] == "true" and search.url.params["filter"] == "is_vertical:true"
    assert uses_coverr(str(tmp_path / "cenas"))


@pytest.mark.parametrize(
    ("missing", "scene", "unused"),
    [("PIXABAY_API_KEY", "c1", "pixabay.com"), ("COVERR_API_KEY", "p1", "api.coverr.co")],
)
@pytest.mark.parametrize("value", ["", " "])
def test_bank_without_key_is_not_searched(banks, no_ffmpeg, tmp_path, monkeypatch, missing, scene, unused, value):
    found, calls = banks
    found["pixabay", "desk"], found["coverr", "desk"] = [pixabay("p1")], [coverr("c1")]
    monkeypatch.setenv(missing, value)
    assert fetch(tmp_path, "desk", "desk")[0] == scene
    assert unused not in hosts(calls)


def test_unusable_results_are_skipped(banks, no_ffmpeg, tmp_path):
    found, _ = banks
    found["pixabay", "desk"] = [
        pixabay("curto", duration=4),
        pixabay("deitado-hd", 1920, 1080),  # ampliado ao cortar para vertical, ficaria borrado
        pixabay("sem-arquivo") | {"videos": {"large": {"url": "", "width": 0, "height": 0, "size": 0}}},
        pixabay("tela-verde") | {"tags": "phone, Green Screen, hand"},
        {"id": "estranho"},
        None,
    ]
    found["coverr", "desk"] = [
        coverr("c-curto", "4.9"),
        coverr("c-pago", is_premium=True),  # com a chave gratuita, vem com marca-d'água
        coverr("c-deitado", is_vertical=False),
        coverr("c-sem-link", urls=None),
        coverr("c-bom"),
    ]
    assert fetch(tmp_path, "desk") == ["c-bom"]


def test_relevance_order_is_kept_and_smallest_file_wins(banks, no_ffmpeg, tmp_path):
    found, calls = banks
    found["pixabay", "desk"] = [
        pixabay("deitado", 1920, 1080, large=(3840, 2160)),
        pixabay("em-pe", 1080, 1920, large=(2160, 3840)),
    ]
    assert fetch(tmp_path, "desk", "desk") == ["deitado", "em-pe"]
    assert [call.url.path for call in calls[1:]] == ["/deitado-3840.mp4", "/em-pe-1080.mp4"]


def test_repeated_terms_never_repeat_a_scene_or_a_search(banks, no_ffmpeg, tmp_path):
    found, calls = banks
    found["pixabay", "desk"] = [pixabay("p1"), pixabay("p2")]
    found["pixabay", "exam"] = [pixabay("p1"), pixabay("p3")]
    assert fetch(tmp_path, "desk", "exam", "desk") == ["p1", "p3", "p2"]
    assert hosts(calls).count("pixabay.com") == 2
    fetch(tmp_path, "desk", "exam")
    assert hosts(calls).count("pixabay.com") == 2  # o Pixabay pede cache de 24 horas


def test_pixabay_search_expires_and_failures_are_not_cached(banks, no_ffmpeg, tmp_path, monkeypatch):
    found, calls = banks
    clock = [0.0]
    monkeypatch.setattr(scenes.time, "monotonic", lambda: clock[0])
    found["pixabay", "desk"], found["coverr", "desk"] = httpx.Response(429), [coverr("c1")]
    assert fetch(tmp_path, "desk") == ["c1"]
    found["pixabay", "desk"] = [pixabay("p1")]
    assert fetch(tmp_path, "desk") == ["p1"]
    clock[0] += scenes.CACHE_SECONDS + 1
    fetch(tmp_path, "desk")
    assert hosts(calls).count("pixabay.com") == 3


def test_term_without_scene_uses_the_nearest_subject(banks, no_ffmpeg, tmp_path):
    found, _ = banks
    found["pixabay", "a"] = [pixabay("a1"), pixabay("a2")]
    found["pixabay", "c"] = [pixabay("c1"), pixabay("c2")]
    assert fetch(tmp_path, "a", "b", "c", "d") == ["a1", "a2", "c1", "c2"]


def test_first_term_without_scene_uses_the_next_subject(banks, no_ffmpeg, tmp_path):
    found, _ = banks
    found["pixabay", "b"] = [pixabay("b1"), pixabay("b2")]
    assert fetch(tmp_path, "a", "b") == ["b1", "b2"]


def test_scene_repeats_only_when_nothing_else_exists(banks, no_ffmpeg, tmp_path):
    found, _ = banks
    found["pixabay", "a"] = [pixabay("a1")]
    assert fetch(tmp_path, "a", "b", "a") == ["a1", "a1", "a1"]


def test_failed_download_tries_the_next_result(banks, no_ffmpeg, tmp_path):
    found, _ = banks
    found["pixabay", "a"] = [pixabay("a1"), pixabay("a2")]
    found["/a1-1080.mp4"] = httpx.Response(404)
    assert fetch(tmp_path, "a") == ["a2"]


def test_oversized_download_is_abandoned(banks, no_ffmpeg, tmp_path, monkeypatch):
    found, _ = banks
    monkeypatch.setattr(scenes, "MAX_BYTES", 100)
    found["pixabay", "a"] = [pixabay("a1"), pixabay("a2")]
    found["/a1-1080.mp4"] = httpx.Response(200, content=b"x" * 101)
    assert fetch(tmp_path, "a") == ["a2"]


def test_only_https_is_downloaded(banks, no_ffmpeg, tmp_path):
    found, _ = banks
    local = pixabay("a1")
    local["videos"]["medium"]["url"] = "http://127.0.0.1/a1.mp4"
    found["pixabay", "a"] = [local, pixabay("a2")]
    assert fetch(tmp_path, "a") == ["a2"]


def test_endless_failures_stop(banks, no_ffmpeg, tmp_path):
    found, calls = banks
    found["pixabay", "a"] = [pixabay(f"a{index}") for index in range(50)]
    found.update({f"/a{index}-1080.mp4": httpx.Response(503) for index in range(50)})
    with pytest.raises(UserError, match="baixar as cenas"):
        fetch_scenes_impl(["a"], str(tmp_path / "cenas"), str(tmp_path))
    assert hosts(calls).count("cdn.pixabay.com") == scenes.MAX_DOWNLOAD_FAILURES


def test_no_scene_at_all_names_both_banks_and_hides_the_keys(banks, tmp_path, caplog):
    found, _ = banks
    found["pixabay", "a"], found["coverr", "a"] = httpx.Response(400), httpx.Response(401)
    with caplog.at_level(logging.DEBUG), pytest.raises(UserError, match="Pixabay nem no Coverr") as error:
        fetch_scenes_impl(["a"], str(tmp_path / "cenas"), str(tmp_path))
    assert "400" in caplog.text and "401" in caplog.text
    for key in (PIXABAY_KEY, COVERR_KEY):
        assert key not in caplog.text + str(error.value)


@needs_ffmpeg
@pytest.mark.parametrize(("size", "seconds"), [("640x360", 7), ("360x640", 7), ("360x640", 2)])
def test_scene_is_vertical_silent_and_lasts_five_seconds(banks, tmp_path, size, seconds):
    found, _ = banks
    source = tmp_path / "origem.mp4"
    inputs = ["-f", "lavfi", "-i", f"testsrc=s={size}:d={seconds}:r=24", "-f", "lavfi", "-i", f"sine=d={seconds}"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-pix_fmt", "yuv420p", str(source)], check=True)
    found["pixabay", "a"] = [pixabay("a0"), pixabay("a1")]
    found["/a0-1080.mp4"] = httpx.Response(200, content=b"isto nao e um video")
    found["/a1-1080.mp4"] = httpx.Response(200, content=source.read_bytes())
    [clip] = fetch_scenes_impl(["a"], str(tmp_path / "cenas"), str(tmp_path))
    info = inspect_media_impl(clip, str(tmp_path))
    assert (info["width"], info["height"], info["has_audio"], info["fps"]) == (1080, 1920, False, 30)
    assert info["duration"] == pytest.approx(scenes.CLIP_SECONDS, abs=0.05)
