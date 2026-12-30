from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Literal

from langchain_core.tools import tool
from pydantic import BaseModel, Field

ALLOWED_FFMPEG_BINARIES = {"ffmpeg", "ffprobe"}

# Tratamento escolhido pelo usuário: menos abafada, volume constante e sem eco.
# O loudnorm devolve 192 kHz; por isso o aresample no fim.
VOICE_FILTER = (
    "highpass=f=80,equalizer=f=300:t=q:w=1:g=-2,equalizer=f=4000:t=q:w=1:g=2,"
    "acompressor=threshold=-20dB:ratio=2.5:attack=10:release=120,"
    "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000"
)


def validate_safe_path(target: str | Path, allowed_root: str | Path) -> Path:
    """Garante que o caminho permaneça dentro da raiz permitida do projeto."""
    root = Path(allowed_root).resolve()
    resolved = Path(target).resolve()
    if not resolved.is_relative_to(root):
        raise ValueError(f"Caminho fora do diretório permitido: {resolved}")
    return resolved


def _run_media_cmd(
    binary: str,
    args: list[str],
    log_path: Path | None = None,
    timeout: int = 300,
) -> subprocess.CompletedProcess[str]:
    if binary not in ALLOWED_FFMPEG_BINARIES:
        raise ValueError(f"Binário não permitido: {binary}")

    result = subprocess.run(
        [binary, *args],
        check=False,
        capture_output=True,
        text=True,
        shell=False,
        timeout=timeout,
    )

    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as fp:
            fp.write(f"\n$ {binary} {' '.join(args)}\n")
            fp.write(f"EXIT={result.returncode}\n")
            if result.stderr:
                fp.write(result.stderr + "\n")

    if result.returncode != 0:
        raise RuntimeError(
            f"Falha ao executar {binary} (código {result.returncode}): "
            f"{result.stderr[-1200:]}"
        )
    return result


def inspect_media_impl(
    input_path: str,
    allowed_root: str = ".",
    log_path: str | None = None,
) -> dict[str, Any]:
    src = validate_safe_path(input_path, allowed_root)
    if not src.exists():
        raise FileNotFoundError(f"Arquivo de mídia não encontrado: {src}")

    proc = _run_media_cmd(
        "ffprobe",
        [
            "-v", "error",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            str(src),
        ],
        log_path=Path(log_path) if log_path else None,
        timeout=60,
    )
    raw = json.loads(proc.stdout)
    streams = raw.get("streams", [])
    fmt = raw.get("format", {})

    # Capa embutida em arquivo de áudio também aparece como stream de vídeo.
    video_stream = next(
        (
            s
            for s in streams
            if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")
        ),
        None,
    )
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    fps = 0.0
    if video_stream and video_stream.get("r_frame_rate"):
        rate = video_stream["r_frame_rate"]
        if "/" in rate:
            num, den = rate.split("/", 1)
            fps = round(float(num) / float(den), 3) if float(den) != 0 else 0.0
        else:
            fps = float(rate)

    # Celulares gravam deitado e marcam a rotação; o quadro exibido tem os lados trocados.
    width, height = (int(video_stream["width"]), int(video_stream["height"])) if video_stream else (None, None)
    side_data = video_stream.get("side_data_list", []) if video_stream else []
    rotation = next((int(d["rotation"]) for d in side_data if "rotation" in d), 0)
    if rotation % 180:
        width, height = height, width

    return {
        "file": str(src),
        "duration": float(fmt.get("duration", 0.0)),
        "has_video": video_stream is not None,
        "has_audio": audio_stream is not None,
        "width": width,
        "height": height,
        "fps": fps,
        "video_codec": video_stream.get("codec_name") if video_stream else None,
        "audio_codec": audio_stream.get("codec_name") if audio_stream else None,
        "audio_channels": int(audio_stream.get("channels", 0)) if audio_stream else 0,
    }


def extract_clean_audio_impl(
    input_path: str,
    output_wav: str,
    remove_silence: bool = False,
    allowed_root: str = ".",
    log_path: str | None = None,
    sample_rate: int = 16000,
) -> str:
    """Extrai WAV mono normalizado a -16 LUFS; 16 kHz é a taxa do Whisper."""
    src = validate_safe_path(input_path, allowed_root)
    dst = validate_safe_path(output_wav, allowed_root)
    dst.parent.mkdir(parents=True, exist_ok=True)

    filters: list[str] = []
    if remove_silence:
        # Atenção: se ativado apenas no áudio de um vídeo já gravado,
        # é preciso aplicar os mesmos cortes no vídeo para evitar dessincronia.
        filters.append(
            "silenceremove=stop_periods=-1:stop_duration=0.8:stop_threshold=-40dB"
        )
    filters.append("loudnorm=I=-16:TP=-1.5:LRA=11")

    _run_media_cmd(
        "ffmpeg",
        [
            "-y",
            "-i", str(src),
            "-vn",
            "-af", ",".join(filters),
            "-ar", str(sample_rate),
            "-ac", "1",
            "-c:a", "pcm_s16le",
            str(dst),
        ],
        log_path=Path(log_path) if log_path else None,
    )
    return str(dst)


def treat_voice_impl(
    input_wav: str,
    output_mp3: str,
    allowed_root: str = ".",
    log_path: str | None = None,
) -> str:
    """Grava a voz tratada em MP3 mono, a -16 LUFS."""
    src = validate_safe_path(input_wav, allowed_root)
    dst = validate_safe_path(output_mp3, allowed_root)
    dst.parent.mkdir(parents=True, exist_ok=True)

    _run_media_cmd(
        "ffmpeg",
        [
            "-y",
            "-i", str(src),
            "-vn",
            "-af", VOICE_FILTER,
            "-ar", "48000",
            "-ac", "1",
            "-c:a", "libmp3lame",
            "-b:a", "192k",
            str(dst),
        ],
        log_path=Path(log_path) if log_path else None,
    )
    return str(dst)


def mux_voice_impl(
    video_path: str,
    voice_path: str,
    output_path: str,
    allowed_root: str = ".",
    log_path: str | None = None,
) -> str:
    """Define a voz original, tratada, como única faixa de áudio do vídeo renderizado."""
    vid = validate_safe_path(video_path, allowed_root)
    voice = validate_safe_path(voice_path, allowed_root)
    out = validate_safe_path(output_path, allowed_root)
    out.parent.mkdir(parents=True, exist_ok=True)

    _run_media_cmd(
        "ffmpeg",
        [
            "-y",
            "-i", str(vid),
            "-i", str(voice),
            # Sem o aformat, o FFmpeg 5.1 não consegue definir os canais entre o aresample e o AAC.
            "-filter_complex", f"[1:a]{VOICE_FILTER},aformat=channel_layouts=mono|stereo[voice]",
            "-map", "0:v:0",
            "-map", "[voice]",
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "192k",
            "-movflags", "+faststart",
            str(out),
        ],
        log_path=Path(log_path) if log_path else None,
    )
    return str(out)


def mux_sound_impl(
    input_mp4: str,
    sound_wav: str,
    output_mp4: str,
    allowed_root: str = ".",
    log_path: str | None = None,
) -> str:
    """Junta o som já mixado ao vídeo, sem filtrar nenhum dos dois."""
    video, sound, out = (validate_safe_path(path, allowed_root) for path in (input_mp4, sound_wav, output_mp4))
    streams = ["-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k"]
    args = ["-y", "-i", str(video), "-i", str(sound), *streams, "-movflags", "+faststart", str(out)]
    _run_media_cmd("ffmpeg", args, Path(log_path) if log_path else None)
    return str(out)


def mix_audio_ducking_impl(
    video_path: str,
    music_path: str,
    output_path: str,
    music_volume: float = 0.25,
    allowed_root: str = ".",
    log_path: str | None = None,
) -> str:
    """Aplica compressão sidechain (ducking) para atenuar a trilha durante a fala."""
    vid = validate_safe_path(video_path, allowed_root)
    mus = validate_safe_path(music_path, allowed_root)
    out = validate_safe_path(output_path, allowed_root)
    out.parent.mkdir(parents=True, exist_ok=True)

    if not (0.05 <= music_volume <= 1.0):
        raise ValueError("music_volume deve estar entre 0.05 e 1.0")

    filter_complex = (
        "[0:a]asplit=2[voice_main][voice_sc];"
        f"[1:a]volume={music_volume:.2f}[music_base];"
        "[music_base][voice_sc]sidechaincompress="
        "threshold=0.03:ratio=8:attack=20:release=400[music_ducked];"
        "[voice_main][music_ducked]amix="
        "inputs=2:duration=first:dropout_transition=2:normalize=0[aout]"
    )

    _run_media_cmd(
        "ffmpeg",
        [
            "-y",
            "-i", str(vid),
            "-stream_loop", "-1",
            "-i", str(mus),
            "-filter_complex", filter_complex,
            "-map", "0:v:0",
            "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "192k",
            "-movflags", "+faststart",
            str(out),
        ],
        log_path=Path(log_path) if log_path else None,
    )
    return str(out)


class RunFFmpegInput(BaseModel):
    action: Literal["inspect", "extract_clean_audio", "mux_voice", "mix_ducking"] = Field(
        description="Operação FFmpeg/FFprobe permitida."
    )
    input_path: str = Field(description="Caminho do vídeo ou áudio de entrada.")
    output_path: str | None = Field(
        default=None, description="Caminho do arquivo de saída (obrigatório exceto inspect)."
    )
    music_path: str | None = Field(
        default=None, description="Trilha de fundo para a ação mix_ducking."
    )
    voice_path: str | None = Field(
        default=None, description="Arquivo com a voz original para a ação mux_voice."
    )
    remove_silence: bool = Field(
        default=False, description="Remove pausas > 800ms na extração de áudio."
    )
    music_volume: float = Field(
        default=0.25, ge=0.05, le=1.0, description="Volume base da música (0.05 a 1.0)."
    )
    allowed_root: str = Field(default=".", description="Diretório raiz permitido.")
    log_path: str | None = Field(default=None, description="Arquivo de log opcional.")


@tool("run_ffmpeg", args_schema=RunFFmpegInput)
def run_ffmpeg(
    action: Literal["inspect", "extract_clean_audio", "mux_voice", "mix_ducking"],
    input_path: str,
    output_path: str | None = None,
    music_path: str | None = None,
    voice_path: str | None = None,
    remove_silence: bool = False,
    music_volume: float = 0.25,
    allowed_root: str = ".",
    log_path: str | None = None,
) -> dict[str, Any]:
    """Executa operações seguras e tipadas de FFprobe/FFmpeg (inspeção, limpeza e ducking)."""
    if action == "inspect":
        return inspect_media_impl(input_path, allowed_root=allowed_root, log_path=log_path)

    if not output_path:
        raise ValueError(f"output_path é obrigatório para action='{action}'.")

    if action == "extract_clean_audio":
        wav = extract_clean_audio_impl(
            input_path,
            output_path,
            remove_silence=remove_silence,
            allowed_root=allowed_root,
            log_path=log_path,
        )
        return {"output_path": wav}

    if action == "mux_voice":
        if not voice_path:
            raise ValueError("voice_path é obrigatório para action='mux_voice'.")
        voiced = mux_voice_impl(
            input_path,
            voice_path,
            output_path,
            allowed_root=allowed_root,
            log_path=log_path,
        )
        return {"output_path": voiced}

    if not music_path:
        raise ValueError("music_path é obrigatório para action='mix_ducking'.")

    mixed = mix_audio_ducking_impl(
        input_path,
        music_path,
        output_path,
        music_volume=music_volume,
        allowed_root=allowed_root,
        log_path=log_path,
    )
    return {"output_path": mixed}