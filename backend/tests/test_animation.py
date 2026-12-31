import itertools
import json
import subprocess

import pytest
from helpers import fake_animation, fake_answers
from helpers import scene_choice as choice

from app.agent import schemas
from app.agent.drawings.layouts import LAYOUTS
from app.agent.nodes import animation
from app.agent.tools import hyperframes
from app.agent.tools.ffmpeg import inspect_media_impl
from app.core.errors import UserError


def spoken(duration, step=0.4, ends=()):
    """Uma palavra a cada `step` segundos; as que terminam em `ends` fecham frase."""
    starts = [round(index * step, 2) for index in range(int(duration / step))]
    return [
        {"word": "fim." if round(start + step, 2) in ends else "palavra", "start": start, "end": start + step - 0.05}
        for start in starts
    ]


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


@pytest.fixture
def ready(tmp_path):
    """Job com fala, voz pronta e cenas escolhidas; devolve o estado para `duration` segundos."""

    def build(duration):
        state = animation_state(tmp_path, duration)
        voice = tmp_path / "intermediate" / "voz.wav"
        tone = ["-f", "lavfi", "-i", f"sine=220:d={duration}"]
        subprocess.run(["ffmpeg", "-v", "error", *tone, "-ar", "48000", str(voice)], check=True)
        chunks = animation.split_scenes(spoken(duration, ends=(4.0, 8.0)), duration)
        names = [*(("passos", "tempo")[index % 2] for index in range(len(chunks) - 1)), "dm"]
        scenes = [
            {"start": start, "end": end, "choice": choice(index, name).model_dump()}
            for index, ((start, end, _), name) in enumerate(zip(chunks, names, strict=True))
        ]
        path = tmp_path / "intermediate" / "cenas.json"
        path.write_text(json.dumps(scenes), encoding="utf-8")
        return {
            **state,
            "root_dir": str(tmp_path),
            "scenes_dir": str(tmp_path / "scenes"),
            "log_path": str(tmp_path / "intermediate" / "pipeline.log"),
            "voice_path": str(voice),
            "animation_path": str(path),
            "mood": "",
        }

    return build


def test_animate_writes_the_final_video(monkeypatch, tmp_path, ready):
    fake_animation(monkeypatch, 5)
    result = animation.animate_node(ready(5))
    final = tmp_path / "output" / "output_final.mp4"
    assert result == {"output_video_path": str(final), "status": "completed"}
    info = inspect_media_impl(str(final), str(tmp_path))
    assert (info["width"], info["height"], info["has_audio"]) == (1080, 1920, True)
    assert info["duration"] == pytest.approx(5, abs=0.5)


def test_models_are_released_before_rendering(monkeypatch, ready):
    calls = fake_animation(monkeypatch, 5)
    animation.animate_node(ready(5))
    assert [name for name, _ in calls] == ["release", "validate", "render"]


@pytest.mark.parametrize("gap", [-0.8, 0.8])
def test_incomplete_video_is_refused(monkeypatch, tmp_path, ready, gap):
    fake_animation(monkeypatch, 5 + gap)
    with pytest.raises(UserError, match="O vídeo saiu incompleto. Tente de novo."):
        animation.animate_node(ready(5))
    assert not (tmp_path / "output" / "output_final.mp4").exists()


def test_rejected_drawing_fails_with_a_reason(monkeypatch, tmp_path, ready):
    calls = fake_animation(monkeypatch, 5, validation={"ok": False, "errors": "texto coberto", "snapshots": []})
    (tmp_path / "output").mkdir()
    for name in ("output_final.mp4", "creditos.txt"):
        (tmp_path / "output" / name).write_text("antigo", encoding="utf-8")
    with pytest.raises(UserError, match="O desenho das cenas não passou na verificação"):
        animation.animate_node(ready(5))
    assert not list((tmp_path / "output").iterdir())
    assert "render" not in dict(calls)


@pytest.mark.parametrize(("duration", "timeout"), [(10, 900), (120, 3000)])
def test_long_video_gets_more_time(monkeypatch, ready, duration, timeout):
    calls = fake_animation(monkeypatch, duration)
    animation.animate_node(ready(duration))
    assert dict(calls)["render"] == timeout


@pytest.mark.parametrize("has_music", [True, False])
def test_music_writes_the_credit(monkeypatch, tmp_path, ready, has_music):
    fake_animation(monkeypatch, 5)
    state = ready(5)
    music = state["voice_path"] if has_music else None
    monkeypatch.setattr(animation, "fetch_music_impl", lambda *args: music)
    animation.animate_node(state)
    credit, warning = (tmp_path / "output" / name for name in ("creditos.txt", "sem_musica.txt"))
    assert (credit.is_file(), warning.is_file()) == (has_music, not has_music)
    assert not has_music or credit.read_text(encoding="utf-8") == "Videos by Coverr (coverr.co)"


def test_validation_without_a_folder_takes_no_pictures(monkeypatch, tmp_path):
    ran = []
    done = subprocess.CompletedProcess([], 0, "", "")
    monkeypatch.setattr(hyperframes, "_run_hf", lambda sub, *args, **kw: (ran.append(sub), done)[1])
    report = hyperframes.validate_project_impl(str(tmp_path), None, [1.0], str(tmp_path), only_samples=True)
    assert report["ok"] and ran == ["lint", "check"]
