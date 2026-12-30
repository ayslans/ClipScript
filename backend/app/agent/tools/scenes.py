from __future__ import annotations

import logging
import os
import shutil
import subprocess
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any, NamedTuple

import httpx

from app.agent.tools.ffmpeg import _run_media_cmd, validate_safe_path
from app.agent.tools.motor import CLIP_SECONDS, describe_error
from app.core.errors import UserError

logger = logging.getLogger("uvicorn.error")
# Em INFO, o httpx escreve o endereço inteiro, e o Pixabay só aceita a chave no endereço.
logging.getLogger("httpx").setLevel(logging.WARNING)

WIDTH, HEIGHT = 1080, 1920
CACHE_SECONDS = 24 * 3600  # exigência da API do Pixabay
MAX_BYTES = 300 * 1024 * 1024
MAX_DOWNLOAD_FAILURES = 10

# shortcut: some quando a API reinicia; gravar em disco se as buscas repetidas chegarem ao limite.
_pixabay_cache: dict[str, tuple[float, list[Clip]]] = {}


class Clip(NamedTuple):
    source: str
    id: str
    url: str


def _hits(client: httpx.Client, source: str, url: str, **request: Any) -> list[dict[str, Any]] | None:
    """Resultados da busca; None se ela falhou."""
    try:
        response = client.get(url, **request)
        response.raise_for_status()
        return [hit for hit in response.json()["hits"] if isinstance(hit, dict)]
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        logger.warning("Busca de cenas no %s falhou: %s", source, describe_error(error))
        return None


def _pixabay_clip(hit: dict[str, Any]) -> tuple[bool, Clip] | None:
    """O menor arquivo que preenche o quadro sem ampliar, e se ele é horizontal."""
    try:
        files = [
            (file["width"] * file["height"], file["width"] > file["height"], file["url"])
            for file in hit["videos"].values()
            if file["url"].startswith("https://") and file["width"] >= WIDTH and file["height"] >= HEIGHT
        ]
        if not files or hit["duration"] < CLIP_SECONDS:
            return None
        _, landscape, url = min(files)
        return landscape, Clip("pixabay", str(hit["id"]), url)
    except (KeyError, TypeError, AttributeError):
        return None


def _search_pixabay(client: httpx.Client, term: str) -> list[Clip]:
    searched_at, clips = _pixabay_cache.get(term, (0.0, None))
    if clips is not None and time.monotonic() - searched_at < CACHE_SECONDS:
        return clips
    params = {
        "key": os.getenv("PIXABAY_API_KEY", ""),
        "q": term[:100],
        "safesearch": "true",
        "min_width": WIDTH,
        "min_height": HEIGHT,
        "per_page": 100,
    }
    hits = _hits(client, "Pixabay", "https://pixabay.com/api/videos/", params=params)
    if hits is None:
        return []
    # O Pixabay não filtra por orientação: os verticais vêm antes dos que serão cortados.
    found = sorted(filter(None, map(_pixabay_clip, hits)), key=lambda item: item[0])
    clips = [clip for _, clip in found]
    _pixabay_cache[term] = (time.monotonic(), clips)
    return clips


def _coverr_clip(hit: dict[str, Any]) -> Clip | None:
    try:
        url = hit["urls"]["mp4_download"]
        # Sem plano pago, os vídeos premium vêm com marca-d'água.
        usable = hit["is_vertical"] is True and not hit.get("is_premium") and float(hit["duration"]) >= CLIP_SECONDS
        return Clip("coverr", str(hit["id"]), url) if usable and url.startswith("https://") else None
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def _search_coverr(client: httpx.Client, term: str) -> list[Clip]:
    hits = _hits(
        client,
        "Coverr",
        "https://api.coverr.co/videos",
        params={"query": term, "filter": "is_vertical:true", "urls": "true", "page_size": 20},
        headers={"x-api-key": os.getenv("COVERR_API_KEY", "")},
    )
    return list(filter(None, map(_coverr_clip, hits or [])))


def _search(client: httpx.Client, term: str) -> Iterator[Clip]:
    """Cenas do Pixabay; o Coverr só é consultado quando elas acabam. Banco sem chave fica de fora."""
    if os.getenv("PIXABAY_API_KEY", "").strip():
        yield from _search_pixabay(client, term)
    if os.getenv("COVERR_API_KEY", "").strip():
        yield from _search_coverr(client, term)


def _download(client: httpx.Client, url: str, dst: Path) -> None:
    size = 0
    with client.stream("GET", url) as response, dst.open("wb") as file:
        response.raise_for_status()
        for chunk in response.iter_bytes():
            size += len(chunk)
            if size > MAX_BYTES:
                raise ValueError("cena grande demais")
            file.write(chunk)


def _prepare(src: Path, dst: Path, root: str, log_path: str | None) -> None:
    """Corta a cena para o quadro vertical, sem som, com a duração exata de um trecho."""
    frame = f"fps=30,scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,crop={WIDTH}:{HEIGHT},setsar=1"
    args = ["-y", "-t", str(CLIP_SECONDS), "-i", str(validate_safe_path(src, root)), "-map", "0:v:0", "-an"]
    # O tpad segura o último quadro: uma cena mais curta adiantaria todas as seguintes.
    args += ["-vf", f"{frame},tpad=stop_mode=clone:stop_duration={CLIP_SECONDS}", "-t", str(CLIP_SECONDS)]
    args += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p"]
    _run_media_cmd("ffmpeg", [*args, str(validate_safe_path(dst, root))], Path(log_path) if log_path else None)


def fetch_scenes_impl(
    terms: list[str], output_dir: str, allowed_root: str = ".", log_path: str | None = None
) -> list[str]:
    """Baixa uma cena por termo, na ordem da fala; termo sem cena recebe outra do assunto mais próximo."""
    folder = validate_safe_path(output_dir, allowed_root)
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    clips: list[Path] = []
    used: set[tuple[str, str]] = set()
    failures = 0
    part = folder / "cena.part"

    with httpx.Client(timeout=60, follow_redirects=True) as client:
        found = {term: _search(client, term) for term in terms}

        def fetch(index: int) -> Path | None:
            nonlocal failures
            nearest = sorted(range(len(terms)), key=lambda i: (abs(i - index), i))
            for term in dict.fromkeys(terms[i] for i in nearest):
                for clip in found[term]:
                    if (clip.source, clip.id) in used:
                        continue
                    used.add((clip.source, clip.id))
                    dst = folder / f"{index:03d}-{clip.source}.mp4"
                    try:
                        _download(client, clip.url, part)
                        _prepare(part, dst, allowed_root, log_path)
                        return dst
                    except (httpx.HTTPError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
                        dst.unlink(missing_ok=True)
                        logger.warning("Cena %s do %s descartada: %s", clip.id, clip.source, describe_error(error))
                        failures += 1
                        if failures == MAX_DOWNLOAD_FAILURES:
                            raise UserError("Não foi possível baixar as cenas. Tente de novo mais tarde.") from None
                    finally:
                        part.unlink(missing_ok=True)
            return None

        for index in range(len(terms)):
            clip = fetch(index)
            if not clip:
                if not clips:
                    raise UserError(
                        "Nenhuma cena foi encontrada no Pixabay nem no Coverr. "
                        "Confira PIXABAY_API_KEY e COVERR_API_KEY ou tente de novo em uma hora."
                    )
                # Cópia, e não o mesmo arquivo: o motor reordena arquivos repetidos.
                clip = clips[-1].with_name(f"{index:03d}{clips[-1].name[3:]}")
                shutil.copyfile(clips[-1], clip)
            clips.append(clip)
    return [str(clip) for clip in clips]


def uses_coverr(scenes_dir: str) -> bool:
    return any(Path(scenes_dir).glob("*-coverr.mp4"))
