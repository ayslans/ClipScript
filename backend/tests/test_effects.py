import re

import numpy as np
import pytest

from app.agent.drawings import composition
from app.agent.drawings.layouts import Motion
from app.agent.tools import effects
from app.agent.tools.ffmpeg import inspect_media_impl
from app.agent.tools.pacing import write_wav

RATE = effects.RATE
SECONDS = 6


def motion(kind, at, duration=0.5):
    return Motion(kind, "#c0-x", at, duration, {})


def loudness(samples):
    return 20 * np.log10(np.sqrt(np.mean(samples**2)) + 1e-9)


def part(samples, start, end):
    return samples[int(start * RATE) : int(end * RATE)]


@pytest.fixture
def voice(tmp_path):
    """Seis segundos de tom com cara de fala: sílabas, e uma pausa completa de 3 a 4 s."""
    t = np.arange(SECONDS * RATE) / RATE
    tone = sum(np.sin(2 * np.pi * 140 * k * t) / k for k in range(1, 20)) * (0.55 + 0.45 * np.sin(2 * np.pi * 4 * t))
    tone[3 * RATE : 4 * RATE] = 0
    write_wav(tmp_path / "voz.wav", 0.2 * tone, RATE)
    return str(tmp_path / "voz.wav")


@pytest.fixture
def song(tmp_path):
    t = np.arange(4 * RATE) / RATE  # mais curta que o vídeo: precisa repetir
    write_wav(tmp_path / "musica.wav", 0.2 * np.sin(2 * np.pi * 220 * t) + 0.1 * np.sin(2 * np.pi * 2000 * t), RATE)
    return str(tmp_path / "musica.wav")


def mixed(tmp_path, voice, motions, music):
    effects.mix_sound_impl(voice, motions, music, SECONDS, str(tmp_path / "som.wav"), str(tmp_path))
    return effects.read_stereo(tmp_path / "som.wav")


def test_effect_follows_the_motion():
    sound = effects.render_effects([motion("jump", 2.0)], 4)
    assert sound.shape == (4 * RATE, 2)
    assert np.abs(part(sound, 0, 1.99)).max() == 0
    assert loudness(part(sound, 2, 2.1)) > -40


def test_whoosh_peaks_at_the_cut():
    sound = np.abs(effects.render_effects([motion("whip", 2.0)], 4)).max(1)
    assert abs(np.argmax(np.convolve(sound, np.ones(2400), "same")) / RATE - 2.0) < 0.12


def test_effects_near_the_edges_do_not_break():
    sound = effects.render_effects([motion("whip", 0.0), motion("spin", 3.9), motion("ring", 4.5)], 4)
    assert sound.shape == (4 * RATE, 2) and np.isfinite(sound).all()


def test_same_sound_does_not_pile_up():
    one = effects.render_effects([motion("pop", 1.0)], 2)
    two = effects.render_effects([motion("pop", 1.0), motion("pop", 1.03)], 2)
    assert np.array_equal(one, two)


def test_every_motion_kind_is_known():
    script = composition.Path(composition.__file__).with_name("motion.js").read_text(encoding="utf-8")
    kinds = set(re.findall(r"^  (\w+)\(target, at", script, re.MULTILINE))
    assert len(kinds) > 15
    assert kinds == set(effects.SOUNDS) | effects.SILENT
    assert not set(effects.SOUNDS) & effects.SILENT


def test_effects_step_back_under_speech(voice):
    samples = effects.read_stereo(voice)
    alone = effects.render_effects([motion("shake", 1.0), motion("shake", 3.3)], SECONDS)
    under = effects.duck_effects(alone, samples)
    assert loudness(part(alone, 1, 1.3)) - loudness(part(under, 1, 1.3)) >= 6
    assert abs(loudness(part(alone, 3.3, 3.6)) - loudness(part(under, 3.3, 3.6))) < 0.5


def test_mix_levels(tmp_path, voice, song):
    sound = mixed(tmp_path, voice, [motion("shake", t) for t in (0.5, 2, 5)], song)
    assert len(sound) == SECONDS * RATE
    assert effects.measure_lufs(sound) == pytest.approx(-14.5, abs=1)
    assert np.abs(sound).max() <= 0.85
    info = inspect_media_impl(str(tmp_path / "som.wav"), str(tmp_path))
    assert info["duration"] == pytest.approx(SECONDS, abs=0.01)


def test_music_volume_is_steady(tmp_path, voice, song):
    pause = part(mixed(tmp_path, voice, [], song), 3.05, 3.95)
    levels = [loudness(piece) for piece in np.array_split(pause, 6)]
    assert max(levels) - min(levels) < 1
    assert loudness(pause) > -50


def test_mix_works_without_music(tmp_path, voice):
    sound = mixed(tmp_path, voice, [], None)
    assert effects.measure_lufs(sound) == pytest.approx(-14.5, abs=1)
    assert loudness(part(sound, 3.1, 3.9)) < -80
