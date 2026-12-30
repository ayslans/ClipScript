"""Música de fundo do Coverr, escolhida pelo clima; só as últimas faixas usadas ficam guardadas."""

from __future__ import annotations

import json
import logging
import os
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx

from app.agent.tools.ffmpeg import inspect_media_impl, validate_safe_path

logger = logging.getLogger("uvicorn.error")

CREDIT = "Videos by Coverr (coverr.co)"  # exigido na publicação pelo plano gratuito
CATALOG_URL = "https://api.coverr.co/audios"
FILE_HOST = "cdn.coverr.co"
CATALOG_SECONDS = 7 * 24 * 3600
FIRST_PAGE, PAGE_SIZE, MAX_PAGES = 0, 20, 50  # 100 por página estoura o tempo do Coverr
TIMEOUT, ATTEMPTS, RETRY_SECONDS = 20, 3, 2
KEPT_TRACKS = 7
MAX_BYTES = 15 * 1024 * 1024


@dataclass(frozen=True)
class Track:
    id: str
    moods: tuple[str, ...]
    duration: float
    url: str


def describe_error(error: Exception) -> str:
    # Sem str(error): a mensagem de um cabeçalho recusado pelo httpx traz a chave.
    status = f" {error.response.status_code}" if isinstance(error, httpx.HTTPStatusError) else ""
    return type(error).__name__ + status


def _read_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write_json(path: Path, data: Any) -> None:
    part = path.with_suffix(".part")
    part.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(part, path)


def _get(client: httpx.Client, url: str, **request: Any) -> bytes:
    """Tenta três vezes; redirecionamento conta como erro."""
    for attempt in range(1, ATTEMPTS + 1):
        try:
            with client.stream("GET", url, **request) as response:
                response.raise_for_status()
                content = bytearray()
                for chunk in response.iter_bytes():
                    content += chunk
                    if len(content) > MAX_BYTES:
                        raise ValueError("arquivo grande demais")
                return bytes(content)
        except httpx.HTTPError:
            if attempt == ATTEMPTS:
                raise
            time.sleep(RETRY_SECONDS)
    raise AssertionError("inalcançável")


def _parse_track(item: Any) -> Track | None:
    try:
        moods = tuple(mood for mood in item["moods"] if isinstance(mood, str) and len(mood) <= 40)
        track = Track(item["id"], moods, float(item["duration"]), str(item["urls"]["preview_download"]))
        is_usable = re.fullmatch(r"[A-Za-z0-9_-]+", track.id) and not item.get("is_premium")
        return track if is_usable else None
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def load_catalog_impl(cache_dir: str, now: float) -> list[Track]:
    """Faixas do Coverr, lidas uma vez por semana; vazio sem chave ou sem resposta."""
    key = os.getenv("COVERR_API_KEY", "").strip()
    if not key:
        return []
    path = validate_safe_path(Path(cache_dir) / "catalogo.json", cache_dir)
    saved = _read_json(path, {"saved_at": None, "tracks": []})
    old = [Track(**{**track, "moods": tuple(track["moods"])}) for track in saved["tracks"]]
    if saved["saved_at"] is not None and now - saved["saved_at"] < CATALOG_SECONDS:
        return old
    items: list[Any] = []
    try:
        with httpx.Client(timeout=TIMEOUT) as client:
            for page in range(FIRST_PAGE, FIRST_PAGE + MAX_PAGES):
                params = {"page": page, "page_size": PAGE_SIZE}
                hits = json.loads(_get(client, CATALOG_URL, params=params, headers={"x-api-key": key}))["hits"]
                if not hits:
                    break
                items += hits
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        logger.warning("Catálogo de músicas do Coverr indisponível: %s", describe_error(error))
        return old
    tracks = list({track.id: track for track in map(_parse_track, items) if track}.values())
    if not tracks:
        return old
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_json(path, {"saved_at": now, "tracks": [asdict(track) for track in tracks]})
    return tracks


def pick_track(catalog: list[Track], mood: str, seconds: float, recent: list[str]) -> Track | None:
    """Uma faixa do clima que cubra o vídeo; `recent` vai da usada há mais tempo à última."""
    long_enough = [track for track in catalog if track.duration >= seconds]
    # O clima cede antes da variedade.
    fresh = [track for track in long_enough if track.id not in recent[-KEPT_TRACKS:]] or long_enough
    fitting = [track for track in fresh if mood in track.moods] or fresh
    return min(fitting, key=lambda track: recent.index(track.id) if track.id in recent else -1, default=None)


def _download(track: Track, target: Path) -> bool:
    part = target.with_suffix(".part")
    try:
        url = urlsplit(track.url)
        if url.scheme != "https" or url.netloc != FILE_HOST:
            raise ValueError("endereço fora do Coverr")
        with httpx.Client(timeout=TIMEOUT, follow_redirects=False) as client:
            content = _get(client, track.url)
        part.write_bytes(content)
        if not inspect_media_impl(str(part), str(target.parent))["has_audio"]:
            raise ValueError("arquivo sem áudio")
        os.replace(part, target)
        return True
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, RuntimeError, OSError) as error:
        logger.warning("Música do Coverr descartada: %s", describe_error(error))
        return False
    finally:
        part.unlink(missing_ok=True)


def fetch_music_impl(mood: str, seconds: float, cache_dir: str, now: float) -> str | None:
    """Caminho da faixa; sem Coverr, uma já guardada; None quando não há nenhuma."""
    folder = Path(cache_dir).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    used: list[str] = _read_json(folder / "usadas.json", [])

    def file(track_id: str) -> Path:
        return validate_safe_path(folder / f"{track_id}.mp3", folder)

    track = pick_track(load_catalog_impl(cache_dir, now), mood, seconds, used)
    if track and (file(track.id).is_file() or _download(track, file(track.id))):
        chosen = track.id
    else:
        chosen = next((name for name in used if file(name).is_file()), "")
    if not chosen:
        return None
    used = [*(name for name in used if name != chosen), chosen]
    for name in used[:-KEPT_TRACKS]:
        file(name).unlink(missing_ok=True)
    _write_json(folder / "usadas.json", used)
    return str(file(chosen))
