import json
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np
import pytest
from helpers import fake_animation, fake_answers

from app import cli
from app.agent import graph, llm, runner, schemas
from app.agent.nodes import audio, narration, sound
from app.agent.tools import voice as voice_tool
from app.agent.tools import whisper
from app.agent.tools.ffmpeg import inspect_media_impl
from app.agent.tools.music import Track
from app.agent.tools.pacing import TEMPO
from app.agent.tools.score import note_name, pitch_hz, transcribe_score_impl
from app.core.errors import UserError

RATE = 16000


def voice(hz, seconds=0.5):
    t = np.arange(int(RATE * seconds)) / RATE
    return sum(np.sin(2 * np.pi * hz * k * t) / k for k in range(1, 6)) * 0.2


def write_wav(path, samples, rate=RATE):
    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, rate, 0, "NONE", ""))
        wav.writeframes((samples * 32767).astype("<i2").tobytes())


def write_transcript(path, *words):
    items = [{"word": w, "start": s, "end": e} for w, s, e in words]
    path.write_text(json.dumps({"segments": [{"words": items}]}), encoding="utf-8")


@pytest.mark.parametrize(("hz", "expected"), [(440, "Lá4"), (261.63, "Dó4"), (138.59, "Dó#3")])
def test_note_name(hz, expected):
    assert note_name(hz) == expected


def test_pitch_ignores_noise_and_silence():
    assert pitch_hz(voice(130.81), RATE) == pytest.approx(130.81, rel=0.02)
    assert pitch_hz(np.random.default_rng(0).normal(0, 0.2, 8000), RATE) is None
    assert pitch_hz(np.zeros(8000), RATE) is None


@pytest.mark.parametrize("rate", [16000, 24000])
@pytest.mark.parametrize("hz", [98, 130.81, 196, 330])
def test_pitch_keeps_the_octave(hz, rate):
    t = np.arange(rate // 10) / rate
    tone = sum(np.sin(2 * np.pi * hz * k * t) / k for k in range(1, 6)) * 0.2
    assert pitch_hz(tone, rate) == pytest.approx(hz, rel=0.02)


def test_score_follows_each_word(tmp_path):
    audio, transcript, output = tmp_path / "a.wav", tmp_path / "t.json", tmp_path / "s.json"
    write_wav(audio, np.concatenate([voice(130.81), voice(164.81), np.zeros(RATE // 2)]))
    write_transcript(transcript, ("um", 0, 0.5), ("dois", 0.5, 1), ("três", 1, 1.5))

    score = transcribe_score_impl(str(audio), str(transcript), str(output), str(tmp_path))

    assert [n["note"] for n in score["notes"]] == ["Dó3", "Mi3", None]
    assert score["median_midi"] == pytest.approx(50, abs=0.3)
    assert json.loads(output.read_text(encoding="utf-8")) == score


def test_score_rejects_audio_without_pitch(tmp_path):
    audio, transcript = tmp_path / "a.wav", tmp_path / "t.json"
    write_wav(audio, np.zeros(RATE))
    write_transcript(transcript, ("oi", 0, 1))
    with pytest.raises(ValueError, match="Nenhuma nota"):
        transcribe_score_impl(str(audio), str(transcript), str(tmp_path / "s.json"), str(tmp_path))


class FakeTTS:
    sample_rate = 24000
    has_voice_cloning = True

    def __init__(self):
        self.prompts = []

    def get_state_for_audio_prompt(self, prompt, truncate=False):
        import torch

        self.prompts.append(Path(prompt).name)
        return {"flow": {"cache": torch.zeros(1)}}

    def generate_audio(self, state, text):
        import torch

        return torch.full((24000,), 2.0)


@pytest.fixture
def tts(monkeypatch):
    model = FakeTTS()
    monkeypatch.setattr(voice_tool, "_load_model", lambda: model)
    return model


def fake_transcriber(monkeypatch, *texts):
    """Cada chamada ao Whisper devolve o próximo texto, com uma palavra a cada 0,1 s."""
    queue, languages = list(texts), []

    def transcribe(audio_path, output_json, language="pt", **kwargs):
        languages.append(language)
        words = [
            {"word": w, "start": round(i * 0.1, 2), "end": round(i * 0.1 + 0.1, 2)}
            for i, w in enumerate(queue.pop(0).split())
        ]
        payload = {"text": "", "duration": 2.0, "segments": [{"words": words}] if words else []}
        Path(output_json).write_text(json.dumps(payload), encoding="utf-8")
        return {"transcript_path": output_json, "transcript": payload}

    monkeypatch.setattr(whisper, "transcribe_audio_impl", transcribe)
    monkeypatch.setattr(voice_tool, "transcribe_audio_impl", transcribe)
    return languages


needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="requer ffmpeg")


@needs_ffmpeg
def test_create_voice_writes_profile(monkeypatch, tmp_path, tts):
    fake_transcriber(monkeypatch, "esta é a voz")
    write_wav(tmp_path / "gravacao.wav", voice(130.81, 12))
    voice_tool.create_voice_impl(str(tmp_path / "gravacao.wav"), str(tmp_path / "v"), str(tmp_path))
    assert (tmp_path / "v" / "timbre.safetensors").is_file()
    score = json.loads((tmp_path / "v" / "partitura.json").read_text(encoding="utf-8"))
    assert score["median_midi"] == pytest.approx(48, abs=0.3)
    assert tts.prompts == ["amostra.wav"]


@needs_ffmpeg
@pytest.mark.parametrize("seconds", [5, 20])
def test_create_voice_rejects_bad_duration(tmp_path, tts, seconds):
    write_wav(tmp_path / "g.wav", voice(130.81, seconds))
    with pytest.raises(ValueError, match="de 10 a 15 segundos"):
        voice_tool.create_voice_impl(str(tmp_path / "g.wav"), str(tmp_path / "v"), str(tmp_path))
    assert not tts.prompts


@needs_ffmpeg
def test_create_voice_requires_cloning_weights(tmp_path, tts):
    tts.has_voice_cloning = False
    write_wav(tmp_path / "g.wav", voice(130.81, 12))
    with pytest.raises(UserError, match="HF_TOKEN"):
        voice_tool.create_voice_impl(str(tmp_path / "g.wav"), str(tmp_path / "v"), str(tmp_path))


def test_narrate_writes_wav(tmp_path, tts):
    out = voice_tool.narrate_impl("Olá.", str(tmp_path), str(tmp_path / "n.wav"), str(tmp_path))
    with wave.open(out) as wav:
        assert (wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.getnframes()) == (1, 2, 24000, 24000)
        assert np.frombuffer(wav.readframes(10), "<i2").tolist() == [32767] * 10
    with pytest.raises(ValueError, match="vazio"):
        voice_tool.narrate_impl("  ", str(tmp_path), str(tmp_path / "n.wav"), str(tmp_path))


def test_route_with_voice():
    route = graph.route_after_transcribe
    assert route({"voice_dir": "v", "metadata": {"has_video": True}}) == "write_script"
    assert route({"voice_dir": None, "metadata": {"has_video": True}}) == "storyboard"
    assert route({"voice_dir": None, "metadata": {"has_video": False}}) == "plan_scenes"


SCRIPT = "Grave a sua voz, conte o que pensou e deixe o aplicativo montar o vídeo. Depois, publique a mensagem."


@pytest.mark.parametrize(
    ("heard", "expected"),
    [
        (SCRIPT.lower().replace(",", "").replace(".", ""), True),
        (SCRIPT.replace("Grave", "Grava"), True),
        (SCRIPT.replace("conte o que pensou e", ""), False),
        (SCRIPT.replace("conte o que pensou", "conte o que pensou, conte o que pensou"), False),
        (SCRIPT.replace("aplicativo", "gato").replace("vídeo", "muro").replace("voz", "luz").replace("mensagem", "x"), False),
        ("", False),
    ],
)
def test_text_matches(heard, expected):
    similarity = narration.text_similarity(SCRIPT.split(), heard.split())
    assert (similarity >= 0.9) is expected


@pytest.mark.parametrize(
    ("heard", "accepted"),
    [
        ("deu a gente o contexto certo.", True),  # mesmo som de "Dê ao agente"
        ("ver o agente com o texto certo.", False),
        ("e é o agente com o texto certo.", False),
    ],
)
def test_short_sentence_accepts_the_same_sound(heard, accepted):
    similarity = narration.text_similarity(["Dê", "ao", "agente", "o", "contexto", "certo."], heard.split())
    assert (similarity >= narration.ACCEPTABLE_TAKE) is accepted


@pytest.mark.parametrize(
    ("script", "heard"),
    [
        ("Não é obrigatório comparecer.", "Obrigatório comparecer."),
        ("Não é obrigatório comparecer.", "É obrigatório comparecê."),
        ("Você não precisa pagar nada para começar a usar hoje mesmo.", "Você precisa pagar nada para começar a usar hoje mesmo."),
        ("Primeira conversa sem compromisso com a nossa equipe.", "Primeira conversa com compromisso com a nossa equipe."),
    ],
)
def test_take_without_the_negation_is_refused(script, heard):
    assert narration.text_similarity(script.split(), heard.split()) < narration.ACCEPTABLE_TAKE


def test_negation_heard_without_the_accent_counts():
    script, heard = "Você não precisa pagar agora mesmo.", "Você nao precisa pagar agora mesmo."
    assert narration.text_similarity(script.split(), heard.split()) == 1


def test_only_equal_words_make_a_perfect_take():
    similarity = narration.text_similarity(["Busque", "vovó", "para", "jantar."], ["Busque", "vovô", "para", "jantar."])
    assert narration.ACCEPTABLE_TAKE <= similarity < 1


def test_long_sentence_is_compared_by_words():
    script = ["Você", "pode", "começar", "pequeno", "com", "uma", "prévia", "real", "antes", "de", "ativar."]
    heard = ["Você", "pode", "começar", "pequeno", "com", "uma", "pele", "a", "real", "antes", "de", "ativar."]
    assert narration.text_similarity(script, heard) < 0.9


def narrate_state(tmp_path):
    (tmp_path / "intermediate").mkdir()
    (tmp_path / "v").mkdir()
    (tmp_path / "v" / "partitura.json").write_text('{"median_midi": 48.0}', encoding="utf-8")
    (tmp_path / "roteiro.txt").write_text(SCRIPT, encoding="utf-8")
    return {
        "job_dir": str(tmp_path),
        "root_dir": str(tmp_path),
        "voice_dir": str(tmp_path / "v"),
        "script_path": str(tmp_path / "roteiro.txt"),
        "metadata": {"has_video": True, "duration": 9.0},
    }


def fake_narrator(monkeypatch, hz=130.81):
    spoken = []

    def narrate(text, voice_dir, output_wav, allowed_root="."):
        spoken.append(text)
        write_wav(output_wav, voice(hz, 2))
        return output_wav

    monkeypatch.setattr(narration, "narrate_impl", narrate)
    return spoken


FIRST, SECOND = SCRIPT.split(" Depois")[0], "Depois, publique a mensagem."


def test_split_sentences_joins_short_ones():
    text = "Pare e pense um pouco. E agora? Conte a sua ideia para alguém!\nVai dar certo."
    assert narration.split_sentences(text) == [
        "Pare e pense um pouco. E agora?",
        "Conte a sua ideia para alguém! Vai dar certo.",
    ]


def test_split_sentences_joins_short_opening():
    assert narration.split_sentences("Você sabia? O sono muda tudo.") == ["Você sabia? O sono muda tudo."]


def test_narration_check_spells_numbers(monkeypatch, tmp_path):
    fake_narrator(monkeypatch)
    calls = []

    def transcribe(audio_path, output_json, spell_numbers=False, **kwargs):
        calls.append(spell_numbers)
        words = [{"word": w, "start": 0.1 * i, "end": 0.1 * i + 0.1} for i, w in enumerate(FIRST.split())]
        return {"transcript_path": output_json, "transcript": {"segments": [{"words": words}]}}

    monkeypatch.setattr(whisper, "transcribe_audio_impl", transcribe)
    state = narrate_state(tmp_path)
    Path(state["script_path"]).write_text(FIRST, encoding="utf-8")
    narration.narrate_node(state)
    assert calls == [True]


def test_numeral_tokens():
    vocab = {"35": 1, "Ġ2024": 2, "%": 3, "Ġtrinta": 4, "<|0.02|>": 5, "<|pt|>": 6}
    assert whisper.numeral_tokens(vocab) == [1, 2, 3]


def test_example_duration_is_measured(monkeypatch, tmp_path):
    info = {"has_audio": True, "has_video": False, "duration": 601.0}
    monkeypatch.setattr(audio.run_ffmpeg, "func", lambda **kwargs: info)
    state = {"job_dir": str(tmp_path), "root_dir": str(tmp_path), "input_path": "a", "log_path": "l"}
    with pytest.raises(UserError, match="10 minutos"):
        audio.ingest_node({**state, "voice_dir": "v"})
    assert audio.ingest_node({**state, "voice_dir": None})["metadata"] == info


def test_narrate_repeats_only_the_bad_sentence(monkeypatch, tmp_path):
    spoken = fake_narrator(monkeypatch)
    fake_transcriber(monkeypatch, FIRST.lower(), "um um um", SECOND.lower())
    result = narration.narrate_node(narrate_state(tmp_path))
    assert spoken == [FIRST, SECOND, SECOND]
    assert result["metadata"]["has_video"] is False
    transcript = json.loads(Path(result["transcript_path"]).read_text(encoding="utf-8"))
    words = [word for segment in transcript["segments"] for word in segment["words"]]
    assert [word["word"] for word in words] == SCRIPT.split()
    assert transcript["duration"] == result["metadata"]["duration"]
    # O WAV ainda não tem a velocidade; os tempos já têm.
    with wave.open(result["audio_clean_path"]) as wav:
        assert wav.getnframes() / wav.getframerate() == pytest.approx(transcript["duration"] * TEMPO, abs=0.02)


def test_memory_is_returned_after_each_sentence(monkeypatch, tmp_path):
    spoken, returned = fake_narrator(monkeypatch), []
    fake_transcriber(monkeypatch, FIRST, SECOND)
    monkeypatch.setattr(narration, "return_free_memory", lambda: returned.append(len(spoken)))
    narration.narrate_node(narrate_state(tmp_path))
    assert returned == [1, 2]


def test_narration_is_paced(monkeypatch, tmp_path):
    fake_narrator(monkeypatch)
    fake_transcriber(monkeypatch, FIRST, SECOND)
    paced = [{"words": [{"word": "Grave", "start": 1.0, "end": 2.0}]}]
    monkeypatch.setattr(narration, "pace_speech_impl", lambda *args: (paced, 7.5))
    result = narration.narrate_node(narrate_state(tmp_path))
    transcript = json.loads(Path(result["transcript_path"]).read_text(encoding="utf-8"))
    assert (transcript["segments"], transcript["duration"]) == (paced, 7.5)
    assert result["metadata"]["duration"] == 7.5


def test_narrate_accepts_name_whisper_cannot_spell(monkeypatch, tmp_path):
    spoken = fake_narrator(monkeypatch)
    fake_transcriber(monkeypatch, FIRST, *["Depois, publique a massagem."] * 5)
    narration.narrate_node(narrate_state(tmp_path))
    assert spoken == [FIRST] + [SECOND] * 5


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (FIRST, "Depois, publique mensagem."),  # palavra que o Whisper não ouviu
        (FIRST, "publique a mensagem."),
        (FIRST, "Depois, publique uma a mensagem."),
        (FIRST.replace("aplicativo", "apli cativo"), SECOND),
        (FIRST.replace("o aplicativo", "aplicativo todo dia"), SECOND),
    ],
)
def test_captions_always_use_the_script(monkeypatch, tmp_path, first, second):
    fake_narrator(monkeypatch)
    fake_transcriber(monkeypatch, first, *[second] * 5)
    result = narration.narrate_node(narrate_state(tmp_path))
    transcript = json.loads(Path(result["transcript_path"]).read_text(encoding="utf-8"))
    words = [word for segment in transcript["segments"] for word in segment["words"]]
    assert " ".join(word["word"] for word in words) == SCRIPT
    assert all(word["start"] < word["end"] for word in words)
    assert [word["start"] for word in words] == sorted(word["start"] for word in words)


def test_narrate_gives_up_on_unintelligible_sentence(monkeypatch, tmp_path):
    fake_narrator(monkeypatch)
    fake_transcriber(monkeypatch, *["um"] * 5)
    with pytest.raises(UserError, match="5 tentativas"):
        narration.narrate_node(narrate_state(tmp_path))


def test_narrate_rejects_another_pitch(monkeypatch, tmp_path):
    fake_narrator(monkeypatch, hz=196)  # 7 semitons acima da partitura
    fake_transcriber(monkeypatch, FIRST, SECOND)
    with pytest.raises(UserError, match="tom"):
        narration.narrate_node(narrate_state(tmp_path))


def fake_llm(monkeypatch):
    calls = []

    class FakeLLM:
        def with_structured_output(self, schema):
            self.schema = schema
            return self

        def invoke(self, messages):
            calls.append(self.schema)
            if self.schema is schemas.NarrationScript:
                return schemas.NarrationScript(theme="voz", text=SCRIPT)
            if self.schema is schemas.SoundPlan:
                return schemas.SoundPlan(emotions=["animacao", "confianca"], mood="")
            return schemas.ScenePlan(scenes=[{"start": 0, "title": "Sua voz", "icon": "microphone"}])

    monkeypatch.setattr(llm, "ChatOpenAI", lambda **_: FakeLLM())
    return calls


def test_write_script_rejects_silence(monkeypatch, tmp_path):
    calls = fake_llm(monkeypatch)
    write_transcript(tmp_path / "t.json")
    with pytest.raises(ValueError, match="Nenhuma fala reconhecida"):
        narration.write_script_node({"job_dir": str(tmp_path), "transcript_path": str(tmp_path / "t.json")})
    assert not calls


@pytest.mark.parametrize(("voice_dir", "language"), [("v", None), (None, "pt")])
def test_example_language_is_detected(monkeypatch, tmp_path, voice_dir, language):
    (tmp_path / "intermediate").mkdir()
    languages = fake_transcriber(monkeypatch, "hello")
    audio.transcribe_node(
        {
            "job_dir": str(tmp_path),
            "root_dir": str(tmp_path),
            "audio_clean_path": "a.wav",
            "voice_dir": voice_dir,
            "metadata": {"duration": 2.0, "has_video": True},
        }
    )
    assert languages == [language]


def test_missing_voice_fails_early(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("OPENAI_API_KEY", "teste")
    (tmp_path / "exemplo.mp4").touch()
    with pytest.raises(SystemExit):
        cli.main([str(tmp_path / "exemplo.mp4"), "--narrar"], root=tmp_path)
    assert "--criar-voz" in capsys.readouterr().err
    assert not (tmp_path / "jobs").exists()


@needs_ffmpeg
def test_graph_from_example_to_video(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENAI_API_KEY", "teste")
    example = tmp_path / "exemplo.mp4"
    lavfi = ["-f", "lavfi", "-i", "color=s=320x240:d=2", "-f", "lavfi", "-i", "sine=440:d=2"]
    subprocess.run(["ffmpeg", "-v", "error", *lavfi, str(example)], check=True)
    profile = tmp_path / "voices" / "default"
    profile.mkdir(parents=True)
    (profile / "timbre.safetensors").touch()
    (profile / "partitura.json").write_text('{"median_midi": 48.0}', encoding="utf-8")
    calls = fake_llm(monkeypatch)
    fake_transcriber(monkeypatch, "fala do exemplo", FIRST, SECOND)
    fake_narrator(monkeypatch)

    def download(url, output_dir, allowed_root="."):
        Path(output_dir).mkdir(parents=True)
        return shutil.copy2(example, Path(output_dir) / "input.mp4")

    monkeypatch.setattr(runner, "download_audio_impl", download)
    fake_animation(monkeypatch, 5.8)
    steps = []
    runner.run_job(tmp_path, "ab12cd34", "https://youtu.be/a", profile, steps.append)

    assert steps == [
        "download",
        "ingest",
        "preprocess_audio",
        "transcribe",
        "write_script",
        "narrate",
        "direct_sound",
        "plan_animation",
        "animate",
    ]
    job = next((tmp_path / "jobs").iterdir())
    info = inspect_media_impl(str(job / "output" / "output_final.mp4"), str(tmp_path))
    assert (info["width"], info["height"], info["has_audio"]) == (1080, 1920, True)
    assert info["duration"] == pytest.approx(5.8, abs=0.2)
    assert calls == [schemas.NarrationScript, schemas.SoundPlan]


def test_route_input():
    assert graph.route_input({"script_path": "roteiro.txt"}) == "prepare_speech"
    assert graph.route_input({"script_path": ""}) == "ingest"


@needs_ffmpeg
def test_graph_from_script_to_video(monkeypatch, tmp_path):
    profile = tmp_path / "voices" / "default"
    profile.mkdir(parents=True)
    (profile / "partitura.json").write_text('{"median_midi": 48.0}', encoding="utf-8")
    monkeypatch.setenv("OPENAI_API_KEY", "teste")
    calls = fake_llm(monkeypatch)
    fake_transcriber(monkeypatch, FIRST, SECOND)
    fake_narrator(monkeypatch)
    script = tmp_path / "jobs" / "ab12cd34" / "intermediate" / "roteiro.txt"
    script.parent.mkdir(parents=True)
    script.write_text(SCRIPT, encoding="utf-8")
    fake_animation(monkeypatch, 5.8)
    steps = []
    output = runner.run_job(tmp_path, "ab12cd34", str(script), profile, steps.append)

    assert steps == ["prepare_speech", "narrate", "direct_sound", "plan_animation", "animate"]
    assert inspect_media_impl(output, str(tmp_path))["has_audio"]
    assert json.loads((script.parent / "narracao.json").read_text(encoding="utf-8"))["text"] == SCRIPT
    assert calls == [schemas.SoundPlan]


@needs_ffmpeg
def test_graph_without_voice_keeps_the_drawn_scenes(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENAI_API_KEY", "teste")
    write_wav(tmp_path / "fala.wav", voice(130.81, 2))
    calls = fake_llm(monkeypatch)
    fake_transcriber(monkeypatch, "minha fala")
    steps = []
    output = runner.run_job(tmp_path, "ab12cd34", str(tmp_path / "fala.wav"), None, steps.append)
    assert steps == ["ingest", "preprocess_audio", "transcribe", "plan_scenes", "render"]
    assert inspect_media_impl(output, str(tmp_path))["has_audio"]
    assert calls == [schemas.ScenePlan]


@pytest.mark.parametrize(
    ("args", "message"),
    [(["https://evil.com/a", "--narrar"], "Use um link"), (["https://youtu.be/a"], "arquivo não encontrado")],
)
def test_cli_rejects_link(monkeypatch, tmp_path, capsys, args, message):
    monkeypatch.setenv("OPENAI_API_KEY", "teste")
    monkeypatch.setattr(cli, "has_voice", lambda voice_dir: True)
    with pytest.raises(SystemExit):
        cli.main(args, root=tmp_path)
    assert message in capsys.readouterr().err
    assert not (tmp_path / "jobs").exists()


HOOK, CTA = "E se sobrasse tempo na sua semana?", "Chama a gente na DM."
GOOD = " ".join(["Uma tarefa por vez,"] * 15) + " fim."  # 61 palavras


def speech_state(tmp_path, development="Mostre uma mesa cheia de papéis."):
    folder = tmp_path / "intermediate"
    folder.mkdir()
    (folder / "roteiro.txt").write_text(f"{HOOK} {development} {CTA}", encoding="utf-8")
    parts = {"hook": HOOK, "development": development, "cta": CTA}
    (folder / "partes.json").write_text(json.dumps(parts), encoding="utf-8")
    return {"job_dir": str(tmp_path), "script_path": str(folder / "roteiro.txt")}


def speech(spoken, is_direction=True):
    return schemas.SpeechCheck(is_direction=is_direction, spoken=spoken)


def test_ready_speech_is_kept_word_for_word(monkeypatch, tmp_path):
    fake_answers(monkeypatch, narration, speech("", is_direction=False))
    assert narration.prepare_speech_node(speech_state(tmp_path)) == {}
    assert not (tmp_path / "intermediate" / "fala.txt").exists()


def test_direction_becomes_speech(monkeypatch, tmp_path):
    asked = fake_answers(monkeypatch, narration, speech(GOOD))
    result = narration.prepare_speech_node(speech_state(tmp_path))
    assert result == {"script_path": str(tmp_path / "intermediate" / "fala.txt")}
    assert Path(result["script_path"]).read_text(encoding="utf-8") == f"{HOOK} {GOOD} {CTA}"
    assert "Mostre uma mesa" in asked[0]


@pytest.mark.parametrize("bad", ["Curta demais.", "palavra " * 120, f"{GOOD} São 30 tarefas."])
def test_bad_speech_is_asked_again_once(monkeypatch, tmp_path, bad):
    state = speech_state(tmp_path)
    asked = fake_answers(monkeypatch, narration, speech(bad), speech(GOOD))
    assert narration.prepare_speech_node(state)
    assert "PROBLEMA" in asked[1] and "PROBLEMA" not in asked[0]
    (tmp_path / "intermediate" / "fala.txt").unlink()
    fake_answers(monkeypatch, narration, speech(bad), speech(bad))
    with pytest.raises(UserError, match="Escreva o Desenvolvimento como fala"):
        narration.prepare_speech_node(state)
    assert not (tmp_path / "intermediate" / "fala.txt").exists()


def test_script_without_parts_skips_the_llm(monkeypatch, tmp_path):
    state = speech_state(tmp_path)
    (tmp_path / "intermediate" / "partes.json").unlink()
    monkeypatch.setattr(narration, "get_llm", lambda: pytest.fail("chamou o LLM"))
    assert narration.prepare_speech_node(state) == {}


def sound_state(monkeypatch, tmp_path, moods=()):
    folder = tmp_path / "intermediate"
    folder.mkdir()
    words = [{"word": w, "start": i * 0.2, "end": i * 0.2 + 0.2} for i, w in enumerate(SCRIPT.split())]
    (folder / "narracao.json").write_text(json.dumps({"duration": 4, "segments": [{"words": words}]}), encoding="utf-8")
    used = []
    monkeypatch.setattr(sound, "finish_voice_impl", lambda wav, words, emotions, *args: used.append(emotions))
    monkeypatch.setattr(sound, "load_catalog_impl", lambda *args: [Track("a", tuple(moods), 90, "")])
    return used, {
        "job_dir": str(tmp_path),
        "root_dir": str(tmp_path),
        "audio_clean_path": str(folder / "narracao.wav"),
        "transcript_path": str(folder / "narracao.json"),
        "log_path": str(folder / "pipeline.log"),
    }


def test_sound_plan_is_asked_again_once(monkeypatch, tmp_path):
    _, state = sound_state(monkeypatch, tmp_path)
    wrong, right = (schemas.SoundPlan(emotions=names, mood="") for names in (["animacao"], ["animacao"] * 2))
    asked = fake_answers(monkeypatch, sound, wrong, right)
    result = sound.direct_sound_node(state)
    assert result == {"voice_path": str(tmp_path / "intermediate" / "voz.wav"), "mood": ""}
    assert len(asked) == 2


def test_wrong_plan_twice_uses_confidence(monkeypatch, tmp_path):
    used, state = sound_state(monkeypatch, tmp_path)
    fake_answers(monkeypatch, sound, *[schemas.SoundPlan(emotions=[], mood="")] * 2)
    sound.direct_sound_node(state)
    assert set(used[0]) == {"confianca"}


def test_mood_comes_from_the_catalog(monkeypatch, tmp_path):
    _, state = sound_state(monkeypatch, tmp_path, moods=["Happy", "Hopeful"])
    unknown, known = (schemas.SoundPlan(emotions=["animacao"] * 2, mood=mood) for mood in ("Alegre", "Hopeful"))
    asked = fake_answers(monkeypatch, sound, unknown, known)
    assert sound.direct_sound_node(state)["mood"] == "Hopeful"
    assert "Happy, Hopeful" in asked[0]

    fake_answers(monkeypatch, sound, unknown, unknown)
    assert sound.direct_sound_node(state)["mood"] == ""


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        ("Chama na DM: primeira conversa.", "Chama na dê eme: primeira conversa."),
        ("A IA responde.", "A iá responde."),
        ("Comenta FERIADO aqui.", "Comenta feriado aqui."),
        ("Mande pelo WhatsApp ou CRM.", "Mande pelo WhatsApp ou CRM."),
    ],
)
def test_spoken_form(written, spoken):
    assert narration.spoken_form(written) == spoken


def narrate_takes(monkeypatch, tmp_path, sentence, *heard):
    said = []
    monkeypatch.setattr(narration, "narrate_impl", lambda text, voice, out, root: (said.append(text), out)[1])
    texts = iter(heard)

    class Transcriber:
        def invoke(self, args):
            words = [{"word": word, "start": i, "end": i + 1} for i, word in enumerate(next(texts).split())]
            return {"transcript": {"segments": [{"words": words}]}}

    monkeypatch.setattr(narration, "transcribe_audio", Transcriber())
    wav, words = narration._narrate_sentence({"root_dir": str(tmp_path), "voice_dir": ""}, sentence, tmp_path)
    return said, Path(wav).stem, " ".join(word["word"] for word in words)


def test_take_with_the_acronym_wins(monkeypatch, tmp_path):
    sentence = "Quer saber mais sobre isso tudo hoje? Então chama na DM agora."
    wrong = "Quer saber mais sobre isso tudo hoje? Então chama na dona agora."
    right = "Quer saber mas sobre isto tudo hoje? Então chama na DAME agora."
    said, take, caption = narrate_takes(monkeypatch, tmp_path, sentence, wrong, right, wrong, wrong, wrong)
    assert "dê eme" in said[0] and take == "1" and caption == sentence


def test_a_perfect_take_ends_the_search(monkeypatch, tmp_path):
    sentence = "Um dois três quatro cinco seis sete oito nove dez."
    said, take, _ = narrate_takes(monkeypatch, tmp_path, sentence, sentence.replace("dez", "deus"), sentence)
    assert len(said) == 2 and take == "1"
