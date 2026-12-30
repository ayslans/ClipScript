"""Dá emoção à narração com uma curva contínua de tom por frase e faz o acabamento da voz."""

from __future__ import annotations

import itertools
import json
import re
from pathlib import Path
from typing import Any, Literal

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.signal import butter, resample_poly, sosfiltfilt

from app.agent.tools.ffmpeg import _run_media_cmd, validate_safe_path
from app.agent.tools.pacing import TEMPO, read_wav, write_wav

RATE = 24000
FINE = 4  # emendar ciclos em 24 kHz desafinaria até 0,5% por ciclo
HOP = 120  # 5 ms entre as medidas de tom
MAX_TREMOR_GROWTH = 1.1

Emotion = Literal["curiosidade", "esperanca", "animacao", "confianca"]
# (posição na frase, semitons), medidas na amostra aprovada pelo usuário.
CURVES: dict[str, list[tuple[float, float]]] = {
    "curiosidade": [(0, 0), (0.4, 1), (0.8, 3.5), (0.88, 1), (1, -2.5)],
    "esperanca": [(0, 0.5), (0.45, 1.5), (0.6, 3.5), (0.8, 0.6), (1, -2)],
    "animacao": [(0, 1.5), (0.35, 2.5), (0.6, 3), (0.8, 2.8), (1, -1.5)],
    "confianca": [(0, 0.3), (0.3, 1.5), (0.5, 0.8), (0.7, 2.6), (1, -3)],
}
QUESTION_END = 4.5
# O começo sai fraco na narração, e a música entra junto: (segundos, dB).
OPENING_GAIN = [(0, 4), (0.95, 2.5), (1.9, 0)]
BRIGHTNESS = 0.2  # com 0,32 a abertura ficou menos compreensível

FINISH_FILTER = (
    f"atempo={TEMPO},highpass=f=85,lowshelf=g=-4:f=200,equalizer=f=350:t=q:w=1:g=-3,"
    "equalizer=f=3000:t=q:w=1:g=4,treble=g=5:f=6500,deesser=i=0.3,"
    "acompressor=threshold=-20dB:ratio=2:attack=6:release=90,"
    "equalizer=f=250:t=q:w=1.2:g=-1.5,equalizer=f=4200:t=q:w=1.4:g=0.8,deesser=i=0.35"
)
VOICE_LUFS = -16


def speech_units(words: list[dict[str, Any]]) -> list[tuple[int, int]]:
    """Primeira e última palavra de cada frase; a longa é dividida em uma vírgula do meio."""
    units, first = [], 0
    for index, word in enumerate(words):
        if word["word"][-1] not in ".!?…" and index < len(words) - 1:
            continue
        commas = [i for i in range(first + 4, index - 4) if words[i]["word"][-1] == ","]
        if index - first + 1 > 9 and commas:
            units += [(first, commas[0]), (commas[0] + 1, index)]
        else:
            units.append((first, index))
        first = index + 1
    return units


def track_pitch(samples: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Frequência a cada HOP amostras e se há voz, por autocorrelação com ajuste fino do pico."""
    size, low, high = 960, RATE // 320, RATE // 70
    padded = np.pad(_band(samples, 900, "low"), (size // 2, size))
    window = np.hanning(size)
    reference = np.fft.irfft(np.abs(np.fft.rfft(window, 4 * size)) ** 2)[: high + 2]
    reference /= reference[0]
    pitch, strength = [], []
    for start in range(0, len(samples), HOP):
        spectrum = np.fft.rfft(padded[start : start + size] * window, 4 * size)
        correlation = np.fft.irfft(np.abs(spectrum) ** 2)[: high + 2] / reference
        lag = low + int(np.argmax(correlation[low : high + 1]))
        before, peak, after = correlation[lag - 1 : lag + 2]
        curve = before - 2 * peak + after
        exact = lag + 0.5 * (before - after) / curve if curve else lag
        pitch.append(RATE / exact if exact > 1 else 0.0)
        strength.append(peak / correlation[0] if correlation[0] > 1e-4 else 0.0)
    values, strong = np.array(pitch), np.array(strength) > 0.6
    if not strong.any():
        return values, strong
    median = np.median(values[strong])
    return values, strong & (values > median / 2) & (values < median * 2)


def tremor(samples: np.ndarray) -> float:
    """Oscilação rápida do tom, em centésimos de semitom: o que o ouvido percebe como voz trêmula."""
    pitch, voiced = track_pitch(samples / (np.abs(samples).max() + 1e-9))
    if not voiced.any():
        return 0.0
    semitones = 12 * np.log2(np.where(voiced, pitch, 1.0))
    breaks = np.flatnonzero(np.r_[True, ~voiced[1:] | ~voiced[:-1] | (np.abs(np.diff(semitones)) >= 2), True])
    kernel = np.hanning(25) / np.hanning(25).sum()
    residue = []
    for start, end in itertools.pairwise(breaks):
        part = semitones[start:end]
        if voiced[start] and len(part) >= 24:
            trend = np.convolve(np.pad(part, 12, "reflect", reflect_type="odd"), kernel, "valid")
            residue.append((part - trend)[2:-2] * 100)
    return float(np.sqrt(np.mean(np.concatenate(residue) ** 2))) if residue else 0.0


def _band(samples: np.ndarray, frequency: float | list[float], kind: str, rate: int = RATE, order: int = 2) -> np.ndarray:
    return sosfiltfilt(butter(order, frequency, kind, fs=rate, output="sos"), samples)


def _semitone_curve(words: list[dict[str, Any]], emotions: list[Emotion], count: int) -> np.ndarray:
    times, values = [], []
    for (first, last), emotion in zip(speech_units(words), emotions, strict=True):
        start, end = (time * TEMPO * RATE for time in (words[first]["start"], words[last]["end"]))
        points = [*CURVES[emotion]]
        if words[last]["word"][-1] == "?":
            points[-1] = (1, QUESTION_END)
        for position, value in points:
            time = start + (end - start) * position
            times.append(max(time, times[-1] + 1) if times else time)  # o PCHIP exige tempos crescentes
            values.append(value)
    grid = np.arange(0, count, RATE // 1000)
    curve = PchipInterpolator(times, values)(np.clip(grid, times[0], times[-1]))
    kernel = np.hanning(181) / np.hanning(181).sum()
    return np.interp(np.arange(count), grid, np.convolve(np.pad(curve, 90, "edge"), kernel, "valid"))


def _cycle_marks(guide: np.ndarray, pitch: np.ndarray, start: int, end: int, median: float) -> np.ndarray:
    """Um ponto por ciclo da voz: o seguinte é onde a onda mais se parece com o ciclo anterior."""

    def period(time: int) -> int:
        frame = min(time // (FINE * HOP), len(pitch) - 1)
        return int(RATE * FINE / np.clip(pitch[frame], median * 0.72, median * 1.4))

    middle = (start + end) // 2
    middle += int(np.argmax(guide[middle : middle + period(middle)]))
    marks = {middle}
    for direction in (1, -1):
        time = middle
        while True:
            size = period(time)
            half, slack, target = int(size * 0.6), int(size * 0.14), time + direction * size
            if not (start <= target <= end and target - slack - half >= 0 and target + slack + half < len(guide)):
                break
            area = guide[target - slack - half : target + slack + half]
            likeness = np.correlate(area, guide[time - half : time + half], "valid")
            energy = np.sqrt(np.convolve(area**2, np.ones(2 * half), "valid")) + 1e-9
            preference = 1 - 0.05 * np.abs(np.linspace(-1, 1, len(likeness)))
            time = target - slack + int(np.argmax(likeness / energy * preference))
            marks.add(time)
    return np.array(sorted(marks))


def _shift_pitch(samples: np.ndarray, semitones: np.ndarray) -> np.ndarray:
    """Muda só a distância entre os ciclos da voz; as variações naturais e os trechos sem voz não mudam."""
    pitch, voiced = track_pitch(samples)
    voiced = np.convolve(voiced * 1.0, np.ones(5), "same") >= 3
    fine = resample_poly(samples, FINE, 1)
    guide = _band(fine, 1000, "low", RATE * FINE, 3)
    output = fine.copy()
    fade = np.hanning(int(0.006 * RATE * FINE))
    fade /= fade.sum()
    edges = np.flatnonzero(np.diff(np.r_[0, voiced.astype(int), 0]))
    for first, last in zip(edges[::2], edges[1::2], strict=True):
        start, end = max(first * HOP, 240), min(last * HOP, len(samples) - 600)
        known = pitch[first:last][pitch[first:last] > 0]
        if end - start < 600 or not len(known):
            continue
        marks = _cycle_marks(guide, pitch, start * FINE, end * FINE, float(np.median(known)))
        if len(marks) < 5:
            continue
        periods = np.diff(marks).astype(float)
        # Suaviza só o erro de marcação, de um ciclo para o outro.
        periods = np.convolve(np.pad(periods, 1, "edge"), [0.25, 0.5, 0.25], "valid")
        periods = np.append(periods, periods[-1])
        margin = int(periods.max()) + len(fade) + 1
        base, stop = max(marks[0] - margin, 0), min(marks[-1] + margin, len(fine))
        mixed, weight = np.zeros(stop - base), np.zeros(stop - base)
        position = float(marks[0])
        while position <= marks[-1]:
            index = int(np.argmin(np.abs(marks - position)))
            left, right, center = int(periods[max(index - 1, 0)]), int(periods[index]), marks[index]
            place = round(position) - base
            position += periods[index] * 2 ** (-semitones[min(int(position / FINE), len(semitones) - 1)] / 12)
            if min(center - left, place - left) < 0 or center + right >= len(fine) or place + right >= len(mixed):
                continue
            window = np.r_[np.hanning(2 * left + 1)[:left], np.hanning(2 * right + 1)[right:]]
            mixed[place - left : place + right + 1] += fine[center - left : center + right + 1] * window
            weight[place - left : place + right + 1] += window
        mask = np.zeros(stop - base)
        mask[marks[0] - base : marks[-1] - base] = 1
        mask = np.convolve(mask, fade, "same") * (weight > 0.05)
        output[base:stop] = output[base:stop] * (1 - mask) + mixed / np.maximum(weight, 0.5) * mask
    return resample_poly(output, 1, FINE)[: len(samples)]


def apply_emotions(samples: np.ndarray, words: list[dict[str, Any]], emotions: list[Emotion]) -> np.ndarray:
    return _shift_pitch(samples, _semitone_curve(words, emotions, len(samples)))


def _brighten(samples: np.ndarray) -> np.ndarray:
    """Acrescenta harmônicos da própria voz acima de 4,5 kHz; devolve em 48 kHz."""
    wide = resample_poly(samples, 2, 1)
    presence = _band(wide, [2000, 5000], "band", 48000)
    envelope = np.sqrt(np.convolve(presence**2, np.ones(960) / 960, "same")) + 1e-4
    drive = presence / envelope / 2
    harmonics = _band((np.tanh(1.5 * drive) + 0.35 * drive**2) * envelope, [4500, 14000], "band", 48000, 3)
    level = np.sqrt(np.mean(presence**2) / (np.mean(harmonics**2) + 1e-12))
    return wide + harmonics * level * BRIGHTNESS


def _measured_gain(path: Path, log_path: Path | None) -> float:
    # Ganho fixo: o loudnorm dinâmico faria o volume oscilar.
    report = _run_media_cmd(
        "ffmpeg",
        ["-hide_banner", "-i", str(path), "-af", f"{FINISH_FILTER},loudnorm=print_format=json", "-f", "null", "-"],
        log_path,
    )
    measured = json.loads(re.findall(r"\{[^{}]*\}", report.stderr)[-1])
    return VOICE_LUFS - float(measured["input_i"])


def finish_voice_impl(
    input_wav: str,
    words: list[dict[str, Any]],
    emotions: list[Emotion] | None,
    output_wav: str,
    allowed_root: str = ".",
    log_path: str | None = None,
) -> bool:
    """Grava a voz pronta em 48 kHz, já com TEMPO; devolve False quando ficou sem emoção."""
    source, target = (validate_safe_path(path, allowed_root) for path in (input_wav, output_wav))
    log_file = validate_safe_path(log_path, allowed_root) if log_path else None
    samples, rate = read_wav(source)
    if rate != RATE:
        samples = resample_poly(samples, RATE, rate)

    voice = samples
    if emotions:
        shaped = apply_emotions(samples, words, emotions)
        before, after = tremor(samples), tremor(shaped)
        if after <= before * MAX_TREMOR_GROWTH + 1:  # 1 centésimo de semitom não se ouve
            voice = shaped
        elif log_file:
            with log_file.open("a", encoding="utf-8") as log:
                log.write(f"\ndirect_sound: voz sem emoção, o tremor iria de {before:.1f} para {after:.1f}\n")
    is_shaped = voice is not samples

    times, gains = zip(*OPENING_GAIN, strict=True)
    bright = _brighten(voice * 10 ** (np.interp(np.arange(len(voice)) / RATE, times, gains) / 20))
    raw = target.with_name(f"{target.stem}_bruta.wav")
    write_wav(raw, bright * 0.6 / np.abs(bright).max(), 48000)
    gain = _measured_gain(raw, log_file)
    finish = f"{FINISH_FILTER},volume={gain:.2f}dB,alimiter=limit=0.84:level=0:attack=3:release=60"
    _run_media_cmd("ffmpeg", ["-y", "-i", str(raw), "-af", finish, "-ar", "48000", "-ac", "1", str(target)], log_file)
    raw.unlink()
    return is_shaped

