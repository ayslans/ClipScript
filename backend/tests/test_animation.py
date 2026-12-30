import itertools
import json

import pytest
from helpers import fake_answers

from app.agent import schemas
from app.agent.drawings.layouts import LAYOUTS
from app.agent.nodes import animation
from app.core.errors import UserError


def spoken(duration, step=0.4, ends=()):
    """Uma palavra a cada `step` segundos; as que terminam em `ends` fecham frase."""
    starts = [round(index * step, 2) for index in range(int(duration / step))]
    return [
        {"word": "fim." if round(start + step, 2) in ends else "palavra", "start": start, "end": start + step - 0.05}
        for start in starts
    ]


def choice(index, layout, **changes):
    drawing = LAYOUTS[layout]
    values = {
        "index": index,
        "layout": layout,
        "title_top": "MENOS",
        "title_bottom": "TAREFAS",
        "labels": ["Texto curto"] * drawing.labels,
        "color": "roxo",
        "cast": ["curto"] * drawing.people,
    }
    return schemas.PlannedScene(**{**values, **changes})


CHUNKS = [(0.0, 4.0, "Um."), (4.0, 8.0, "Dois."), (8.0, 12.0, "Três.")]


def good_plan(**changes):
    return [choice(0, "passos", **changes), choice(1, "tempo"), choice(2, "dm")]


@pytest.mark.parametrize("duration", [2.6, 6.5, 12, 40, 118])
def test_scenes_cover_the_speech(duration):
    scenes = animation.split_scenes(spoken(duration), duration)
    assert scenes[0][0] == 0 and scenes[-1][1] == duration
    assert all(before[1] == after[0] for before, after in itertools.pairwise(scenes))
    assert all(2.5 <= end - start <= 6 for start, end, _ in scenes)
    assert " ".join(text for _, _, text in scenes).split() == [word["word"] for word in spoken(duration)]


def test_scenes_prefer_the_end_of_a_sentence():
    words = spoken(12.4, step=0.1, ends=(4.1, 8.3))
    assert [start for start, _, _ in animation.split_scenes(words, 12.4)] == [0, 4.1, 8.3]


def test_short_speech_is_one_scene():
    assert animation.split_scenes(spoken(1.8), 1.8) == [(0, 1.8, "palavra palavra palavra palavra")]


def test_a_very_long_pause_is_explained():
    words = [{"word": "Oi.", "start": 0.0, "end": 0.4}, {"word": "Tchau.", "start": 9.0, "end": 9.4}]
    with pytest.raises(UserError, match="pausa longa demais"):
        animation.split_scenes(words, 12)


def test_good_plan_has_no_problems():
    assert animation.plan_problems(good_plan(), CHUNKS) == []


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda plan: plan[:2], "índices"),
        (lambda plan: [plan[1], plan[0], plan[2]], "índices"),
        (lambda plan: [plan[0], choice(1, "passos"), plan[2]], "repete"),
        (lambda plan: [plan[0], plan[1], choice(2, "acumulo")], "dm"),
        (lambda plan: [plan[0], choice(1, "dm"), plan[2]], "dm"),
        (lambda plan: good_plan(labels=["Um só"]), "textos"),
        (lambda plan: [plan[0], choice(1, "tempo", cast=["curto"]), plan[2]], "pessoas"),
        (lambda plan: good_plan(title_top="A" * 19), "18"),
        (lambda plan: good_plan(title_bottom="A" * 15), "14"),
        (lambda plan: good_plan(labels=["Certo", "Certo", "a" * 25]), "24"),
        (lambda plan: good_plan(title_top="  "), "vazio"),
        (lambda plan: good_plan(title_bottom="EM 3 DIAS"), "algarismo"),
        (lambda plan: good_plan(labels=["Certo", "Certo", "antes — depois"]), "travessão"),
    ],
)
def test_plan_problems(change, message):
    assert message in " ".join(animation.plan_problems(change(good_plan()), CHUNKS))


def animation_state(tmp_path, duration=12):
    transcript = tmp_path / "narracao.json"
    segments = [{"words": spoken(duration, ends=(4.0, 8.0))}]
    transcript.write_text(json.dumps({"segments": segments, "duration": duration}), encoding="utf-8")
    (tmp_path / "intermediate").mkdir()
    return {"job_dir": str(tmp_path), "transcript_path": str(transcript), "metadata": {"duration": duration}}


def test_plan_is_saved_with_the_times(monkeypatch, tmp_path):
    asked = fake_answers(monkeypatch, animation, schemas.AnimationPlan(scenes=good_plan()))
    result = animation.plan_animation_node(animation_state(tmp_path))
    saved = animation.read_scenes(result["animation_path"])
    assert [(start, end, scene.layout) for start, end, scene in saved] == [
        (0, 4, "passos"),
        (4, 8, "tempo"),
        (8, 12, "dm"),
    ]
    assert all(name in asked[0] for name in LAYOUTS)


def test_bad_plan_is_asked_again_with_the_problems(monkeypatch, tmp_path):
    bad = schemas.AnimationPlan(scenes=good_plan(title_top="A" * 19))
    state = animation_state(tmp_path)
    asked = fake_answers(monkeypatch, animation, bad, schemas.AnimationPlan(scenes=good_plan()))
    assert animation.plan_animation_node(state)["animation_path"]
    assert len(asked) == 2 and "mais de 18" in asked[1]

    fake_answers(monkeypatch, animation, bad, bad)
    with pytest.raises(UserError, match="não montou cenas válidas"):
        animation.plan_animation_node(state)
