import json
import shutil
import time

import pytest
from PIL import ImageChops, ImageFont

from app.agent.tools import scene_renderer
from app.agent.tools.ffmpeg import inspect_media_impl
from app.agent.tools.scene_renderer import (
    ICON_FONT,
    ICONS,
    caption_groups,
    fit_text,
    normalize_scenes,
)


def scene(start, title="A"):
    return {"start": start, "title": title, "icon": "star"}


def transcript(*words):
    return {"segments": [{"words": [{"word": w, "start": s, "end": e} for w, s, e in words]}]}


def test_scenes_cover_whole_audio():
    result = normalize_scenes([scene(6, "B"), scene(1, "A"), scene(6.5, "C"), scene(40, "D")], 10)
    assert [(s["title"], s["start"], s["end"]) for s in result] == [("A", 0.0, 6), ("B", 6, 10)]


def test_scenes_all_after_end_keep_first():
    assert [(s["start"], s["end"]) for s in normalize_scenes([scene(40), scene(50)], 10)] == [(0.0, 10)]


def test_captions_break_on_size_punctuation_and_pause():
    groups = caption_groups(
        transcript(
            ("a", 0, 0.2), ("b", 0.2, 0.4), ("c", 0.4, 0.6), ("d", 0.6, 0.8), ("e", 0.8, 1),
            ("fim.", 1, 1.2), ("g", 1.3, 1.5), ("h", 4, 4.2),
        )
    )
    assert [[w["word"] for w in g["words"]] for g in groups] == [["a", "b", "c", "d"], ["e", "fim."], ["g"], ["h"]]
    assert groups[0]["end"] == 0.8
    assert groups[2]["end"] == pytest.approx(1.8)


def test_caption_without_duration_joins_the_next_one():
    groups = caption_groups(transcript(("Sim.", 2, 2), ("Não.", 2, 2.05), ("Vamos", 2.05, 2.4), ("lá.", 2.4, 2.7)))
    assert [[w["word"] for w in g["words"]] for g in groups] == [["Sim.", "Não.", "Vamos", "lá."]]
    assert (groups[0]["start"], groups[0]["end"]) == (2, pytest.approx(3))


def test_every_caption_lasts_a_few_frames():
    words = [("Um.", 1, 1.1), ("Dois.", 1.1, 1.1), ("Três.", 1.1, 1.5), ("Fim.", 1.5, 1.5)]
    groups = caption_groups(transcript(*words))
    assert [[w["word"] for w in g["words"]] for g in groups] == [["Um."], ["Dois.", "Três."], ["Fim."]]
    assert all(g["end"] - g["start"] >= 0.1 - 1e-9 for g in groups)


@pytest.mark.parametrize(
    "text",
    [
        "Sua voz no vídeo",
        "Um título bem mais longo do que o esperado para a cena",
        "Anticonstitucionalissimamente",
    ],
)
def test_text_always_fits(text):
    font, lines = fit_text(text, 104, 908)
    assert len(lines) <= 2 and all(font.getlength(line) <= 908 for line in lines)
    assert " ".join(lines) == text


def test_every_icon_exists_in_font():
    font = ImageFont.truetype(ICON_FONT, 300)
    missing = bytes(font.getmask("\ueeee"))
    assert all(bytes(font.getmask(chr(code))) != missing for code in ICONS.values())


def luminance(rgb):
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in (v / 255 for v in rgb)]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def test_background_contrast():
    pixels = scene_renderer.make_background().resize((128, 212)).convert("RGB")
    colors = {pixels.getpixel((x, y)) for x in range(128) for y in range(212)}
    brightest = max(map(luminance, colors))
    assert (luminance((0x38, 0xBD, 0xF8)) + 0.05) / (brightest + 0.05) >= 4.5


def test_frame_moves_and_changes_scene():
    background = scene_renderer.make_background()
    scenes = normalize_scenes([scene(0, "Um"), scene(5, "Dois")], 10)
    a, b, c = (scene_renderer.render_frame(t, scenes, [], background) for t in (2, 3, 7))
    assert a.size == (1080, 1920)
    empty, title = (0, 1500, 1080, 1920), (86, 760, 994, 1100)
    assert ImageChops.difference(a.crop(empty), b.crop(empty)).getbbox()
    # Tolerância acima do movimento do fundo: só a troca do título passa.
    assert ImageChops.difference(a.crop(title), c.crop(title)).getextrema()[0][1] > 150


def test_caption_stays_in_place_and_highlights_spoken_word():
    background = scene_renderer.make_background()
    scenes = normalize_scenes([scene(0)], 10)
    groups = caption_groups(transcript(("minha", 1, 1.5), ("voz", 1.5, 2)))
    plain, first, second, after = (
        scene_renderer.render_frame(t, scenes, g, background)
        for t, g in ((1.2, []), (1.2, groups), (1.7, groups), (5, groups))
    )
    left, top, right, bottom = ImageChops.difference(plain, first).getbbox()
    assert left >= 86 and right <= 994 and top >= 1190 and 1380 <= bottom <= 1420
    highlight = (0x38, 0xBD, 0xF8)

    def highlighted_x(frame):
        return [x for x in range(86, 994) for y in range(1300, 1420, 4) if frame.getpixel((x, y)) == highlight]

    assert max(highlighted_x(first)) < min(highlighted_x(second))
    assert not highlighted_x(after)


def write_inputs(folder):
    (folder / "s.json").write_text(json.dumps({"scenes": [scene(0), scene(1.5)]}), encoding="utf-8")
    words = transcript(("a", 0, 0.5), ("minha", 0.5, 1), ("voz", 1, 1.5))
    (folder / "t.json").write_text(json.dumps(words), encoding="utf-8")
    return str(folder / "s.json"), str(folder / "t.json"), str(folder / "o.mp4"), 2.0, str(folder)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="requer ffmpeg")
def test_render_writes_vertical_video(tmp_path):
    out = scene_renderer.render_scenes_impl(*write_inputs(tmp_path))
    info = inspect_media_impl(out, str(tmp_path))
    assert (info["width"], info["height"], info["fps"]) == (1080, 1920, 30)
    assert info["duration"] == pytest.approx(2, abs=0.1)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="requer ffmpeg")
def test_ffmpeg_failure_is_reported(tmp_path):
    (tmp_path / "o.mp4").mkdir()
    with pytest.raises(RuntimeError, match="Falha ao executar ffmpeg.*directory"):
        scene_renderer.render_scenes_impl(*write_inputs(tmp_path))


def test_stalled_ffmpeg_is_killed(monkeypatch, tmp_path):
    fake = tmp_path / "ffmpeg"
    fake.write_text("#!/bin/sh\nexec sleep 20\n", encoding="utf-8")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path), prepend=":")
    monkeypatch.setattr(scene_renderer, "RENDER_TIMEOUT", 1, raising=False)
    started = time.monotonic()
    with pytest.raises(RuntimeError, match="tempo limite"):
        scene_renderer.render_scenes_impl(*write_inputs(tmp_path))
    assert time.monotonic() - started < 10
