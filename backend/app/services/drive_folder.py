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
TEST_FILE = "NEW.md"  # só para testes: não mexe nos vídeos da semana
WEEK_SIZE = 7
ARCHIVE = "SEMANA-ANTERIOR"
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


def read_scripts_file(name: str) -> str:
    with _open_folder() as folder:
        path = folder / name
        if not path.is_file():
            raise UserError(f"Coloque o arquivo {name} na pasta do Google Drive.")
        if path.stat().st_size > MAX_FILE_BYTES:
            raise UserError(f"O arquivo {name} é grande demais.")
        content = path.read_bytes()
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError as error:
        raise UserError(f"O arquivo {name} precisa estar em UTF-8.") from error


def read_week_file() -> str:
    return read_scripts_file(WEEK_FILE)


def archive_week() -> None:
    """Move os vídeos atuais para ARCHIVE. O marcador impede que repetir uma mudança interrompida apague o já movido."""
    names = [video_name(slot) for slot in range(WEEK_SIZE)]
    with _open_folder() as folder:
        archive, marker = folder / ARCHIVE, folder / ARCHIVE / ".movendo"
        current = [name for name in names if (folder / name).is_file()]
        if not marker.exists():
            if not current:
                return
            archive.mkdir(exist_ok=True)
            for name in names:
                (archive / name).unlink(missing_ok=True)
            marker.touch()
        for name in current:
            os.replace(folder / name, archive / name)
        marker.unlink()


def save_video(video: Path, name: str) -> None:
    if not video.is_file():
        raise UserError("O arquivo do vídeo não está mais no computador.")
    with _open_folder() as folder:
        partial = folder / f"{name}.part"
        try:
            # copy2 falharia: a pasta do Windows não aceita as permissões do Linux.
            shutil.copyfile(video, partial)
            os.replace(partial, folder / name)
        except OSError:
            partial.unlink(missing_ok=True)
            raise


def save_week_video(video: Path, slot: int) -> None:
    save_video(video, video_name(slot))
