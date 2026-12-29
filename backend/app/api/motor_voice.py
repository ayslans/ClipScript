"""Entrega ao motor de vídeo a narração que o ClipScript já gravou."""

from __future__ import annotations

import os
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.agent.tools.motor import MIN_KEY_LENGTH


def require_motor(request: Request) -> None:
    key = os.getenv("MOTOR_KEY", "")
    # O Starlette decodifica cabeçalhos em latin-1; voltar aos bytes evita erro com acentos.
    sent = request.headers.get("Authorization", "").encode("latin-1")
    if len(key) < MIN_KEY_LENGTH or not secrets.compare_digest(sent, f"Bearer {key}".encode()):
        raise HTTPException(401, "Rota restrita ao motor de vídeo.", headers={"WWW-Authenticate": "Bearer"})


class SpeechRequest(BaseModel):
    voice: str = Field(pattern=r"^[0-9a-f]{8}$")


router = APIRouter(prefix="/motor/v1", include_in_schema=False, dependencies=[Depends(require_motor)])


@router.post("/audio/speech")
def get_narration(speech: SpeechRequest, request: Request) -> FileResponse:
    path = request.app.state.queue.jobs_dir / speech.voice / "intermediate" / "voz.mp3"
    if not path.is_file():
        raise HTTPException(404, "A narração ainda não está pronta.")
    return FileResponse(path, media_type="audio/mpeg")
