"""Efeitos sonoros feitos por código, no tempo dos movimentos, e a mixagem final."""

from __future__ import annotations

import re
import subprocess
from collections.abc import Callable
from pathlib import Path

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, sosfilt

from app.agent.drawings.layouts import Motion
from app.agent.tools.ffmpeg import validate_safe_path

RATE = 48000
VOICE_LUFS, MUSIC_LUFS, FINAL_LUFS = -16, -25, -14.5
LIMIT = 0.84
MUSIC_IN, MUSIC_OUT = 0.15, 1.0  # segundos
MIN_GAP = 0.06  # entre dois sons iguais
DUCKING = 0.6


def _time(seconds: float) -> np.ndarray:
    return np.arange(int(seconds * RATE)) / RATE


def _band(samples: np.ndarray, low: float, high: float) -> np.ndarray:
    return sosfilt(butter(2, [low, high], "band", fs=RATE, output="sos"), samples)


def _noise(size: int) -> np.ndarray:
    return np.random.default_rng(3).standard_normal(size)


def _wind(seconds: float, low: float, high: float) -> np.ndarray:
    noise = _noise(int(seconds * RATE))
    t = np.linspace(0, 1, len(noise))
    bands = zip(np.geomspace(low, high, 6), (0.3, 0.4, 0.5, 0.55, 0.62, 0.7), strict=True)
    wind = sum(_band(noise, f, f * 1.7) * np.exp(-(((t - peak) / 0.17) ** 2)) for f, peak in bands)
    wind *= np.sin(np.pi * t)
    return wind / np.abs(wind).max()


def _impact() -> np.ndarray:
    t = _time(0.5)
    thump = np.sin(2 * np.pi * (48 * t + (110 / 18) * (1 - np.exp(-18 * t)))) * np.exp(-8 * t)
    impact = thump + 0.35 * _band(_noise(len(t)), 200, 3000) * np.exp(-45 * t)
    return impact / np.abs(impact).max()


def _pop() -> np.ndarray:
    t = _time(0.12)
    return np.sin(2 * np.pi * (450 * t + 1350 * t**2)) * np.exp(-32 * t) * np.minimum(t / 0.002, 1)


def _bell() -> np.ndarray:
    t = _time(0.8)
    partials = ((1, 0.6, 6), (2, 0.25, 9), (3.01, 0.12, 14))
    bell = sum(level * np.sin(2 * np.pi * 1318 * k * t) * np.exp(-decay * t) for k, level, decay in partials)
    return bell * np.minimum(t / 0.002, 1)


def _clicks(seconds: float) -> np.ndarray:
    t = _time(0.03)
    click = 2 * _band(_noise(len(t)), 1800, 7000) * np.exp(-160 * t)
    count = max(int(min(seconds, 1.5) * 14), 1)
    clicks = np.zeros(int(min(seconds, 1.5) * RATE) + len(t))
    for index in range(count):
        start = int(index / count * min(seconds, 1.5) * RATE)
        clicks[start : start + len(t)] += click
    return clicks


# Tipo de movimento: nome do som, volume, atraso em relação ao movimento e como gerar.
SOUNDS: dict[str, tuple[str, float, float, Callable[[float], np.ndarray]]] = {
    "whip": ("wind", 0.4, -0.3, lambda _: _wind(0.5, 300, 5000)),
    "iris": ("wind", 0.36, -0.28, lambda _: _wind(0.45, 200, 4000)),
    "slide": ("wind", 0.14, 0, lambda _: _wind(0.35, 400, 5000)),
    "letters_slam": ("impact", 0.34, 0.25, lambda _: _impact()),
    "shake": ("impact", 0.42, 0, lambda _: _impact()),
    "dive": ("impact", 0.5, 0, lambda _: _impact()),
    "pop": ("pop", 0.14, 0, lambda _: _pop()),
    "jump": ("pop", 0.12, 0, lambda _: _pop()),
    "ring": ("bell", 0.12, 0, lambda _: _bell()),
    "spin": ("clicks", 0.1, 0, _clicks),
}
SILENT = {
    "letters_fall", "letters_drop", "bob", "blink", "wave", "draw", "fade", "grow",
    "sparks", "particles", "confetti", "camera",
}  # fmt: skip


def render_effects(motions: list[Motion], seconds: float) -> np.ndarray:
    """Trilha de efeitos em 48 kHz, estéreo."""
    size = round(seconds * RATE)
    track = np.zeros((size, 2))
    last: dict[str, float] = {}
    heard = [(motion.at + SOUNDS[motion.kind][2], motion) for motion in motions if motion.kind in SOUNDS]
    for index, (at, motion) in enumerate(sorted(heard, key=lambda item: item[0])):
        name, volume, _, make = SOUNDS[motion.kind]
        start = round(max(at, 0) * RATE)
        if start >= size or at - last.get(name, -1) < MIN_GAP:
            continue
        last[name] = at
        sound = make(motion.duration)[: size - start] * volume
        # Troca de cena e impacto no centro; os sons leves se espalham.
        angle = np.pi / 4 * (1 + (0 if volume > 0.3 else (index % 3 - 1) * 0.5))
        track[start : start + len(sound)] += 1.2 * np.stack([sound * np.cos(angle), sound * np.sin(angle)], 1)
    return np.tanh(track * 1.1) / 1.1


def duck_effects(effects: np.ndarray, voice: np.ndarray) -> np.ndarray:
    """Os efeitos recuam enquanto há fala."""
    # A média móvel acumula arredondamento e pode ficar um pouco abaixo de zero.
    level = np.sqrt(np.maximum(uniform_filter1d((voice**2).mean(1), RATE // 20), 0))
    speech = np.clip(level / (np.percentile(level, 90) * 0.35 + 1e-9), 0, 1)
    return effects * (1 - DUCKING * speech)[:, None]


def _ffmpeg(args: list[str], samples: np.ndarray | None = None) -> subprocess.CompletedProcess[bytes]:
    """Troca amostras com o FFmpeg pela entrada e pela saída, sem arquivo no meio."""
    data = None if samples is None else samples.astype("<f4").tobytes()
    result = subprocess.run(["ffmpeg", "-hide_banner", *args], check=False, input=data, capture_output=True, timeout=300)
    if result.returncode:
        raise RuntimeError(f"Falha ao tratar o som: {result.stderr.decode(errors='replace')[-1200:]}")
    return result


RAW = ["-f", "f32le", "-ar", str(RATE), "-ac", "2"]


def read_stereo(path: str | Path, seconds: float | None = None) -> np.ndarray:
    """Com `seconds`, repete o áudio até completar a duração."""
    loop, cut = (["-stream_loop", "-1"], ["-t", str(seconds)]) if seconds else ([], [])
    raw = _ffmpeg(["-v", "error", *loop, "-i", str(path), *cut, *RAW, "-"]).stdout
    return np.frombuffer(raw, "<f4").reshape(-1, 2).astype(np.float64)


def measure_lufs(samples: np.ndarray) -> float:
    report = _ffmpeg([*RAW, "-i", "-", "-af", "ebur128", "-f", "null", "-"], samples).stderr.decode(errors="replace")
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", report)[-1])


def _at_level(samples: np.ndarray, lufs: float) -> np.ndarray:
    return samples * 10 ** ((lufs - measure_lufs(samples)) / 20)


def _fit(samples: np.ndarray, size: int) -> np.ndarray:
    return np.pad(samples[:size], ((0, max(size - len(samples), 0)), (0, 0)))


def mix_sound_impl(
    voice_wav: str,
    motions: list[Motion],
    music_path: str | None,
    seconds: float,
    output_wav: str,
    allowed_root: str = ".",
) -> None:
    """Junta voz, efeitos e música; nada muda o volume da música ao longo do vídeo."""
    size = round(seconds * RATE)
    voice = _fit(read_stereo(validate_safe_path(voice_wav, allowed_root)), size)
    mix = _at_level(voice, VOICE_LUFS) + duck_effects(render_effects(motions, seconds), voice)
    if music_path:
        music = _fit(read_stereo(validate_safe_path(music_path, allowed_root), seconds), size)
        # Abre espaço para a voz na faixa em que as consoantes ficam.
        presence = sosfilt(butter(1, [1200, 4200], "band", fs=RATE, output="sos"), music, axis=0)
        music = _at_level(music - 0.45 * presence, MUSIC_LUFS)
        fade_in, fade_out = int(MUSIC_IN * RATE), int(MUSIC_OUT * RATE)
        music[:fade_in] *= np.linspace(0, 1, fade_in)[:, None]
        music[-fade_out:] *= np.cos(np.linspace(0, np.pi / 2, fade_out))[:, None]
        mix += music
    target = validate_safe_path(output_wav, allowed_root)
    limiter = f"alimiter=limit={LIMIT}:level=0:attack=2:release=80"
    _ffmpeg(
        ["-v", "error", "-y", *RAW, "-i", "-", "-af", limiter, "-c:a", "pcm_s16le", str(target)],
        _at_level(mix, FINAL_LUFS),
    )
