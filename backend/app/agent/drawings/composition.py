"""Junta cenas, transições e legenda em um projeto do HyperFrames."""

from __future__ import annotations

import json
from dataclasses import asdict, replace
from html import escape
from pathlib import Path
from typing import Any

from app.agent.drawings.layouts import COLORS, LAYOUTS, Motion, SceneChoice
from app.agent.drawings.pieces import INK, NAVY, ORANGE, YELLOW, brand

LEAD, TAIL = 0.24, 0.36  # as cenas vizinhas se sobrepõem durante a transição
TRANSITIONS = (("whip", 0.42), ("iris", 0.4), ("dive", 0.6))
CAPTION_WORDS = 4

STYLES = f"""*{{margin:0;box-sizing:border-box}}
body{{width:1080px;height:1920px;overflow:hidden;background:{NAVY};font-family:"Inter",sans-serif;font-weight:900}}
#root{{position:relative;width:1080px;height:1920px;overflow:hidden}}
.clip,.stage,.layer,#brand,#shade,#flash{{position:absolute;inset:0;width:1080px;height:1920px}}
.clip{{overflow:hidden}} .stage,.layer{{transform-origin:540px 900px}}
svg{{display:block;overflow:visible}} text{{font-family:"Inter",sans-serif;font-weight:900}}
.title-outline{{filter:drop-shadow(0 16px 0 rgba(20,18,58,.55))}}
#overlay,#captions{{z-index:1000}} #flash{{background:#fff;opacity:0}}
#shade{{background:radial-gradient(ellipse at 50% 45%,transparent 55%,rgba(8,6,40,.5) 100%)}}
.iris{{position:absolute;left:540px;top:930px;width:200px;height:200px;margin:-100px;border-radius:50%;opacity:0}}
#iris-outer{{background:{YELLOW}}} #iris-inner{{background:{INK}}}
.caption{{position:absolute;left:50px;top:1440px;width:980px;height:260px;opacity:0;display:flex}}
.caption p{{margin:auto;text-align:center;font-size:86px;line-height:1.24}}
.word{{position:relative;display:inline-block;margin:0 9px}}
.word b{{position:relative;font-weight:900;color:#fff;-webkit-text-stroke:20px {INK};paint-order:stroke fill;stroke-linejoin:round}}
.word i{{position:absolute;inset:4px -14px;background:{ORANGE};border-radius:22px;transform:scaleX(0)}}
"""


def caption_groups(words: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Até CAPTION_WORDS palavras por vez, com quebra em qualquer pontuação."""
    groups: list[list[dict[str, Any]]] = []
    for word in words:
        if not groups or len(groups[-1]) == CAPTION_WORDS or groups[-1][-1]["word"][-1] in ",.?!…:;":
            groups.append([])
        groups[-1].append(word)
    return groups


def _svg(body: str) -> str:
    return f'<svg viewBox="0 0 1080 1920" width="1080" height="1920" xmlns="http://www.w3.org/2000/svg">{body}</svg>'


def _captions(words: list[dict[str, Any]], duration: float) -> tuple[str, list[dict[str, Any]]]:
    groups = caption_groups(words)
    page, times = "", []
    for index, group in enumerate(groups):
        following = groups[index + 1][0]["start"] - 0.04 if index + 1 < len(groups) else duration
        start, end = max(group[0]["start"] - 0.04, 0), min(following, group[-1]["end"] + 0.35, duration)
        spans = " ".join(
            f'<span class="word" id="caption-{index}-{position}"><i></i><b>{escape(word["word"])}</b></span>'
            for position, word in enumerate(group)
        )
        page += f'<div class="caption" id="caption-{index}"><p>{spans}</p></div>'
        times.append({"start": round(start, 3), "end": round(end, 3), "words": [word["start"] for word in group]})
    return page, times


def write_composition(
    scenes: list[tuple[float, float, SceneChoice]], words: list[dict[str, Any]], duration: float, project_dir: Path
) -> list[Motion]:
    """Grava index.html, styles.css e main.js; devolve os movimentos com o tempo contado do início do vídeo."""
    clips, motions = "", []
    for index, (start, end, choice) in enumerate(scenes):
        prefix = f"c{index}"
        drawing = LAYOUTS[choice.layout].draw(choice, prefix, end - start)
        if index:
            kind, size = TRANSITIONS[(index - 1) % len(TRANSITIONS)]
            motions.append(Motion(kind, f"#{prefix}", start, size, {"previous": f"#c{index - 1}"}))
        motions += [replace(motion, at=round(start + motion.at, 3)) for motion in drawing.motions]
        first = max(start - LEAD, 0)
        last = min(end + TAIL, duration)
        layers = "".join(
            f'<div class="layer" id="{prefix}-{name}">{_svg(getattr(drawing, name))}</div>'
            for name in ("background", "middle", "front", "title")
        )
        dark = COLORS[choice.color].dark
        clips += (
            f'<div id="{prefix}" class="clip" data-start="{round(first, 3)}" data-duration="{round(last - first, 3)}" '
            f'data-track-index="{1 + index % 2}" style="z-index:{index + 1}"><div class="stage" id="{prefix}-stage" '
            f'style="background:{dark};box-shadow:0 0 0 400px {dark}">{layers}</div></div>\n'
        )
    captions, times = _captions(words, duration)
    whole = f'data-start="0" data-duration="{duration}"'
    page = f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>Vórtex AI</title><link rel="stylesheet" href="styles.css">
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script></head>
<body><div id="root" data-composition-id="main" {whole} data-width="1080" data-height="1920">
<svg width="0" height="0" style="position:absolute"><filter id="whip-blur" x="-20%" y="0" width="140%" height="100%">
<feGaussianBlur id="whip-amount" stdDeviation="0 0"/></filter></svg>
{clips}<div id="overlay" class="clip" {whole} data-track-index="5"><div id="iris-outer" class="iris"></div>
<div id="iris-inner" class="iris"></div><div id="flash"></div><div id="shade"></div>
<div id="brand">{_svg(brand())}</div></div>
<div id="captions" class="clip" data-track-kind="captions" {whole} data-track-index="6">{captions}</div>
</div><script src="main.js"></script></body></html>
"""
    data = {"duration": duration, "motions": [asdict(motion) for motion in motions], "captions": times}
    # "<" no JSON poderia fechar o script se um dia ele for embutido na página.
    line = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    engine = Path(__file__).with_name("motion.js").read_text(encoding="utf-8")
    project_dir.mkdir(parents=True, exist_ok=True)
    files = {"index.html": page, "styles.css": STYLES, "main.js": f"const MOTIONS = {line};\n{engine}"}
    for name, content in files.items():
        (project_dir / name).write_text(content, encoding="utf-8", newline="\n")
    return motions
