from __future__ import annotations

import json
import math
import wave
from typing import Any

import numpy as np

from app.agent.tools.ffmpeg import validate_safe_path

NOTE_NAMES = ("Dó", "Dó#", "Ré", "Ré#", "Mi", "Fá", "Fá#", "Sol", "Sol#", "Lá", "Lá#", "Si")
MIN_HZ, MAX_HZ = 65, 400
MIN_RMS = 0.01
MIN_PERIODICITY = 0.6


def _midi(hz: float) -> float:
    return 69 + 12 * math.log2(hz / 440)


def note_name(hz: float) -> str:
    octave, index = divmod(round(_midi(hz)), 12)
    return f"{NOTE_NAMES[index]}{octave - 1}"


def pitch_hz(samples: np.ndarray, sample_rate: int) -> float | None:
    """Mediana do tom, por autocorrelação em janelas de 40 ms; None sem tom definido."""
    size, step = sample_rate // 25, sample_rate // 100
    low, high = sample_rate // MAX_HZ, sample_rate // MIN_HZ
    pitches = []
    for start in range(0, len(samples) - size + 1, step):
        frame = samples[start : start + size]
        frame = frame - frame.mean()
        if np.sqrt((frame**2).mean()) < MIN_RMS:
            continue
        spectrum = np.abs(np.fft.rfft(frame, 2 * size)) ** 2
        correlation = np.fft.irfft(spectrum)[:size] / np.arange(size, 0, -1)
        window = correlation[low - 1 : high + 1]
        is_peak = (window[1:-1] >= window[:-2]) & (window[1:-1] >= window[2:])
        # O dobro do período também correlaciona; o primeiro pico forte evita errar a oitava.
        threshold = max(MIN_PERIODICITY * correlation[0], 0.9 * window[1:-1].max())
        peaks = np.flatnonzero(is_peak & (window[1:-1] > threshold))
        if len(peaks):
            pitches.append(sample_rate / (low + int(peaks[0])))
    return float(np.median(pitches)) if pitches else None


def transcribe_score_impl(
    audio_path: str,
    transcript_json: str,
    output_json: str,
    allowed_root: str = ".",
) -> dict[str, Any]:
    """Escreve a partitura da fala: nota, duração e intensidade de cada palavra."""
    src = validate_safe_path(audio_path, allowed_root)
    transcript = json.loads(validate_safe_path(transcript_json, allowed_root).read_text(encoding="utf-8"))
    dst = validate_safe_path(output_json, allowed_root)
    dst.parent.mkdir(parents=True, exist_ok=True)

    with wave.open(str(src)) as wav:
        if (wav.getnchannels(), wav.getsampwidth()) != (1, 2):
            raise ValueError("A partitura exige WAV mono de 16 bits.")
        rate = wav.getframerate()
        samples = np.frombuffer(wav.readframes(wav.getnframes()), "<i2") / 32768

    notes = []
    for word in (w for segment in transcript["segments"] for w in segment["words"]):
        part = samples[int(word["start"] * rate) : int(word["end"] * rate)]
        hz = pitch_hz(part, rate)
        rms = float(np.sqrt((part**2).mean())) if len(part) else 0.0
        notes.append(
            {
                "word": word["word"],
                "start": word["start"],
                "end": word["end"],
                "note": note_name(hz) if hz else None,
                "midi": round(_midi(hz), 1) if hz else None,
                "loudness_db": round(20 * math.log10(max(rms, 1e-5)), 1),
            }
        )

    voiced = [n["midi"] for n in notes if n["midi"] is not None]
    if not voiced:
        raise ValueError("Nenhuma nota reconhecida na fala.")
    low, median, high = (round(float(v), 1) for v in np.percentile(voiced, [10, 50, 90]))
    score = {"median_midi": median, "low_midi": low, "high_midi": high, "notes": notes}
    dst.write_text(json.dumps(score, ensure_ascii=False, indent=2), encoding="utf-8")
    return score
