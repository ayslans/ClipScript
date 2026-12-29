from __future__ import annotations

import json
import math
import subprocess
import tempfile
import threading
from collections.abc import Iterable, Iterator
from functools import lru_cache
from pathlib import Path
from typing import Any

from langchain_core.tools import tool
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from pydantic import BaseModel, Field

from app.agent.tools.ffmpeg import validate_safe_path

WIDTH, HEIGHT, FPS = 1080, 1920, 30
TEXT_FONT = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
ICON_FONT = "/usr/share/fonts/opentype/font-awesome/FontAwesome.otf"
TEXT_MAX_WIDTH = 908
CAPTION_BOTTOM = 1420
# Faixa que contém a legenda inteira, com o contorno.
CAPTION_STRIP = (0, 1160, WIDTH, 1440)
CAPTION_STROKE = 8
MIN_CAPTION_FRAMES = 3
RENDER_TIMEOUT = 1800
BACKGROUND, TEXT, HIGHLIGHT = "#0F172A", "#F8FAFC", "#38BDF8"

# Códigos do Font Awesome 4.7. Os nomes são o vocabulário de ícones do LLM.
ICONS = {
    "microphone": 0xF130, "lightbulb": 0xF0EB, "check": 0xF00C, "star": 0xF005, "heart": 0xF004,
    "clock": 0xF017, "chart": 0xF080, "money": 0xF0D6, "rocket": 0xF135, "users": 0xF0C0,
    "phone": 0xF10B, "warning": 0xF071, "question": 0xF128, "target": 0xF140, "book": 0xF02D,
    "globe": 0xF0AC, "gear": 0xF013, "chat": 0xF075, "play": 0xF04B, "home": 0xF015,
}


def normalize_scenes(scenes: list[dict[str, Any]], duration: float) -> list[dict[str, Any]]:
    """Ordena as cenas do LLM e cobre o áudio inteiro, sem trechos vazios ou curtos demais."""
    first, *rest = sorted(scenes, key=lambda s: s["start"])
    kept = [{**first, "start": 0.0}]
    for scene in rest:
        if scene["start"] < duration and scene["start"] - kept[-1]["start"] >= 1.5:
            kept.append(scene)
    ends = [s["start"] for s in kept[1:]] + [duration]
    return [{**s, "end": end} for s, end in zip(kept, ends)]


def caption_groups(transcript: dict[str, Any]) -> list[dict[str, Any]]:
    """Agrupa as palavras em legendas de até 4, respeitando pontuação e pausas."""
    groups: list[list[dict[str, Any]]] = []
    for word in (w for segment in transcript["segments"] for w in segment["words"]):
        last = groups[-1] if groups else None
        starts_new = (
            last is None
            or len(last) == 4
            or last[-1]["word"].endswith((".", "!", "?", "…"))
            or word["start"] - last[-1]["end"] > 0.6
        )
        groups.append([word]) if starts_new else last.append(word)

    # O Whisper pode dar duração zero a uma palavra: sozinha, a legenda dela nunca apareceria.
    for index in range(len(groups) - 1):
        group, following = groups[index], groups[index + 1]
        if round((following[0]["start"] - group[0]["start"]) * FPS) < MIN_CAPTION_FRAMES:
            groups[index], groups[index + 1] = [], group + following
    groups = [group for group in groups if group]

    next_starts = [g[0]["start"] for g in groups[1:]] + [float("inf")]
    return [
        {"start": g[0]["start"], "end": min(g[-1]["end"] + 0.3, next_start), "words": g}
        for g, next_start in zip(groups, next_starts)
    ]


@lru_cache(maxsize=64)
def fit_text(
    text: str, size: int, max_width: int, max_lines: int = 2
) -> tuple[ImageFont.FreeTypeFont, list[str]]:
    """Quebra o texto em linhas e reduz a fonte até caber."""
    while True:
        font = ImageFont.truetype(TEXT_FONT, size)
        lines: list[str] = []
        for word in text.split():
            candidate = f"{lines[-1]} {word}" if lines else word
            if lines and font.getlength(candidate) <= max_width:
                lines[-1] = candidate
            else:
                lines.append(word)
        fits = len(lines) <= max_lines and all(font.getlength(line) <= max_width for line in lines)
        if fits or size <= 8:
            return font, lines
        size -= 4


def make_background() -> Image.Image:
    """Fundo com folga de 200 px em cada eixo, para o recorte se mover a cada quadro."""
    small = Image.new("RGB", (320, 530), BACKGROUND)
    draw = ImageDraw.Draw(small)
    draw.ellipse((-60, 20, 160, 240), fill="#0C3F5C")
    draw.ellipse((160, 280, 380, 510), fill="#1E3A8A")
    return small.filter(ImageFilter.GaussianBlur(50)).resize((WIDTH + 200, HEIGHT + 200), Image.Resampling.BICUBIC)


@lru_cache(maxsize=32)
def _text_mask(text: str, font_path: str, size: int) -> Image.Image:
    mask = Image.new("L", (WIDTH, 400))
    font = ImageFont.truetype(font_path, size)
    ImageDraw.Draw(mask).text((WIDTH / 2, 200), text, font=font, fill=255, anchor="mm", align="center", spacing=20)
    return mask


def _draw_scene(frame: Image.Image, t: float, scene: dict[str, Any], is_last: bool) -> None:
    enter = 1 - (1 - min((t - scene["start"]) / 0.4, 1)) ** 3
    leave = 1.0 if is_last else min((scene["end"] - t) / 0.3, 1)
    opacity, offset = min(enter, leave), round(60 * (1 - enter))
    font, lines = fit_text(scene["title"], 104, TEXT_MAX_WIDTH)
    icon = _text_mask(chr(ICONS[scene["icon"]]), ICON_FONT, 300)
    title = _text_mask("\n".join(lines), TEXT_FONT, int(font.size))
    bob = round(12 * math.sin(2 * t))
    for mask, center, color in ((icon, 560 + bob, HIGHLIGHT), (title, 900, TEXT)):
        faded = mask if opacity >= 1 else mask.point(lambda v: round(v * opacity))
        frame.paste(color, (0, center - 200 + offset, WIDTH, center + 200 + offset), faded)


def _caption_at(groups: list[dict[str, Any]], t: float) -> dict[str, Any] | None:
    return next((g for g in groups if g["start"] <= t < g["end"]), None)


def _draw_caption(frame: Image.Image, t: float, words: list[dict[str, Any]], stroke: int = 0) -> None:
    # O Whisper pode devolver mais de um termo no mesmo item.
    tokens = [(token, word["start"]) for word in words for token in word["word"].split()]
    font, lines = fit_text(" ".join(token for token, _ in tokens), 92, TEXT_MAX_WIDTH)
    spoken = max((start for _, start in tokens if start <= t), default=None)
    draw = ImageDraw.Draw(frame)
    y = CAPTION_BOTTOM - font.getmetrics()[1] - round(font.size * 1.2) * (len(lines) - 1)
    remaining = iter(tokens)
    for line in lines:
        x = (WIDTH - font.getlength(line)) / 2
        for token, start in (next(remaining) for _ in line.split()):
            fill = HIGHLIGHT if start == spoken else TEXT
            draw.text((x, y), token, font=font, fill=fill, anchor="ls", stroke_width=stroke, stroke_fill=BACKGROUND)
            x += font.getlength(f"{token} ")
        y += round(font.size * 1.2)


def render_frame(
    t: float, scenes: list[dict[str, Any]], groups: list[dict[str, Any]], background: Image.Image
) -> Image.Image:
    x, y = round(100 + 100 * math.sin(t / 3)), round(100 + 100 * math.cos(t / 4))
    frame = background.crop((x, y, x + WIDTH, y + HEIGHT))
    scene = next((s for s in scenes if t < s["end"]), scenes[-1])
    _draw_scene(frame, t, scene, is_last=scene is scenes[-1])
    if group := _caption_at(groups, t):
        _draw_caption(frame, t, group["words"])
    return frame


def _pipe_frames(cmd: list[str], frames: Iterable[bytes], log: Path | None) -> None:
    """Executa o FFmpeg e entrega os quadros crus pela entrada padrão."""
    # stderr em arquivo: um pipe cheio travaria o envio dos quadros.
    with tempfile.TemporaryFile() as stderr:
        process = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=stderr, shell=False)
        timed_out = threading.Event()
        # Encerrar o processo também libera um write bloqueado, o que wait(timeout) não faz.
        timer = threading.Timer(RENDER_TIMEOUT, lambda: (timed_out.set(), process.kill()))
        timer.start()
        try:
            for frame in frames:
                process.stdin.write(frame)
            process.stdin.close()
        except BrokenPipeError:
            pass  # o FFmpeg encerrou antes; o código de saída e o stderr explicam o motivo
        except BaseException:
            process.kill()
            raise
        finally:
            code = process.wait()
            timer.cancel()
        stderr.seek(0)
        errors = stderr.read().decode("utf-8", "replace")

    if log:
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8") as fp:
            fp.write(f"\n$ {' '.join(cmd)}\nEXIT={code}\n{errors}")
    if timed_out.is_set():
        raise RuntimeError(f"Falha ao executar ffmpeg: tempo limite de {RENDER_TIMEOUT} s atingido.")
    if code != 0:
        raise RuntimeError(f"Falha ao executar ffmpeg (código {code}): {errors[-1200:]}")


def render_scenes_impl(
    storyboard_json: str,
    transcript_json: str,
    output_mp4: str,
    duration: float,
    allowed_root: str = ".",
    log_path: str | None = None,
) -> str:
    """Desenha cada quadro em Python e envia ao FFmpeg, sem áudio."""
    storyboard, transcript = (
        json.loads(validate_safe_path(path, allowed_root).read_text(encoding="utf-8"))
        for path in (storyboard_json, transcript_json)
    )
    out = validate_safe_path(output_mp4, allowed_root)
    log = validate_safe_path(log_path, allowed_root) if log_path else None
    out.parent.mkdir(parents=True, exist_ok=True)
    scenes = normalize_scenes(storyboard["scenes"], duration)
    groups, background = caption_groups(transcript), make_background()

    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(out),
    ]  # fmt: skip
    frames = (
        render_frame(index / FPS, scenes, groups, background).tobytes() for index in range(round(duration * FPS))
    )
    _pipe_frames(cmd, frames, log)
    return str(out)


def _caption_frames(groups: list[dict[str, Any]], duration: float) -> Iterator[bytes]:
    """Faixa transparente da legenda em cada quadro; só redesenha quando o grupo ou a palavra falada muda."""
    shown, strip = None, b""
    for index in range(round(duration * FPS)):
        t = index / FPS
        group = _caption_at(groups, t)
        caption = (group["start"], sum(word["start"] <= t for word in group["words"])) if group else None
        if not strip or caption != shown:
            frame = Image.new("RGBA", (WIDTH, HEIGHT), f"{BACKGROUND}00")
            if group:
                _draw_caption(frame, t, group["words"], stroke=CAPTION_STROKE)
            shown, strip = caption, frame.crop(CAPTION_STRIP).tobytes()
        yield strip


def burn_captions_impl(
    video_mp4: str,
    transcript_json: str,
    output_mp4: str,
    duration: float,
    allowed_root: str = ".",
    log_path: str | None = None,
) -> str:
    """Põe a legenda com a palavra falada em destaque sobre o vídeo e copia o áudio sem recodificar."""
    video, transcript_path, out = (
        validate_safe_path(path, allowed_root) for path in (video_mp4, transcript_json, output_mp4)
    )
    log = validate_safe_path(log_path, allowed_root) if log_path else None
    out.parent.mkdir(parents=True, exist_ok=True)
    groups = caption_groups(json.loads(transcript_path.read_text(encoding="utf-8")))

    _, top, _, bottom = CAPTION_STRIP
    # O overlay repete o último quadro do vídeo se a legenda durar mais, e o -t corta a sobra.
    overlay = f"[0:v]scale={WIDTH}:{HEIGHT},setsar=1[scenes];[scenes][1:v]overlay=0:{top}[video]"
    cmd = [
        "ffmpeg", "-v", "error", "-y", "-i", str(video),
        "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{WIDTH}x{bottom - top}", "-r", str(FPS), "-i", "-",
        "-filter_complex", overlay, "-map", "[video]", "-map", "0:a:0",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "copy", "-t", str(duration), "-movflags", "+faststart", str(out),
    ]  # fmt: skip
    _pipe_frames(cmd, _caption_frames(groups, duration), log)
    return str(out)


class RenderScenesInput(BaseModel):
    storyboard_json: str = Field(description="JSON com as cenas: start, title e icon.")
    transcript_json: str = Field(description="transcript.json com tempos por palavra.")
    output_mp4: str = Field(description="Caminho do MP4 de saída, sem áudio.")
    duration: float = Field(gt=0, description="Duração em segundos.")
    allowed_root: str = Field(default=".", description="Diretório raiz permitido.")
    log_path: str | None = Field(default=None, description="Arquivo de log opcional.")


@tool("render_scenes", args_schema=RenderScenesInput)
def render_scenes(
    storyboard_json: str,
    transcript_json: str,
    output_mp4: str,
    duration: float,
    allowed_root: str = ".",
    log_path: str | None = None,
) -> str:
    """Renderiza em Python o vídeo vertical de uma entrada só de áudio."""
    return render_scenes_impl(
        storyboard_json, transcript_json, output_mp4, duration, allowed_root=allowed_root, log_path=log_path
    )
