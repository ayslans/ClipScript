import re
import subprocess

import numpy as np
import pytest
from scipy.signal import butter, sosfiltfilt

from app.agent.tools import emotion
from app.agent.tools.ffmpeg import inspect_media_impl
from app.agent.tools.pacing import TEMPO, read_wav, write_wav

RATE = 24000
SECONDS = 3.0
PAD = RATE // 5


def spoken(text, seconds=SECONDS):
    words = text.split()
    step = seconds / len(words)
    times = [(PAD / RATE + i * step) / TEMPO for i in range(len(words) + 1)]
    return [{"word": word, "start": times[i], "end": times[i + 1]} for i, word in enumerate(words)]


def synthetic_voice(seconds=SECONDS):
    """130 Hz com seis harmônicos e vibrato natural de 0,3 semitom."""
    t = np.arange(int(seconds * RATE)) / RATE
    phase = 2 * np.pi * np.cumsum(130 * 2 ** (0.3 * np.sin(2 * np.pi * 5 * t) / 12)) / RATE
    voice = 0.2 * sum(np.sin(k * phase) / k for k in range(1, 7))
    # A fala real começa e termina em silêncio.
    return np.pad(voice * np.minimum(1, np.minimum(t, seconds - t) / 0.03), PAD)


def shape(emotion_name, text="Uma frase com seis palavras aqui."):
    samples = synthetic_voice()
    return samples, emotion.apply_emotions(samples, spoken(text), [emotion_name])


def pitch(samples, start, end):
    voice = samples[PAD:-PAD]
    part = voice[int(start * len(voice)) : int(end * len(voice))]
    return 12 * np.log2(np.median(emotion.track_pitch(part)[0]) / 130)


def test_units_split_long_sentences_at_a_comma():
    long = "a b c d e f g h i, j k l m n o p q. Curta, com vírgula, e fim. Uma, duas três quatro cinco seis sete oito nove dez."
    assert emotion.speech_units(spoken(long)) == [(0, 8), (9, 16), (17, 21), (22, 31)]
    assert emotion.speech_units(spoken("sem ponto final")) == [(0, 2)]


def test_question_ends_higher():
    _, shaped = shape("esperanca", "Uma pergunta com seis palavras aqui?")
    assert pitch(shaped, 0.92, 0.99) - pitch(shaped, 0.76, 0.84) > 1.5


def test_statement_ends_lower():
    _, shaped = shape("confianca")
    assert pitch(shaped, 0.92, 0.99) - pitch(shaped, 0.02, 0.12) < -1


@pytest.mark.parametrize("name", emotion.CURVES)
def test_emotion_does_not_add_tremor(name):
    samples, shaped = shape(name)
    assert len(shaped) == len(samples)
    assert emotion.tremor(shaped) <= 1.1 * emotion.tremor(samples) + 1


def test_unvoiced_parts_are_untouched():
    samples = synthetic_voice()
    noise = slice(RATE, 2 * RATE)
    # Abaixo de 8 kHz: a conversão de taxa corta o que fica perto do limite de 12 kHz.
    low_pass = butter(6, 8000, "low", fs=RATE, output="sos")
    samples[noise] = sosfiltfilt(low_pass, np.random.default_rng(0).normal(0, 0.02, RATE))
    shaped = emotion.apply_emotions(samples, spoken("Uma frase com seis palavras aqui."), ["animacao"])
    inner = slice(RATE + 1200, 2 * RATE - 1200)
    assert np.abs(shaped[inner] - samples[inner]).max() < 0.004


def finish(folder, emotions=("confianca",)):
    write_wav(folder / "in.wav", synthetic_voice(), RATE)
    words = spoken("Uma frase com seis palavras aqui.")
    out = str(folder / "out.wav")
    return emotion.finish_voice_impl(str(folder / "in.wav"), words, emotions, out, str(folder), str(folder / "log")), out


def test_output_level_and_duration(tmp_path):
    applied, out = finish(tmp_path)
    assert applied
    assert inspect_media_impl(out, str(tmp_path))["duration"] == pytest.approx((SECONDS + 0.4) / TEMPO, abs=0.05)
    assert read_wav(out)[1] == 48000
    report = subprocess.run(["ffmpeg", "-i", out, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True, check=True)
    level = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", report.stderr)[-1])
    assert level == pytest.approx(-16, abs=1)


def test_shaky_result_falls_back(monkeypatch, tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    neutral, expected = finish(tmp_path / "a", None)
    values = iter([10.0, 50.0])
    monkeypatch.setattr(emotion, "tremor", lambda samples: next(values))
    applied, out = finish(tmp_path / "b")
    assert (neutral, applied) == (False, False)
    assert np.array_equal(read_wav(out)[0], read_wav(expected)[0])
    assert "sem emoção" in (tmp_path / "b" / "log").read_text(encoding="utf-8")
