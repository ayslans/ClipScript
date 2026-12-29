from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from app.agent.state import PipelineState
from app.agent.tools.download import MAX_SECONDS
from app.agent.tools.ffmpeg import run_ffmpeg
from app.agent.tools.whisper import transcribe_audio
from app.core.errors import UserError


def ingest_node(state: PipelineState) -> dict[str, Any]:
    job_dir = Path(state["job_dir"])
    for sub in ("input", "intermediate", "snapshots", "output"):
        (job_dir / sub).mkdir(parents=True, exist_ok=True)

    metadata = run_ffmpeg.invoke(
        {
            "action": "inspect",
            "input_path": state["input_path"],
            "allowed_root": state["root_dir"],
            "log_path": state["log_path"],
        }
    )
    if not metadata["has_audio"]:
        raise UserError("O arquivo não tem áudio.")
    # Algumas plataformas não informam a duração antes do download.
    if state["voice_dir"] and metadata["duration"] > MAX_SECONDS:
        raise UserError("O vídeo de exemplo passa de 10 minutos.")
    # A composição só acessa mídia dentro do próprio projeto HyperFrames.
    if metadata["has_video"] and not state["voice_dir"]:
        scenes_dir = Path(state["scenes_dir"])
        scenes_dir.mkdir(parents=True, exist_ok=True)
        source = Path(state["input_path"])
        shutil.copy2(source, scenes_dir / f"source{source.suffix}")
    return {"metadata": metadata, "status": "running"}


def preprocess_audio_node(state: PipelineState) -> dict[str, Any]:
    wav_path = str(Path(state["job_dir"]) / "intermediate" / "audio_clean.wav")
    # Mantemos remove_silence=False por padrão para preservar sincronia em vídeos gravados;
    # ative apenas para narrações somente em áudio ou quando aplicar cortes no vídeo base.
    is_audio_only = not state["metadata"].get("has_video", False)
    result = run_ffmpeg.invoke(
        {
            "action": "extract_clean_audio",
            "input_path": state["input_path"],
            "output_path": wav_path,
            "remove_silence": is_audio_only,
            "allowed_root": state["root_dir"],
            "log_path": state["log_path"],
        }
    )
    return {"audio_clean_path": result["output_path"]}


def transcribe_node(state: PipelineState) -> dict[str, Any]:
    transcript_path = str(Path(state["job_dir"]) / "intermediate" / "transcript.json")
    result = transcribe_audio.invoke(
        {
            "audio_path": state["audio_clean_path"],
            "output_json": transcript_path,
            # O exemplo pode estar em outro idioma; o roteiro sai sempre em português.
            "language": None if state["voice_dir"] else "pt",
            "allowed_root": state["root_dir"],
        }
    )
    # Em entrada só de áudio, o corte de silêncio encurta a mídia em relação ao original.
    metadata = state["metadata"]
    duration = metadata["duration"] if metadata["has_video"] else result["transcript"]["duration"]
    return {
        "transcript_path": result["transcript_path"],
        "metadata": {**metadata, "duration": duration},
    }
