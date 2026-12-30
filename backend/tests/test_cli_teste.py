import json

import pytest
from helpers import write_week

from app import cli
from app.core.errors import UserError
from app.services.drive_folder import TEST_FILE


@pytest.fixture
def new_file(folder):
    write_week(folder, ["um", "dois", "três", "quatro"], file=TEST_FILE)
    (folder / "SEMANANEW0.mp4").write_text("da semana", encoding="utf-8")
    return folder


def fake_job(monkeypatch, fail_on=None):
    spoken = []

    def run_job(root, job_id, source, voice_dir, on_step):
        text = cli.Path(source).read_text(encoding="utf-8")
        spoken.append(text)
        if fail_on and fail_on in text:
            raise UserError("A narração falhou.")
        video = root / "jobs" / job_id / "output" / "output_final.mp4"
        video.parent.mkdir(parents=True)
        video.write_text(text, encoding="utf-8")
        return str(video)

    monkeypatch.setattr(cli, "run_job", run_job)
    return spoken


def videos(folder):
    return {path.name: path.read_text(encoding="utf-8") for path in folder.glob("*.mp4")}


def test_three_scripts_become_three_videos(root, new_file, monkeypatch):
    spoken = fake_job(monkeypatch)
    cli.main(["--teste"], root=root)
    assert spoken == [f"Fala do roteiro {name}." for name in ("um", "dois", "três")]
    assert videos(new_file) == {
        "SEMANANEW0.mp4": "da semana",
        **{f"TESTE{number}.mp4": text for number, text in enumerate(spoken)},
    }
    assert not (root / "jobs" / "semana.json").exists()


def test_refuses_while_the_queue_works(root, new_file, monkeypatch, capsys):
    spoken = fake_job(monkeypatch)
    job = {"id": "ab12cd34", "status": "running", "created_at": "2026-12-30T00:00:00+00:00"}
    (root / "jobs" / "ab12cd34").mkdir(parents=True)
    (root / "jobs" / "ab12cd34" / "job.json").write_text(json.dumps(job), encoding="utf-8")
    with pytest.raises(SystemExit):
        cli.main(["--teste"], root=root)
    assert "Há um vídeo em criação. Espere terminar." in capsys.readouterr().err
    assert spoken == [] and "TESTE0.mp4" not in videos(new_file)


def test_one_failure_does_not_stop_the_others(root, new_file, monkeypatch, capsys):
    fake_job(monkeypatch, fail_on="dois")
    with pytest.raises(SystemExit) as stop:
        cli.main(["--teste"], root=root)
    assert stop.value.code == 1
    assert "A narração falhou." in capsys.readouterr().out
    assert set(videos(new_file)) == {"SEMANANEW0.mp4", "TESTE0.mp4", "TESTE2.mp4"}


def test_no_valid_script_is_explained(root, folder, monkeypatch, capsys):
    fake_job(monkeypatch)
    write_week(folder, ["24/7"], file=TEST_FILE)
    with pytest.raises(SystemExit):
        cli.main(["--teste"], root=root)
    assert TEST_FILE in capsys.readouterr().err


@pytest.mark.parametrize("args", [[], ["--narrar"]])
def test_input_is_still_required_without_teste(root, capsys, args):
    with pytest.raises(SystemExit):
        cli.main(args, root=root)
    assert "informe" in capsys.readouterr().err
