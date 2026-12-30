"""Limpa a narração, iguala o volume das palavras e ajusta as pausas à pontuação."""

from __future__ import annotations

import wave
from pathlib import Path
from typing import Any

import numpy as np
from scipy.signal import istft, stft

from app.agent.tools.ffmpeg import validate_safe_path
from app.core.errors import UserError

TEMPO = 1.06
COMMA, SENTENCE, TAIL = 0.32, 0.54, 0.8  # segundos de pausa no vídeo pronto
SENTENCE_MARKS = ".!?…:;"
SILENCE_DB = -23
FRAMES = 100  # janelas de energia por segundo
KEPT_BEFORE = 5  # janelas de 10 ms preservadas antes da próxima palavra
FADE_OUT, FADE_IN = 0.06, 0.03
NOISE_FLOOR_DB = -14
MAX_LEVEL_DB = 13


def read_wav(path: str | Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path)) as wav:
        return np.frombuffer(wav.readframes(wav.getnframes()), "<i2").astype(np.float64) / 32768, wav.getframerate()


def write_wav(path: str | Path, samples: np.ndarray, rate: int) -> None:
    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, rate, 0, "NONE", ""))
        wav.writeframes((samples.clip(-1, 1) * 32767).astype("<i2").tobytes())


def _smooth(values: np.ndarray, axis: int) -> np.ndarray:
    return np.apply_along_axis(lambda line: np.convolve(line, np.ones(3) / 3, "same"), axis, values)


def _reduce_noise(samples: np.ndarray, rate: int, strength: float = 0.9) -> np.ndarray:
    """Atenua o chiado constante e a cauda da sala, sem passar de NOISE_FLOOR_DB para não criar artefatos."""
    size, hop = 768, 192
    spectrum = stft(samples, rate, nperseg=size, noverlap=size - hop)[2]
    power = np.abs(spectrum) ** 2
    noise = np.percentile(power, 8, axis=1, keepdims=True) * 1.6
    recent = np.empty_like(power)
    level = power[:, 0]
    for index in range(power.shape[1]):
        level = 0.75 * level + 0.25 * power[:, index]
        recent[:, index] = level
    delay = int(0.05 * rate / hop)
    tail = np.zeros_like(power)
    tail[:, delay:] = np.exp(-6 * np.log(10) / 0.45 * delay * hop / rate) * recent[:, :-delay]
    gain = np.sqrt(np.maximum(1 - strength * (tail + noise) / (power + 1e-12), 0))
    gain = _smooth(_smooth(np.maximum(gain, 10 ** (NOISE_FLOOR_DB / 20)), 0), 1)
    clean = istft(spectrum * gain, rate, nperseg=size, noverlap=size - hop)[1][: len(samples)]
    return clean * np.sqrt(np.mean(samples**2) / (np.mean(clean**2) + 1e-12))


def _energy_db(samples: np.ndarray, rate: int) -> np.ndarray:
    """Energia por janela de 10 ms, relativa às partes mais fortes da fala."""
    hop = rate // FRAMES
    energy = 10 * np.log10((samples[: len(samples) // hop * hop].reshape(-1, hop) ** 2).mean(1) + 1e-12)
    return energy - np.percentile(energy, 95)


def _level_words(samples: np.ndarray, rate: int, window: float = 0.11) -> np.ndarray:
    """Aproxima o volume das palavras: o fim das frases caía até 11 dB."""
    energy = _energy_db(samples, rate)
    active = energy > -32
    kernel = np.exp(-0.5 * (np.arange(-60, 61) / (window * FRAMES)) ** 2)
    power = _same(np.where(active, 10 ** (energy / 10), 0), kernel) / (_same(active * 1.0, kernel) + 1e-3)
    level = 10 * np.log10(power + 1e-6)
    gain = np.clip(np.median(level[active]) - level, -MAX_LEVEL_DB, MAX_LEVEL_DB)
    frames = np.arange(len(gain))
    gain = np.interp(frames, frames[active], gain[active])
    hop = rate // FRAMES
    return samples * 10 ** (np.interp(np.arange(len(samples)), frames * hop + hop / 2, gain) / 20)


def _same(values: np.ndarray, kernel: np.ndarray) -> np.ndarray:
    """Convolução do tamanho da entrada, mesmo em áudio mais curto que o núcleo."""
    half = len(kernel) // 2
    return np.convolve(values, kernel)[half : half + len(values)]


def _longest_silence(energy: np.ndarray, first: int, last: int) -> tuple[int, int]:
    """Início e tamanho, em janelas; sem silêncio, o ponto de menor energia com tamanho 0."""
    quiet = np.r_[0, (energy[first:last] < SILENCE_DB).astype(int), 0]
    starts, ends = np.flatnonzero(np.diff(quiet) == 1), np.flatnonzero(np.diff(quiet) == -1)
    if len(starts) and (ends - starts).max() >= 3:
        index = int((ends - starts).argmax())
        return first + int(starts[index]), int(ends[index] - starts[index])
    return first + int(np.argmin(energy[first:last])), 0


def _pause_after(word: str) -> float | None:
    if word[-1] in SENTENCE_MARKS:
        return SENTENCE
    return COMMA if word[-1] == "," else None


def pace_speech_impl(
    input_wav: str, segments: list[dict[str, Any]], output_wav: str, allowed_root: str = "."
) -> tuple[list[dict[str, Any]], float]:
    """Grava a fala com pausas em silêncio completo, ainda sem TEMPO; os tempos devolvidos já contam com ele."""
    source, target = (validate_safe_path(path, allowed_root) for path in (input_wav, output_wav))
    samples, rate = read_wav(source)
    if not len(samples) or np.abs(samples).max() < 1e-3:
        raise UserError("A narração saiu sem som. Tente de novo.")

    clean = _reduce_noise(samples, rate)
    levelled = _level_words(clean, rate)
    levelled *= 0.5 / np.abs(levelled).max()
    # O silêncio é procurado antes de igualar o volume, que também levanta o fundo.
    energy = _same(_energy_db(clean, rate), np.ones(3) / 3)

    words = [word for segment in segments for word in segment["words"]]
    pieces: list[np.ndarray] = []
    shifts: list[tuple[float, float]] = []  # fim de cada pausa original e deslocamento acumulado
    position, shift = 0, 0.0
    for index, word in enumerate(words):
        is_last = index == len(words) - 1
        pause = TAIL if is_last else _pause_after(word["word"])
        if pause is None:
            continue
        first = max(int((word["end"] - 0.1) * FRAMES), position * FRAMES // rate + 1, 0)
        last = len(energy) if is_last else min(int((words[index + 1]["start"] + 0.2) * FRAMES), len(energy))
        first = min(first, len(energy) - 1)
        start, size = _longest_silence(energy, first, max(last, first + 1))
        kept = KEPT_BEFORE if size > 15 and not is_last else 0
        cut, resume = start * rate // FRAMES, (start + size - kept) * rate // FRAMES
        fade_out = int(min(FADE_OUT, max(size / 2 / FRAMES, 0.012)) * rate)
        extra = int(min(FADE_OUT, size / 2 / FRAMES) * rate)
        piece = levelled[position : cut + extra].copy()
        ramp = np.cos(np.linspace(0, np.pi / 2, min(fade_out, len(piece)))) ** 2
        piece[len(piece) - len(ramp) :] *= ramp
        rise = np.linspace(0, 1, min(int(FADE_IN * rate), len(piece)))
        piece[: len(rise)] *= rise
        silence = max(int(pause * TEMPO * rate) - extra, 0)
        pieces += [piece, np.zeros(silence)]
        shift += (extra + silence - (resume - cut)) / rate
        shifts.append((resume / rate, shift))
        position = resume

    paced = np.concatenate(pieces)
    write_wav(target, paced, rate)

    def moved(time: float) -> float:
        return (time + next((total for end, total in reversed(shifts) if time >= end - 0.02), 0.0)) / TEMPO

    duration = round(len(paced) / rate / TEMPO, 2)
    timed = [{**word, "start": moved(word["start"]), "end": moved(word["end"])} for word in words]
    for word, following in zip(timed, [*timed[1:], {"start": duration}]):
        word["end"] = min(word["end"], following["start"])
    for word in timed:
        word["start"], word["end"] = round(word["start"], 2), round(max(word["end"], word["start"] + 0.02), 2)
    remaining = iter(timed)
    return [{**segment, "words": [next(remaining) for _ in segment["words"]]} for segment in segments], duration
