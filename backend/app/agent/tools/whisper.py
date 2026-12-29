from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

from faster_whisper import WhisperModel
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.agent.tools.ffmpeg import validate_safe_path


@lru_cache(maxsize=2)
def _load_model(model_size: str, device: str, compute_type: str) -> WhisperModel:
    return WhisperModel(model_size, device=device, compute_type=compute_type)


def numeral_tokens(vocab: dict[str, int]) -> list[int]:
    """Tokens com algarismos ou símbolos; sem eles, o Whisper escreve os números por extenso."""
    return sorted(
        index for token, index in vocab.items() if not token.startswith("<|") and any(c in "0123456789%$" for c in token)
    )


def transcribe_audio_impl(
    audio_path: str,
    output_json: str,
    language: str | None = "pt",
    model_size: Optional[str] = None,
    allowed_root: str = ".",
    spell_numbers: bool = False,
) -> dict[str, Any]:
    src = validate_safe_path(audio_path, allowed_root)
    dst = validate_safe_path(output_json, allowed_root)
    dst.parent.mkdir(parents=True, exist_ok=True)

    resolved_model = model_size or os.getenv("WHISPER_MODEL", "medium")
    device = os.getenv("WHISPER_DEVICE", "auto")
    compute_type = os.getenv(
        "WHISPER_COMPUTE_TYPE",
        "float16" if device == "cuda" else "int8",
    )

    model = _load_model(resolved_model, device, compute_type)
    segments_gen, info = model.transcribe(
        str(src),
        language=language,
        word_timestamps=True,
        vad_filter=True,
        suppress_tokens=[-1, *numeral_tokens(model.hf_tokenizer.get_vocab())] if spell_numbers else [-1],
    )

    segments_out: list[dict[str, Any]] = []
    full_text_parts: list[str] = []

    for idx, seg in enumerate(segments_gen):
        seg_text = seg.text.strip()
        full_text_parts.append(seg_text)
        words_out = [
            {
                "word": w.word.strip(),
                "start": round(float(w.start), 2),
                "end": round(float(w.end), 2),
            }
            for w in (seg.words or [])
            if w.word.strip()
        ]
        segments_out.append(
            {
                "id": idx,
                "start": round(float(seg.start), 2),
                "end": round(float(seg.end), 2),
                "text": seg_text,
                "words": words_out,
            }
        )

    payload = {
        "text": " ".join(full_text_parts),
        "language": info.language,
        "duration": round(float(info.duration), 2),
        "segments": segments_out,
    }
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"transcript_path": str(dst), "transcript": payload}


class TranscribeInput(BaseModel):
    audio_path: str = Field(description="Caminho do áudio WAV limpo (16kHz mono).")
    output_json: str = Field(description="Caminho de saída para transcript.json.")
    language: str | None = Field(default="pt", description="Código ISO do idioma; None detecta.")
    model_size: Optional[str] = Field(
        default=None, description="Modelo faster-whisper (ex: medium, large-v3-turbo)."
    )
    allowed_root: str = Field(default=".", description="Diretório raiz permitido.")
    spell_numbers: bool = Field(default=False, description="Escreve números por extenso.")


@tool("transcribe_audio", args_schema=TranscribeInput)
def transcribe_audio(
    audio_path: str,
    output_json: str,
    language: str | None = "pt",
    model_size: Optional[str] = None,
    allowed_root: str = ".",
    spell_numbers: bool = False,
) -> dict[str, Any]:
    """Transcreve áudio com timestamps por palavra usando faster-whisper e salva transcript.json."""
    return transcribe_audio_impl(
        audio_path=audio_path,
        output_json=output_json,
        language=language,
        model_size=model_size,
        allowed_root=allowed_root,
        spell_numbers=spell_numbers,
    )