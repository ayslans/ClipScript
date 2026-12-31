from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path

from openai import APIConnectionError

from app.agent.graph import build_video_agent_graph
from app.agent.state import PipelineState
from app.agent.tools.download import download_audio_impl
from app.agent.tools.voice import release_models
from app.core.errors import UserError


def run_job(
    root: Path,
    job_id: str,
    source: str,
    voice_dir: Path | None,
    on_step: Callable[[str], None] = lambda step: None,
) -> str:
    """Executa um job e devolve o caminho do vídeo; a entrada é um link, uma mídia ou um roteiro pronto (.txt)."""
    job_dir = root / "jobs" / job_id
    input_dir = job_dir / "input"
    input_path, script_path = Path(), ""
    if source.endswith(".txt"):
        script_path = source
    elif source.startswith("https://"):
        on_step("download")
        input_path = Path(download_audio_impl(source, str(input_dir), str(root)))
    else:
        input_path = input_dir / f"input{Path(source).suffix}"
        input_dir.mkdir(parents=True)
        shutil.copy2(source, input_path)
    music = root / "assets" / "audio" / "music.mp3"

    state: PipelineState = {
        "job_id": job_id,
        "root_dir": str(root),
        "job_dir": str(job_dir),
        "input_path": str(input_path),
        "music_path": str(music) if music.is_file() else None,
        "voice_dir": str(voice_dir) if voice_dir else None,
        "design_md_path": str(root / "config" / "DESIGN.md"),
        "scenes_dir": str(job_dir / "scenes"),
        "log_path": str(job_dir / "intermediate" / "pipeline.log"),
        "metadata": {},
        "audio_clean_path": "",
        "transcript_path": "",
        "script_path": script_path,
        "voice_path": "",
        "mood": "",
        "animation_path": "",
        "storyboard_path": "",
        "attempt": 0,
        "max_attempts": 3,
        "validation_passed": False,
        "validation_errors": "",
        "snapshot_paths": [],
        "output_video_path": "",
        "status": "running",
        "error_message": "",
    }
    try:
        for mode, event in build_video_agent_graph().stream(state, stream_mode=["tasks", "values"]):
            if mode == "values":
                state = event
            elif "input" in event:  # o evento de término traz "result" no lugar
                on_step(event["name"])
    except APIConnectionError as error:
        raise UserError("Sem conexão com a OpenAI. Verifique a internet e tente de novo.") from error
    finally:
        release_models()  # um vídeo que falha na narração não pode segurar os modelos na memória
    if state["status"] == "failed":
        raise UserError(state["error_message"])
    return state["output_video_path"]
