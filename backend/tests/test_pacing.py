import itertools

import numpy as np
import pytest

from app.agent.tools.pacing import TEMPO, pace_speech_impl, read_wav, write_wav
from app.core.errors import UserError

RATE = 24000
WORDS = [("Oi,", 0.0, 0.5, 0.2), ("gente.", 0.6, 1.2, 0.2), ("Vamos", 2.2, 2.7, 0.063), ("lá.", 2.7, 3.2, 0.2)]


def pace(folder):
    samples = np.random.default_rng(0).normal(0, 0.0006, int(3.3 * RATE))
    for _, start, end, gain in WORDS:
        t = np.arange(int(start * RATE), int(end * RATE)) / RATE
        samples[int(start * RATE) : int(end * RATE)] += gain * np.sin(2 * np.pi * 220 * t)
    write_wav(folder / "in.wav", samples, RATE)
    words = [{"word": word, "start": start, "end": end} for word, start, end, _ in WORDS]
    segments = [{"words": words[:2]}, {"words": words[2:]}]
    return pace_speech_impl(str(folder / "in.wav"), segments, str(folder / "out.wav"), str(folder))


def words_of(segments):
    return [word for segment in segments for word in segment["words"]]


def silence_after(folder, word):
    """Maior trecho de zeros, no WAV sem velocidade, perto do fim da palavra."""
    samples, _ = read_wav(folder / "out.wav")
    start = int((word["end"] * TEMPO - 0.15) * RATE)
    quiet = np.abs(samples[start : start + int(1.1 * RATE)]) < 1e-4
    edges = np.flatnonzero(np.diff(np.r_[0, quiet.astype(int), 0]))
    return max(edges[1::2] - edges[::2]) / RATE


def test_pauses_follow_the_punctuation(tmp_path):
    segments, duration = pace(tmp_path)
    comma, sentence, _, last = words_of(segments)
    # Os fades ficam dentro da pausa e não contam como zeros.
    assert silence_after(tmp_path, comma) / TEMPO == pytest.approx(0.32, abs=0.09)
    assert silence_after(tmp_path, sentence) / TEMPO == pytest.approx(0.54, abs=0.09)
    assert duration - last["end"] == pytest.approx(0.8, abs=0.08)
    samples, _ = read_wav(tmp_path / "out.wav")
    assert duration == pytest.approx(len(samples) / RATE / TEMPO, abs=0.02)


def test_quiet_word_is_levelled(tmp_path):
    segments, _ = pace(tmp_path)
    samples, _ = read_wav(tmp_path / "out.wav")

    def level(word):
        middle = samples[int((word["start"] * TEMPO + 0.12) * RATE) : int((word["end"] * TEMPO - 0.12) * RATE)]
        return 20 * np.log10(np.sqrt(np.mean(middle**2)))

    *_, quiet, loud = words_of(segments)
    assert abs(level(loud) - level(quiet)) < 4


def test_words_keep_shape_and_order(tmp_path):
    segments, _ = pace(tmp_path)
    words = words_of(segments)
    assert [len(segment["words"]) for segment in segments] == [2, 2]
    assert [word["word"] for word in words] == [word for word, *_ in WORDS]
    assert all(word["start"] < word["end"] for word in words)
    assert all(a["end"] <= b["start"] for a, b in itertools.pairwise(words))


def test_silent_audio_is_refused(tmp_path):
    write_wav(tmp_path / "in.wav", np.zeros(RATE), RATE)
    segments = [{"words": [{"word": "oi.", "start": 0.0, "end": 0.5}]}]
    with pytest.raises(UserError, match="sem som"):
        pace_speech_impl(str(tmp_path / "in.wav"), segments, str(tmp_path / "out.wav"), str(tmp_path))


def test_output_stays_inside_the_root(tmp_path):
    with pytest.raises(ValueError, match="fora"):
        pace_speech_impl(str(tmp_path / "in.wav"), [], str(tmp_path.parent / "out.wav"), str(tmp_path))
