import sys
from pathlib import Path

import pytest
import yt_dlp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import download_tools
from scripts.download_tools import download_audio_impl, validate_video_url
from scripts.errors import UserError

URL = "https://www.youtube.com/watch?v=abc"


@pytest.mark.parametrize("host", ["www.youtube.com", "youtu.be", "www.instagram.com", "vm.tiktok.com", "YouTube.com"])
def test_accepts_known_hosts(host):
    assert validate_video_url(f" https://{host}/abc ") == f"https://{host}/abc"


@pytest.mark.parametrize(
    "url",
    [
        "http://youtube.com/watch?v=a",
        "https://youtube.com.evil.com/a",
        "https://127.0.0.1/a",
        "https://user@youtube.com/a",
        "https://youtube.com:8443/a",
        "https://youtube.com:porta/a",
        "https://[youtube.com/a",
        "file:///etc/passwd",
        "",
    ],
)
def test_rejects_url(url):
    with pytest.raises(UserError, match="YouTube, Instagram ou TikTok"):
        validate_video_url(url)


@pytest.mark.parametrize(
    "url", ["https://www.youtube.com/watch?v=abcdefghijk&list=RDabc&index=2", "https://youtu.be/abcdefghijk?list=PLabc"]
)
def test_video_inside_playlist_is_downloadable(url):
    from yt_dlp.extractor.youtube import YoutubeIE

    cleaned = validate_video_url(url)
    assert YoutubeIE.suitable(cleaned) and "abcdefghijk" in cleaned


def fake_downloader(monkeypatch, info, error=None):
    """Simula o yt-dlp: aplica o match_filter e grava o áudio."""
    captured = {}

    class FakeYDL:
        def __init__(self, opts):
            captured.update(opts)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def extract_info(self, url, download):
            if error:
                raise yt_dlp.utils.DownloadError(error)
            if captured["match_filter"](info, incomplete=False) is None:
                Path(captured["outtmpl"].replace("%(ext)s", "m4a")).write_bytes(b"audio")
            return info

    monkeypatch.setattr(download_tools.yt_dlp, "YoutubeDL", FakeYDL)
    return captured


def test_download_options(monkeypatch, tmp_path):
    opts = fake_downloader(monkeypatch, {"duration": 600})
    assert download_audio_impl(URL, str(tmp_path / "input"), str(tmp_path)) == str(tmp_path / "input" / "input.m4a")
    assert opts["format"] == "bestaudio/best" and opts["noplaylist"] is True
    assert opts["max_filesize"] == 200 * 1024 * 1024 and "node" in opts["js_runtimes"]


def test_only_allowed_extractors_load():
    with yt_dlp.YoutubeDL({"quiet": True, "allowed_extractors": download_tools.EXTRACTORS}) as ydl:
        names = {ie.IE_NAME.lower() for ie in ydl._ies.values()}
    assert names == {"youtube", "instagram", "tiktok", "vm.tiktok"}


@pytest.mark.parametrize(
    ("info", "message"),
    [({"duration": 601}, "10 minutos"), ({"is_live": True}, "ao vivo"), ({"live_status": "is_upcoming"}, "ao vivo")],
)
def test_rejects_long_or_live(monkeypatch, tmp_path, info, message):
    fake_downloader(monkeypatch, info)
    with pytest.raises(UserError, match=message):
        download_audio_impl(URL, str(tmp_path / "input"), str(tmp_path))


def test_private_video_message(monkeypatch, tmp_path):
    fake_downloader(monkeypatch, {}, error="ERROR: Private video. Sign in")
    with pytest.raises(UserError, match="Não foi possível baixar o vídeo"):
        download_audio_impl(URL, str(tmp_path / "input"), str(tmp_path))
