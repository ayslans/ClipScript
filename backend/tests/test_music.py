import functools
import json
import logging
import subprocess

import httpx
import pytest

from app.agent.tools import music

KEY = "chave-secreta-do-coverr"
DAY = 24 * 3600


def item(name, moods=("Happy",), duration=90, **changes):
    url = f"https://cdn.coverr.co/audios/{name}/preview.mp3?download=true"
    return {"id": name, "moods": list(moods), "duration": duration, "is_premium": False, "urls": {"preview_download": url}, **changes}


def track(name, moods=("Happy",), duration=90.0):
    return music.Track(name, tuple(moods), duration, item(name)["urls"]["preview_download"])


@pytest.fixture(scope="session")
def mp3(tmp_path_factory):
    path = tmp_path_factory.mktemp("musica") / "tom.mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=440:d=1", str(path)], check=True)
    return path.read_bytes()


@pytest.fixture
def coverr(monkeypatch, mp3):
    """Coverr falso: `items` são as faixas, `down` derruba tudo e `files` troca a resposta de um arquivo."""
    world = type("World", (), {"items": [], "down": False, "files": {}, "calls": []})()

    def answer(request):
        world.calls.append(request)
        if world.down:
            return httpx.Response(503)
        if request.url.host == "api.coverr.co":
            page = int(request.url.params["page"]) - music.FIRST_PAGE
            return httpx.Response(200, json={"hits": world.items[page * 20 : (page + 1) * 20]})
        return world.files.get(request.url.path, httpx.Response(200, content=mp3))

    monkeypatch.setattr(music.httpx, "Client", functools.partial(httpx.Client, transport=httpx.MockTransport(answer)))
    monkeypatch.setattr(music, "RETRY_SECONDS", 0)
    monkeypatch.setenv("COVERR_API_KEY", KEY)
    return world


def save(folder, *names, content=b"faixa"):
    """Faixas já baixadas, da usada há mais tempo para a mais recente."""
    folder.mkdir(exist_ok=True)
    for name in names:
        (folder / f"{name}.mp3").write_bytes(content)
    (folder / "usadas.json").write_text(json.dumps(names), encoding="utf-8")


def test_catalog_is_read_in_pages_of_20(coverr, tmp_path):
    coverr.items = [item(f"t{i}") for i in range(45)] + [item("pago", is_premium=True), item("../fora"), {"id": "torto"}]
    catalog = music.load_catalog_impl(str(tmp_path / "trilhas"), 0)
    assert [track.id for track in catalog] == [f"t{i}" for i in range(45)]
    assert len(coverr.calls) == 4  # três páginas e a vazia
    assert all(call.url.params["page_size"] == "20" and call.headers["x-api-key"] == KEY for call in coverr.calls)


def test_catalog_is_reused_for_a_week(coverr, tmp_path):
    coverr.items = [item("a")]
    music.load_catalog_impl(str(tmp_path), 0)
    seen = len(coverr.calls)
    assert music.load_catalog_impl(str(tmp_path), 6 * DAY) == [track("a")]
    assert len(coverr.calls) == seen
    coverr.items = [item("b")]
    assert music.load_catalog_impl(str(tmp_path), 8 * DAY) == [track("b")]


def test_old_catalog_is_better_than_none(coverr, tmp_path):
    coverr.items = [item("a")]
    music.load_catalog_impl(str(tmp_path), 0)
    coverr.down = True
    assert music.load_catalog_impl(str(tmp_path), 8 * DAY) == [track("a")]


@pytest.mark.parametrize("body", [[], {"hits": None}, {"outro": 1}, {"hits": [None, 3]}])
def test_strange_answer_is_an_empty_catalog(coverr, monkeypatch, tmp_path, body):
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json=body))
    client = httpx.Client
    monkeypatch.setattr(music.httpx, "Client", lambda **options: client(**{**options, "transport": transport}))
    assert music.load_catalog_impl(str(tmp_path), 0) == []


def test_pick_matches_mood_and_length():
    catalog = [track("curta", duration=30), track("triste", ["Sad"]), track("alegre")]
    assert music.pick_track(catalog, "Happy", 60, []).id == "alegre"
    assert music.pick_track(catalog, "Epic", 60, []).id == "triste"
    assert music.pick_track(catalog, "Happy", 200, []) is None


def test_pick_avoids_the_last_seven():
    catalog = [track(f"t{i}") for i in range(8)]
    assert music.pick_track(catalog, "Happy", 60, [f"t{i}" for i in range(7)]).id == "t7"
    other = track("outro", ["Sad"])
    assert music.pick_track([*catalog[:3], other], "Happy", 60, ["t1", "t0", "t2"]) == other
    assert music.pick_track(catalog[:3], "Happy", 60, ["t1", "t0", "t2"]).id == "t1"


def test_track_is_downloaded_once(coverr, tmp_path):
    coverr.items = [item("a")]
    first = music.fetch_music_impl("Happy", 60, str(tmp_path), 0)
    seen = len(coverr.calls)
    assert first == music.fetch_music_impl("Happy", 60, str(tmp_path), 1) == str(tmp_path / "a.mp3")
    assert len(coverr.calls) == seen
    assert json.loads((tmp_path / "usadas.json").read_text()) == ["a"]


@pytest.mark.parametrize(
    "url",
    [
        "http://cdn.coverr.co/a.mp3",
        "https://exemplo.com/a.mp3",
        "https://cdn.coverr.co.evil.com/a.mp3",
        "https://cdn.coverr.co@evil.com/a.mp3",
        "https://cdn.coverr.co/redireciona.mp3",
        "https://[x",
        "https://cdn.coverr.co/\x00",
        7,
    ],
)
def test_only_https_from_coverr_is_downloaded(coverr, tmp_path, url):
    coverr.files["/redireciona.mp3"] = httpx.Response(302, headers={"location": "https://evil.com/a.mp3"})
    coverr.items = [item("a", urls={"preview_download": url})]
    assert music.fetch_music_impl("Happy", 60, str(tmp_path), 0) is None
    assert {call.url.host for call in coverr.calls} <= {"api.coverr.co", "cdn.coverr.co"}


def test_failure_uses_a_saved_track(coverr, tmp_path):
    save(tmp_path, "antiga", "recente")
    coverr.down = True
    assert music.fetch_music_impl("Happy", 60, str(tmp_path), 0) == str(tmp_path / "antiga.mp3")
    assert len(coverr.calls) == 3
    assert json.loads((tmp_path / "usadas.json").read_text()) == ["recente", "antiga"]


def test_no_key_and_no_saved_track_is_none(coverr, monkeypatch, tmp_path):
    monkeypatch.setenv("COVERR_API_KEY", " ")
    assert music.load_catalog_impl(str(tmp_path), 0) == []
    assert music.fetch_music_impl("Happy", 60, str(tmp_path), 0) is None
    assert coverr.calls == []


def test_only_seven_tracks_are_kept(coverr, tmp_path):
    save(tmp_path, *[f"v{i}" for i in range(7)])
    (tmp_path / "minha.mp3").write_bytes(b"do dono")
    coverr.items = [item("nova")]
    music.fetch_music_impl("Happy", 60, str(tmp_path), 0)
    assert {path.stem for path in tmp_path.glob("*.mp3")} == {"minha", "nova", *[f"v{i}" for i in range(1, 7)]}


def test_key_and_mood_stay_out_of_the_log(coverr, tmp_path, caplog):
    caplog.set_level(logging.DEBUG)
    coverr.down = True
    music.fetch_music_impl("ClimaSecreto", 60, str(tmp_path), 0)
    assert "Coverr" in caplog.text
    assert KEY not in caplog.text and "ClimaSecreto" not in caplog.text


@pytest.mark.parametrize("content", [b"0" * (music.MAX_BYTES + 1), b"<html>erro</html>"], ids=["grande", "sem som"])
def test_huge_or_invalid_file_is_refused(coverr, tmp_path, content):
    coverr.items = [item("a")]
    coverr.files["/audios/a/preview.mp3"] = httpx.Response(200, content=content)
    assert music.fetch_music_impl("Happy", 60, str(tmp_path), 0) is None
    assert not list(tmp_path.glob("a*"))
