from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from app.agent.llm import get_llm
from app.agent.schemas import HyperFramesCodeBundle, Storyboard, VisualReview
from app.agent.state import PipelineState
from app.agent.tools.hyperframes import hyperframes_validate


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


def storyboard_node(state: PipelineState) -> dict[str, Any]:
    transcript = json.loads(Path(state["transcript_path"]).read_text(encoding="utf-8"))
    design_md = Path(state["design_md_path"]).read_text(encoding="utf-8")

    llm = get_llm().with_structured_output(Storyboard)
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

    llm = get_llm().with_structured_output(HyperFramesCodeBundle)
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

    reviewer = get_llm().with_structured_output(VisualReview)
    review = reviewer.invoke([HumanMessage(content=content_blocks)])

    return {
        "validation_passed": review.approved,
        "validation_errors": "\n".join(review.issues),
        "snapshot_paths": snapshots,
    }
