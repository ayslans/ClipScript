import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import agent_graph
from scripts import ffmpeg_tools, hyperframes_tools, whisper_tools


def test_transcribe_tool_accepts_call(monkeypatch, tmp_path):
    monkeypatch.setattr(whisper_tools, "transcribe_audio_impl", lambda **kw: kw)
    result = whisper_tools.transcribe_audio.invoke({"audio_path": "a.wav", "output_json": "t.json"})
    assert result["model_size"] is None


def test_snapshot_uses_seconds_and_directory(monkeypatch, tmp_path):
    calls = []

    def fake_run(sub, args, **kw):
        calls.append((sub, args))
        if sub == "snapshot":
            (tmp_path / "snaps" / "frame-00-at-0s.png").touch()
        return subprocess.CompletedProcess([], 0, "", "")

    monkeypatch.setattr(hyperframes_tools, "_run_hf", fake_run)
    report = hyperframes_tools.hyperframes_validate.invoke(
        {
            "project_dir": str(tmp_path),
            "snapshots_dir": str(tmp_path / "snaps"),
            "sample_times": [0, 1.5],
            "allowed_root": str(tmp_path),
        }
    )
    assert report["ok"] and len(report["snapshots"]) == 1
    assert calls[-1] == (
        "snapshot",
        ["--at", "0.000,1.500", "--no-end", "--output", str(tmp_path / "snaps")],
    )


def test_check_errors_come_from_stdout(monkeypatch, tmp_path):
    monkeypatch.setattr(
        hyperframes_tools,
        "_run_hf",
        lambda *a, **kw: subprocess.CompletedProcess([], 1, "text_box_overflow", "samples 1/10"),
    )
    report = hyperframes_tools.validate_project_impl(str(tmp_path), str(tmp_path / "s"), [0], str(tmp_path))
    assert "text_box_overflow" in report["errors"] and "samples" not in report["errors"]


def test_retry_sends_previous_code_and_errors(monkeypatch, tmp_path):
    for name in ("DESIGN.md", "t.json", "s.json", "styles.css", "main.js"):
        (tmp_path / name).write_text("x", encoding="utf-8")
    (tmp_path / "index.html").write_text("<p>anterior</p>", encoding="utf-8")
    prompts = []

    class FakeLLM:
        def with_structured_output(self, schema):
            return self

        def invoke(self, messages):
            prompts.append(messages[1].content)
            return agent_graph.HyperFramesCodeBundle(index_html="novo", styles_css="", main_js="")

    monkeypatch.setattr(agent_graph, "_get_llm", FakeLLM)
    agent_graph.generate_code_node(
        {
            "attempt": 1,
            "max_attempts": 3,
            "design_md_path": str(tmp_path / "DESIGN.md"),
            "transcript_path": str(tmp_path / "t.json"),
            "storyboard_path": str(tmp_path / "s.json"),
            "scenes_dir": str(tmp_path),
            "validation_errors": "texto cortado",
            "metadata": {"file": "a.mp4", "has_video": True, "duration": 2, "width": 320, "height": 240},
        }
    )
    assert "<p>anterior</p>" in prompts[0] and "texto cortado" in prompts[0]
    assert (tmp_path / "index.html").read_text(encoding="utf-8") == "novo"


@pytest.mark.parametrize(
    ("passed", "attempt", "expected"),
    [(True, 3, "render"), (False, 1, "retry"), (False, 3, "fail")],
)
def test_route_after_validation(passed, attempt, expected):
    state = {"validation_passed": passed, "attempt": attempt, "max_attempts": 3}
    assert agent_graph.route_after_validation(state) == expected


@pytest.mark.parametrize("has_video", [True, False])
def test_duration_follows_trimmed_audio(monkeypatch, tmp_path, has_video):
    monkeypatch.setattr(
        whisper_tools,
        "transcribe_audio_impl",
        lambda **kw: {"transcript_path": "t.json", "transcript": {"duration": 7.0}},
    )
    state = {
        "job_dir": str(tmp_path),
        "root_dir": str(tmp_path),
        "audio_clean_path": "a.wav",
        "voice_dir": None,
        "metadata": {"duration": 10.0, "has_video": has_video},
    }
    result = agent_graph.transcribe_node(state)
    assert result["metadata"]["duration"] == (10.0 if has_video else 7.0)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="requer ffmpeg")
@pytest.mark.parametrize("with_music", [True, False])
def test_render_keeps_original_voice(monkeypatch, tmp_path, with_music):
    def lavfi(*args):
        subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)

    color = ("-f", "lavfi", "-i", "color=s=320x240:d=2")
    source, music = tmp_path / "input.mp4", tmp_path / "music.mp3"
    lavfi(*color, "-f", "lavfi", "-i", "sine=440:d=2", "-shortest", str(source))
    lavfi("-f", "lavfi", "-i", "sine=880:d=1", str(music))

    # O render do HyperFrames sai sem áudio.
    def silent_render(project_dir, output_mp4, **kw):
        lavfi(*color, output_mp4)
        return output_mp4

    monkeypatch.setattr(hyperframes_tools, "render_project_impl", silent_render)
    (tmp_path / "output").mkdir()
    result = agent_graph.render_node(
        {
            "job_dir": str(tmp_path),
            "root_dir": str(tmp_path),
            "scenes_dir": str(tmp_path),
            "log_path": str(tmp_path / "p.log"),
            "input_path": str(source),
            "audio_clean_path": "",
            "metadata": {"has_video": True},
            "music_path": str(music) if with_music else None,
        }
    )
    info = ffmpeg_tools.inspect_media_impl(result["output_video_path"], str(tmp_path))
    assert info["has_video"] and info["has_audio"]
    assert info["duration"] == pytest.approx(2, abs=0.2)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="requer ffmpeg")
def test_voice_has_reverb_tail(tmp_path):
    video, voice, out = (str(tmp_path / name) for name in ("v.mp4", "voz.wav", "o.mp4"))
    # Meio segundo de tom e 1,5 s de silêncio: o que soar no silêncio é reverb.
    tone = "aevalsrc='0.5*sin(2*PI*440*t)*lt(t,0.5)':d=2:s=16000"
    for args in (["color=s=320x240:d=2", video], [tone, voice]):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", *args], check=True)
    ffmpeg_tools.mux_voice_impl(video, voice, out, str(tmp_path))

    def mean_volume(start, end):
        audio_filter = f"atrim={start}:{end},volumedetect"
        cmd = ["ffmpeg", "-i", out, "-af", audio_filter, "-vn", "-f", "null", "-"]
        log = subprocess.run(cmd, capture_output=True, text=True, check=True).stderr
        return float(log.split("mean_volume: ")[1].split(" dB")[0])

    speech, tail, end = mean_volume(0.1, 0.4), mean_volume(0.6, 0.8), mean_volume(1.8, 2)
    assert speech - 35 < tail < speech - 10
    assert end < tail - 10
    assert ffmpeg_tools.inspect_media_impl(out, str(tmp_path))["duration"] == pytest.approx(2, abs=0.1)


@pytest.mark.parametrize(
    ("streams", "expected"),
    [
        ([{"codec_type": "video", "width": 1920, "height": 1080}], (True, 1920, 1080)),
        (
            [{"codec_type": "video", "width": 1920, "height": 1080, "side_data_list": [{"rotation": -90}]}],
            (True, 1080, 1920),
        ),
        (
            [{"codec_type": "video", "width": 500, "height": 500, "disposition": {"attached_pic": 1}}],
            (False, None, None),
        ),
    ],
)
def test_inspect_displayed_size(monkeypatch, tmp_path, streams, expected):
    probe = json.dumps({"streams": streams, "format": {"duration": "2"}})
    monkeypatch.setattr(
        ffmpeg_tools, "_run_media_cmd", lambda *a, **kw: subprocess.CompletedProcess([], 0, probe, "")
    )
    (tmp_path / "in").touch()
    info = ffmpeg_tools.inspect_media_impl(str(tmp_path / "in"), str(tmp_path))
    assert (info["has_video"], info["width"], info["height"]) == expected


def test_missing_source_video_is_rejected(tmp_path):
    (tmp_path / "index.html").write_text("<div></div>", encoding="utf-8")
    metadata = {"file": "input.mp4", "has_video": True, "duration": 2.0, "width": 320, "height": 240}
    result = agent_graph.validate_node({"scenes_dir": str(tmp_path), "metadata": metadata})
    assert not result["validation_passed"]
    assert result["validation_errors"].split(": ", 1)[1] in agent_graph._composition_template(metadata)


@pytest.mark.parametrize(("has_video", "expected"), [(True, "storyboard"), (False, "plan_scenes")])
def test_route_after_transcribe(has_video, expected):
    assert agent_graph.route_after_transcribe({"voice_dir": None, "metadata": {"has_video": has_video}}) == expected


def plan_state(tmp_path, monkeypatch, words):
    (tmp_path / "intermediate").mkdir()
    transcript = tmp_path / "t.json"
    transcript.write_text(json.dumps({"segments": [{"words": words}]}), encoding="utf-8")
    calls = []

    class FakeLLM:
        def with_structured_output(self, schema):
            return self

        def invoke(self, messages):
            calls.append(messages)
            return agent_graph.ScenePlan(scenes=[{"start": 0, "title": "Sua voz", "icon": "microphone"}])

    monkeypatch.setattr(agent_graph, "_get_llm", FakeLLM)
    state = {"job_dir": str(tmp_path), "transcript_path": str(transcript), "metadata": {"duration": 2.0}}
    return state, calls


def test_plan_scenes_writes_storyboard(monkeypatch, tmp_path):
    state, calls = plan_state(tmp_path, monkeypatch, [{"word": "voz", "start": 0, "end": 1}])
    result = agent_graph.plan_scenes_node(state)
    storyboard = json.loads(Path(result["storyboard_path"]).read_text(encoding="utf-8"))
    assert storyboard == {"scenes": [{"start": 0.0, "title": "Sua voz", "icon": "microphone"}]}
    assert len(calls) == 1


def test_plan_scenes_rejects_silence(monkeypatch, tmp_path):
    state, calls = plan_state(tmp_path, monkeypatch, [])
    with pytest.raises(ValueError, match="Nenhuma fala reconhecida"):
        agent_graph.plan_scenes_node(state)
    assert not calls


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="requer ffmpeg")
def test_render_audio_only(monkeypatch, tmp_path):
    state, _ = plan_state(tmp_path, monkeypatch, [{"word": "voz", "start": 0, "end": 1}])
    voice = tmp_path / "voice.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=440:d=2", str(voice)], check=True)
    result = agent_graph.render_node(
        {
            **state,
            **agent_graph.plan_scenes_node(state),
            "root_dir": str(tmp_path),
            "log_path": str(tmp_path / "p.log"),
            "audio_clean_path": str(voice),
            "metadata": {"has_video": False, "duration": 2.0},
            "music_path": None,
        }
    )
    info = ffmpeg_tools.inspect_media_impl(result["output_video_path"], str(tmp_path))
    assert info["has_audio"] and (info["width"], info["height"]) == (1080, 1920)
