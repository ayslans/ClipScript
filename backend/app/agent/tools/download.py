from __future__ import annotations

from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit

import yt_dlp

from app.agent.tools.ffmpeg import validate_safe_path
from app.core.errors import UserError

# Lista fixa: sem ela, a API poderia ser usada para acessar endereços da rede interna.
ALLOWED_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "youtu.be",
    "instagram.com",
    "www.instagram.com",
    "tiktok.com",
    "www.tiktok.com",
    "vm.tiktok.com",
}
EXTRACTORS = ["youtube", "instagram", "tiktok", r"vm\.tiktok"]
MAX_SECONDS = 600
MAX_BYTES = 200 * 1024 * 1024


def validate_video_url(url: str) -> str:
    url = url.strip()
    try:
        parts = urlsplit(url)
        valid = parts.scheme == "https" and parts.netloc.lower() in ALLOWED_HOSTS
    except ValueError:
        valid = False
    if not valid:
        raise UserError("Use um link https do YouTube, Instagram ou TikTok.")
    # Com "list", o yt-dlp trata o link como playlist, mesmo que ele aponte para um vídeo.
    query = [(key, value) for key, value in parse_qsl(parts.query) if key != "list"]
    return parts._replace(query=urlencode(query)).geturl()


def _rejection(info: dict[str, Any]) -> str | None:
    if info.get("is_live") or info.get("live_status") in ("is_live", "is_upcoming"):
        return "Transmissões ao vivo não são aceitas."
    if (info.get("duration") or 0) > MAX_SECONDS:
        return "O vídeo de exemplo passa de 10 minutos."
    return None


def download_audio_impl(url: str, output_dir: str, allowed_root: str = ".") -> str:
    """Baixa só o áudio do vídeo público e devolve o caminho do arquivo."""
    url = validate_video_url(url)
    out_dir = validate_safe_path(output_dir, allowed_root)
    out_dir.mkdir(parents=True, exist_ok=True)
    rejections = []

    def match_filter(info: dict[str, Any], *, incomplete: bool) -> str | None:
        reason = _rejection(info)
        if reason:
            rejections.append(reason)
        return reason

    options = {
        "format": "bestaudio/best",
        "outtmpl": str(out_dir / "input.%(ext)s"),
        "allowed_extractors": EXTRACTORS,
        "js_runtimes": {"node": {}},
        "match_filter": match_filter,
        "max_filesize": MAX_BYTES,
        "noplaylist": True,
        "socket_timeout": 30,
        "quiet": True,
        "noprogress": True,
    }
    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            ydl.extract_info(url, download=True)
    except yt_dlp.utils.DownloadError as error:
        raise UserError(
            "Não foi possível baixar o vídeo. Confira o link e se o vídeo é público; "
            "a plataforma também pode ter recusado o acesso."
        ) from error
    if rejections:
        raise UserError(rejections[0])
    # Arquivo acima de MAX_BYTES é ignorado pelo yt-dlp sem erro.
    audio = next((p for p in out_dir.glob("input.*") if p.suffix != ".part"), None)
    if audio is None:
        raise UserError("O arquivo do vídeo de exemplo é grande demais.")
    return str(audio)
