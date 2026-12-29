"""Pasta do Google Drive montada pela WSL: lê os roteiros e guarda os vídeos da semana."""

from __future__ import annotations

import logging
import os
import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from app.core.errors import UserError

logger = logging.getLogger("uvicorn.error")

WEEK_FILE = "SEMANANEWROTEIROCOMPLETO.md"
WEEK_SIZE = 7
MAX_FILE_BYTES = 1_000_000


@contextmanager
def _open_folder() -> Iterator[Path]:
    unavailable = UserError(
        "A pasta do Google Drive não está disponível. Confira se o Google Drive está aberto no Windows."
    )
    folder = os.getenv("DRIVE_FOLDER")
    # Sem a montagem, o caminho existe vazio no disco da WSL, e o vídeo ficaria perdido ali.
    if not folder or not os.path.ismount(folder):
        raise unavailable
    try:
        yield Path(folder)
    except OSError as error:
        logger.warning("Falha na pasta do Google Drive: %s", error)
        raise unavailable from error


def video_name(slot: int) -> str:
    return f"SEMANANEW{slot}.mp4"


def read_week_file() -> str:
    with _open_folder() as folder:
        path = folder / WEEK_FILE
        if not path.is_file():
            raise UserError(f"Coloque o arquivo {WEEK_FILE} na pasta do Google Drive.")
        if path.stat().st_size > MAX_FILE_BYTES:
            raise UserError(f"O arquivo {WEEK_FILE} é grande demais.")
        content = path.read_bytes()
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError as error:
        raise UserError(f"O arquivo {WEEK_FILE} precisa estar em UTF-8.") from error


def clear_week() -> None:
    with _open_folder() as folder:
        for slot in range(WEEK_SIZE):
            (folder / video_name(slot)).unlink(missing_ok=True)


def save_week_video(video: Path, slot: int) -> None:
    if not video.is_file():
        raise UserError("O arquivo do vídeo não está mais no computador.")
    with _open_folder() as folder:
        partial = folder / f"{video_name(slot)}.part"
        try:
            # copy2 falharia: a pasta do Windows não aceita as permissões do Linux.
            shutil.copyfile(video, partial)
            os.replace(partial, folder / video_name(slot))
        except OSError:
            partial.unlink(missing_ok=True)
            raise
