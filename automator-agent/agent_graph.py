from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import uuid
from pathlib import Path
from typing import Any, Literal, Optional, TypedDict

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from scripts.ffmpeg_tools import run_ffmpeg
from scripts.hyperframes_tools import hyperframes_render, hyperframes_validate
from scripts.python_render_tools import ICONS, render_scenes
from scripts.whisper_tools import transcribe_audio

load_dotenv()

ALL_TOOLS = [run_ffmpeg, transcribe_audio, hyperframes_validate, hyperframes_render, render_scenes]


# --- Schemas de saída estruturada do LLM ---
class StoryboardBeat(BaseModel):
    start: float
    end: float
    kind: Literal["hook", "caption_karaoke", "stat_card", "title", "cta"]
    content: str
    visual_notes: str


class Storyboard(BaseModel):
    title: str
    duration: float
    beats: list[StoryboardBeat]


class Scene(BaseModel):
    start: float = Field(description="Início da cena em segundos.")
    title: str = Field(description="Título de 2 a 5 palavras em português.")
    icon: Literal[*ICONS]


class ScenePlan(BaseModel):
    scenes: list[Scene] = Field(min_length=1)


class HyperFramesCodeBundle(BaseModel):
    index_html: str = Field(description="Código completo de scenes/index.html")
    styles_css: str = Field(description="Código completo de scenes/styles.css")
    main_js: str = Field(description="Código completo de scenes/main.js com GSAP")


class VisualReview(BaseModel):
    approved: bool
    issues: list[str] = Field(
        default_factory=list,
        description="Problemas encontrados: overflow, corte em safe zone, baixo contraste, etc.",
    )


# --- Estado do Grafo ---
class PipelineState(TypedDict):
    job_id: str
    root_dir: str
    job_dir: str
    input_path: str
    music_path: Optional[str]
    design_md_path: str
    scenes_dir: str
    log_path: str
    metadata: dict[str, Any]
    audio_clean_path: str
    transcript_path: str
    storyboard_path: str
    attempt: int
    max_attempts: int
    validation_passed: bool
    validation_errors: str
    snapshot_paths: list[str]
    output_video_path: str
    status: Literal["running", "completed", "failed"]
    error_message: str


def _get_llm() -> ChatOpenAI:
    return ChatOpenAI(model=os.getenv("LLM_MODEL", "gpt-6.1-terra"))


def _image_to_data_url(path: Path) -> str:
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _video_tag(metadata: dict[str, Any]) -> str:
    return (
        f'<video id="source-video" class="clip" src="source{Path(metadata["file"]).suffix}" '
        f'data-start="0" data-duration="{metadata["duration"]}" data-track-index="0" muted playsinline></video>'
    )


def _composition_template(metadata: dict[str, Any]) -> str:
    return f"""<!doctype html>
<html lang="pt">
  <head>
    <meta charset="utf-8">
    <link rel="stylesheet" href="styles.css">
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{metadata["duration"]}" data-width="{metadata["width"]}" data-height="{metadata["height"]}">
      {_video_tag(metadata)}
      <!-- gráficos: class="clip", id único, data-start, data-duration e data-track-index="1" ou maior -->
    </div>
    <script src="main.js"></script>
  </body>
</html>"""


# --- Nós do Pipeline ---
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
    # A composição só acessa mídia dentro do próprio projeto HyperFrames.
    if metadata["has_video"]:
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
            "language": "pt",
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


def plan_scenes_node(state: PipelineState) -> dict[str, Any]:
    """Entrada só de áudio: o LLM escolhe o conteúdo das cenas e o Python desenha."""
    transcript = json.loads(Path(state["transcript_path"]).read_text(encoding="utf-8"))
    if not any(segment["words"] for segment in transcript["segments"]):
        raise ValueError("Nenhuma fala reconhecida no áudio.")

    plan = _get_llm().with_structured_output(ScenePlan).invoke(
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


def storyboard_node(state: PipelineState) -> dict[str, Any]:
    transcript = json.loads(Path(state["transcript_path"]).read_text(encoding="utf-8"))
    design_md = Path(state["design_md_path"]).read_text(encoding="utf-8")

    llm = _get_llm().with_structured_output(Storyboard)
    storyboard = llm.invoke(
        [
            SystemMessage(
                content=(
                    "Você é um diretor de motion graphics. Crie um storyboard em português "
                    "alinhado aos timestamps de palavras do transcript e às regras do DESIGN.md. "
                    "Os gráficos são sobrepostos ao vídeo original, "
                    "que ocupa o quadro inteiro: não planeje fundos opacos nem cubra o rosto de quem fala."
                )
            ),
            HumanMessage(
                content=(
                    f"DESIGN.md:\n{design_md}\n\n"
                    f"METADADOS:\n{json.dumps(state['metadata'], ensure_ascii=False)}\n\n"
                    f"TRANSCRIPT.JSON:\n{json.dumps(transcript, ensure_ascii=False)}"
                )
            ),
        ]
    )

    sb_path = Path(state["job_dir"]) / "intermediate" / "storyboard.json"
    sb_path.write_text(
        json.dumps(storyboard.model_dump(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return {"storyboard_path": str(sb_path)}


def generate_code_node(state: PipelineState) -> dict[str, Any]:
    next_attempt = state["attempt"] + 1
    design_md = Path(state["design_md_path"]).read_text(encoding="utf-8")
    transcript = Path(state["transcript_path"]).read_text(encoding="utf-8")
    storyboard = Path(state["storyboard_path"]).read_text(encoding="utf-8")

    scenes_dir = Path(state["scenes_dir"])
    feedback_block = ""
    if state.get("validation_errors"):
        previous_code = "\n\n".join(
            f"--- {name}\n{(scenes_dir / name).read_text(encoding='utf-8')}"
            for name in ("index.html", "styles.css", "main.js")
        )
        feedback_block = (
            f"\n\nCÓDIGO DA TENTATIVA ANTERIOR (altere só o necessário):\n{previous_code}"
            f"\n\nCORRIJA OBRIGATORIAMENTE ESTES ERROS DA TENTATIVA ANTERIOR:\n"
            f"{state['validation_errors']}"
        )

    llm = _get_llm().with_structured_output(HyperFramesCodeBundle)
    bundle = llm.invoke(
        [
            SystemMessage(
                content=(
                    "Você escreve composições HyperFrames em HTML5, CSS3 e JS (GSAP). "
                    "Respeite as safe zones, tipografia e paleta do DESIGN.md. "
                    "Sincronize cada palavra e cena com os campos start/end em segundos. "
                    "Parta do MODELO de index.html e mantenha suas tags exatamente como estão. "
                    "O source-video preenche o quadro (position absolute, width e height 100%, "
                    "object-fit cover, z-index 0) e os gráficos ficam acima dele, sem fundo opaco de tela cheia. "
                    "Só o núcleo do GSAP está carregado: não use plugins, como o TextPlugin. "
                    "Na legenda, mostre no máximo 4 palavras por vez, cada uma em um span próprio no HTML; "
                    "mostre cada grupo e destaque cada palavra animando opacity e color. "
                    "Use box-sizing border-box e dimensões em px que caibam no quadro, com as margens do DESIGN.md. "
                    "Anime com GSAP filhos dos elementos .clip, nunca o próprio .clip. "
                    'Em main.js, crie uma única gsap.timeline({ paused: true }) e registre-a em '
                    'window.__timelines["main"]; nunca chame play() nem controle a mídia.'
                )
            ),
            HumanMessage(
                content=(
                    f"Tentativa {next_attempt} de {state['max_attempts']}.\n\n"
                    f"MODELO de index.html:\n{_composition_template(state['metadata'])}\n\n"
                    f"DESIGN.md:\n{design_md}\n\n"
                    f"STORYBOARD:\n{storyboard}\n\n"
                    f"TRANSCRIPT:\n{transcript}"
                    f"{feedback_block}"
                )
            ),
        ]
    )

    scenes_dir.mkdir(parents=True, exist_ok=True)
    (scenes_dir / "index.html").write_text(bundle.index_html, encoding="utf-8")
    (scenes_dir / "styles.css").write_text(bundle.styles_css, encoding="utf-8")
    (scenes_dir / "main.js").write_text(bundle.main_js, encoding="utf-8")

    return {"attempt": next_attempt}


def validate_node(state: PipelineState) -> dict[str, Any]:
    index_html = (Path(state["scenes_dir"]) / "index.html").read_text(encoding="utf-8")
    if _video_tag(state["metadata"]) not in index_html:
        return {
            "validation_passed": False,
            "validation_errors": f"index.html deve conter exatamente: {_video_tag(state['metadata'])}",
            "snapshot_paths": [],
        }

    duration = float(state["metadata"].get("duration", 10.0))
    fps = float(state["metadata"].get("fps") or 30.0)
    sample_times = sorted({0.0, duration / 2, max(0.0, duration - 2 / fps)})

    snap_dir = str(Path(state["job_dir"]) / "snapshots")
    report = hyperframes_validate.invoke(
        {
            "project_dir": state["scenes_dir"],
            "snapshots_dir": snap_dir,
            "sample_times": sample_times,
            "allowed_root": state["root_dir"],
            "log_path": state["log_path"],
        }
    )

    if not report["ok"]:
        return {
            "validation_passed": False,
            "validation_errors": report["errors"],
            "snapshot_paths": report["snapshots"],
        }

    # Auditoria visual multimodal dos snapshots capturados
    snapshots = report["snapshots"]
    if not snapshots:
        return {
            "validation_passed": True,
            "validation_errors": "",
            "snapshot_paths": [],
        }

    design_md = Path(state["design_md_path"]).read_text(encoding="utf-8")
    content_blocks: list[dict[str, Any]] = [
        {
            "type": "text",
            "text": (
                "Analise os snapshots abaixo quanto a: texto cortado, overflow, "
                "elementos fora das safe zones e contraste conforme DESIGN.md:\n"
                "O vídeo original deve aparecer ao fundo, e os gráficos não podem cobrir o rosto de quem fala.\n"
                f"{design_md}"
            ),
        }
    ]
    for img_path in snapshots:
        content_blocks.append(
            {
                "type": "image_url",
                "image_url": {"url": _image_to_data_url(Path(img_path))},
            }
        )

    reviewer = _get_llm().with_structured_output(VisualReview)
    review = reviewer.invoke([HumanMessage(content=content_blocks)])

    return {
        "validation_passed": review.approved,
        "validation_errors": "\n".join(review.issues),
        "snapshot_paths": snapshots,
    }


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

    if state.get("music_path"):
        run_ffmpeg.invoke(
            {
                "action": "mix_ducking",
                "input_path": voiced_mp4,
                "music_path": state["music_path"],
                "output_path": final_mp4,
                "music_volume": 0.25,
                "allowed_root": state["root_dir"],
                "log_path": state["log_path"],
            }
        )
    else:
        shutil.copy2(voiced_mp4, final_mp4)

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


def route_after_transcribe(state: PipelineState) -> Literal["storyboard", "plan_scenes"]:
    return "storyboard" if state["metadata"]["has_video"] else "plan_scenes"


def route_after_validation(state: PipelineState) -> Literal["render", "retry", "fail"]:
    if state["validation_passed"]:
        return "render"
    if state["attempt"] < state["max_attempts"]:
        return "retry"
    return "fail"


def build_video_agent_graph():
    workflow = StateGraph(PipelineState)

    workflow.add_node("ingest", ingest_node)
    workflow.add_node("preprocess_audio", preprocess_audio_node)
    workflow.add_node("transcribe", transcribe_node)
    workflow.add_node("plan_scenes", plan_scenes_node)
    workflow.add_node("storyboard", storyboard_node)
    workflow.add_node("generate_code", generate_code_node)
    workflow.add_node("validate", validate_node)
    workflow.add_node("render", render_node)
    workflow.add_node("fail", fail_node)

    workflow.add_edge(START, "ingest")
    workflow.add_edge("ingest", "preprocess_audio")
    workflow.add_edge("preprocess_audio", "transcribe")
    workflow.add_conditional_edges("transcribe", route_after_transcribe)
    workflow.add_edge("plan_scenes", "render")
    workflow.add_edge("storyboard", "generate_code")
    workflow.add_edge("generate_code", "validate")
    workflow.add_conditional_edges(
        "validate",
        route_after_validation,
        {
            "render": "render",
            "retry": "generate_code",
            "fail": "fail",
        },
    )
    workflow.add_edge("render", END)
    workflow.add_edge("fail", END)

    return workflow.compile()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gera um vídeo com motion graphics a partir de uma fala.")
    parser.add_argument("input", type=Path, help="Vídeo ou áudio de entrada")
    source = parser.parse_args().input
    if not source.is_file():
        parser.error(f"arquivo não encontrado: {source}")
    if not os.getenv("OPENAI_API_KEY"):
        parser.error("defina OPENAI_API_KEY no .env")

    root = Path(__file__).resolve().parent
    job_id = uuid.uuid4().hex[:8]
    job_dir = root / "jobs" / job_id
    input_path = job_dir / "input" / f"input{source.suffix}"
    input_path.parent.mkdir(parents=True)
    shutil.copy2(source, input_path)
    music = root / "assets" / "audio" / "music.mp3"

    app = build_video_agent_graph()
    result = app.invoke(
        {
            "job_id": job_id,
            "root_dir": str(root),
            "job_dir": str(job_dir),
            "input_path": str(input_path),
            "music_path": str(music) if music.is_file() else None,
            "design_md_path": str(root / "config" / "DESIGN.md"),
            "scenes_dir": str(job_dir / "scenes"),
            "log_path": str(job_dir / "intermediate" / "pipeline.log"),
            "metadata": {},
            "audio_clean_path": "",
            "transcript_path": "",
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
    )
    print(f"Status: {result['status']} | Saída: {result.get('output_video_path')}")