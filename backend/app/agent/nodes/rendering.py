from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from app.agent.llm import get_llm
from app.agent.schemas import ScenePlan
from app.agent.state import PipelineState
from app.agent.tools.ffmpeg import run_ffmpeg
from app.agent.tools.hyperframes import hyperframes_render
from app.agent.tools.scene_renderer import render_scenes


def plan_scenes_node(state: PipelineState) -> dict[str, Any]:
    """Entrada só de áudio: o LLM escolhe o conteúdo das cenas e o Python desenha."""
    transcript = json.loads(Path(state["transcript_path"]).read_text(encoding="utf-8"))
    if not any(segment["words"] for segment in transcript["segments"]):
        raise ValueError("Nenhuma fala reconhecida no áudio.")

    plan = get_llm().with_structured_output(ScenePlan).invoke(
        [
            SystemMessage(
                content=(
                    "Você é um diretor de motion graphics. Divida a fala em cenas de 4 a 7 segundos, "
                    "a primeira em 0, cada uma com um título e um ícone. "
                    "O start de cada cena é o start de uma palavra do transcript em que a ideia muda. "
                    "O título tem de 2 a 5 palavras em português e resume a ideia sem repetir a legenda, "
                    "que já mostra a fala. O ícone representa o sentido da fala. Não invente fatos."
                )
            ),
            HumanMessage(
                content=(
                    f"DURAÇÃO: {state['metadata']['duration']} s\n\n"
                    f"TRANSCRIPT.JSON:\n{json.dumps(transcript, ensure_ascii=False)}"
                )
            ),
        ]
    )
    storyboard_path = Path(state["job_dir"]) / "intermediate" / "storyboard.json"
    storyboard_path.write_text(json.dumps(plan.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
    return {"storyboard_path": str(storyboard_path)}


def add_music(state: PipelineState, voiced_mp4: str, final_mp4: str) -> None:
    """Mistura a trilha, se houver. O arquivo final só aparece depois de pronto."""
    partial_mp4 = str(Path(final_mp4).with_name("output_partial.mp4"))
    if state.get("music_path"):
        run_ffmpeg.invoke(
            {
                "action": "mix_ducking",
                "input_path": voiced_mp4,
                "music_path": state["music_path"],
                "output_path": partial_mp4,
                "music_volume": 0.25,
                "allowed_root": state["root_dir"],
                "log_path": state["log_path"],
            }
        )
    else:
        shutil.copy2(voiced_mp4, partial_mp4)
    os.replace(partial_mp4, final_mp4)


def render_node(state: PipelineState) -> dict[str, Any]:
    out_dir = Path(state["job_dir"]) / "output"
    raw_mp4 = str(out_dir / "render_raw.mp4")
    voiced_mp4 = str(out_dir / "render_voiced.mp4")
    final_mp4 = str(out_dir / "output_final.mp4")

    has_video = state["metadata"]["has_video"]
    common = {"output_mp4": raw_mp4, "allowed_root": state["root_dir"], "log_path": state["log_path"]}
    if has_video:
        hyperframes_render.invoke({**common, "project_dir": state["scenes_dir"]})
    else:
        render_scenes.invoke(
            {
                **common,
                "storyboard_json": state["storyboard_path"],
                "transcript_json": state["transcript_path"],
                "duration": state["metadata"]["duration"],
            }
        )

    # O áudio limpo só substitui o original quando os cortes de silêncio mudaram a sincronia.
    voice_path = state["input_path"] if has_video else state["audio_clean_path"]
    run_ffmpeg.invoke(
        {
            "action": "mux_voice",
            "input_path": raw_mp4,
            "voice_path": voice_path,
            "output_path": voiced_mp4,
            "allowed_root": state["root_dir"],
            "log_path": state["log_path"],
        }
    )

    add_music(state, voiced_mp4, final_mp4)
    return {"output_video_path": final_mp4, "status": "completed"}


def fail_node(state: PipelineState) -> dict[str, Any]:
    error_file = Path(state["job_dir"]) / "intermediate" / "failure_report.json"
    error_file.write_text(
        json.dumps(
            {
                "job_id": state["job_id"],
                "attempts": state["attempt"],
                "validation_errors": state["validation_errors"],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return {
        "status": "failed",
        "error_message": f"Limite de {state['max_attempts']} tentativas atingido.",
    }
