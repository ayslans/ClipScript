import json
import os
import shutil
import threading

import pytest
from helpers import NAMES, URL, fake_run, open_client, settle, wait_for, write_week

from app.core.errors import UserError
from app.services.drive_folder import WEEK_FILE


def keys_of(client):
    return [script["key"] for script in client.get("/api/week").json()["scripts"]]


def generate(client, keys=None):
    response = client.post("/api/week", json={"keys": keys or keys_of(client)[:7]})
    assert response.status_code == 202, response.text
    return response.json()


def videos(folder):
    return sorted(path.name for path in folder.glob("*.mp4"))


def archived(folder):
    return sorted(path.name for path in (folder / "SEMANA-ANTERIOR").iterdir())


def fail_on(name):
    def body(job_dir, on_step):
        on_step("narrate")
        if name in (job_dir / "intermediate" / "roteiro.txt").read_text(encoding="utf-8"):
            raise RuntimeError("falha")

    return body


def test_week_generates_seven_in_chosen_order(client, folder, monkeypatch, root):
    calls = fake_run(monkeypatch)
    scripts = client.get("/api/week").json()["scripts"]
    chosen = [scripts[8], *scripts[:6]]
    jobs = generate(client, [script["key"] for script in chosen])
    assert [job["slot"] for job in jobs] == list(range(7)) and jobs[0]["title"] == "Roteiro nove"
    for job, script in zip(jobs, chosen, strict=True):
        done = wait_for(client, job["id"], "completed")
        assert done["folder"]["saved_at"] and done["folder"]["error"] is None
        assert done["script"] == script["text"]
    assert videos(folder) == [f"SEMANANEW{number}.mp4" for number in range(7)]
    assert calls == [str(root / "jobs" / job["id"] / "intermediate" / "roteiro.txt") for job in jobs]


def test_wrong_choices(client, folder, monkeypatch, root):
    fake_run(monkeypatch)
    write_week(folder, extra="\n10) Roteiro dez\nAtende 24/7.\n")
    (folder / "SEMANANEW0.mp4").touch()
    keys = keys_of(client)
    for wrong in (keys[:6], keys[:8], [keys[0], *keys[:6]], [keys[9], *keys[:6]]):
        assert client.post("/api/week", json={"keys": wrong}).status_code == 422
    assert not (root / "jobs").exists() and videos(folder) == ["SEMANANEW0.mp4"]


def test_fewer_than_seven(client, folder, monkeypatch):
    fake_run(monkeypatch)
    write_week(folder, NAMES[:3])
    assert client.get("/api/week").json()["required"] == 3
    assert len(generate(client, keys_of(client))) == 3


def test_file_changed(client, folder, root):
    keys = keys_of(client)[:7]
    write_week(folder, [f"novo {name}" for name in NAMES])
    (folder / "SEMANANEW0.mp4").touch()
    response = client.post("/api/week", json={"keys": keys})
    assert (response.status_code, response.json()["detail"]) == (
        409,
        "O arquivo mudou. Confira os roteiros de novo.",
    )
    assert not (root / "jobs").exists() and videos(folder) == ["SEMANANEW0.mp4"]


def test_failed_slot_keeps_no_old_video(client, folder, monkeypatch):
    fake_run(monkeypatch, fail_on("quatro"))
    for name in [*(f"SEMANANEW{number}.mp4" for number in range(7)), "outro.mp4"]:
        (folder / name).write_text("antigo", encoding="utf-8")
    jobs = generate(client)
    assert wait_for(client, jobs[3]["id"], "failed", "completed")["status"] == "failed"
    wait_for(client, jobs[6]["id"], "completed")
    assert videos(folder) == [*(f"SEMANANEW{number}.mp4" for number in (0, 1, 2, 4, 5, 6)), "outro.mp4"]
    assert (folder / WEEK_FILE).is_file()


def test_second_click_is_refused(client, folder, monkeypatch):
    release = threading.Event()
    fake_run(monkeypatch, lambda job_dir, on_step: release.wait(5))
    keys = keys_of(client)[:7]
    jobs = generate(client, keys)
    response = client.post("/api/week", json={"keys": keys})
    assert (response.status_code, len(client.get("/api/jobs").json())) == (409, 7)
    assert "ainda estão sendo criados" in response.json()["detail"]
    release.set()
    wait_for(client, jobs[6]["id"], "completed")


def test_retry(client, folder, monkeypatch):
    fake_run(monkeypatch, fail_on("quatro"))
    jobs = generate(client)
    settle(client)
    release = threading.Event()
    calls = fake_run(monkeypatch, lambda job_dir, on_step: release.wait(5))
    retry = f"/api/jobs/{jobs[3]['id']}/retry"
    again, twice = client.put(retry), client.put(retry)
    assert again.status_code == 202 and again.json()["id"] == twice.json()["id"] != jobs[3]["id"]
    release.set()
    done = wait_for(client, again.json()["id"], "completed")
    assert len(calls) == 1 and done["script"] == "Fala do roteiro quatro."
    assert all(done[field] == jobs[3][field] for field in ("title", "batch", "slot"))
    assert "SEMANANEW3.mp4" in videos(folder)
    assert client.put(retry).status_code == 409


def test_retry_from_an_earlier_week_is_refused(client, folder, monkeypatch):
    fake_run(monkeypatch, fail_on("Fala"))
    write_week(folder, ["um"])
    [old] = generate(client, keys_of(client))
    settle(client)
    write_week(folder, ["dois"])
    generate(client, keys_of(client))
    settle(client)
    calls = fake_run(monkeypatch)
    response = client.put(f"/api/jobs/{old['id']}/retry")
    assert response.status_code == 409 and "semana anterior" in response.json()["detail"]
    assert calls == [] and len(client.get("/api/jobs").json()) == 4


def test_retry_is_only_for_weekly_videos(client, folder, monkeypatch):
    fake_run(monkeypatch)
    job = wait_for(client, client.post("/api/jobs", json={"url": URL}).json()["id"], "completed")
    assert client.put(f"/api/jobs/{job['id']}/retry").status_code == 409


def test_old_batch_never_writes(client, folder, monkeypatch):
    fake_run(monkeypatch)
    write_week(folder, NAMES[:2])
    old = generate(client, keys_of(client))
    wait_for(client, old[1]["id"], "completed")
    write_week(folder, ["novo"])
    new = generate(client, keys_of(client))
    wait_for(client, new[0]["id"], "completed")
    assert videos(folder) == ["SEMANANEW0.mp4"]
    assert client.put(f"/api/jobs/{old[1]['id']}/folder").status_code == 409
    client.app.state.queue.save_pending()
    assert videos(folder) == ["SEMANANEW0.mp4"]
    # O vídeo antigo saiu da pasta e não pode dizer que está lá.
    assert client.get(f"/api/jobs/{old[0]['id']}").json()["folder"] is None


def test_unmounted_folder(client, folder, monkeypatch, root):
    keys = keys_of(client)[:7]
    monkeypatch.setattr("os.path.ismount", lambda target: False)
    week = client.get("/api/week").json()
    assert week["scripts"] == [] and "não está disponível" in week["problem"]
    assert client.post("/api/week", json={"keys": keys}).status_code == 409
    assert not (root / "jobs").exists() and videos(folder) == []


def test_folder_lost_during_batch(client, folder, monkeypatch):
    mounted = threading.Event()
    mounted.set()
    monkeypatch.setattr("os.path.ismount", lambda target: mounted.is_set())
    first, second = threading.Event(), threading.Event()

    def body(job_dir, on_step):
        is_first = "um" in (job_dir / "intermediate" / "roteiro.txt").read_text(encoding="utf-8")
        (first if is_first else second).wait(5)

    fake_run(monkeypatch, body)
    write_week(folder, ["um", "dois"])
    jobs = generate(client, keys_of(client))
    mounted.clear()
    first.set()
    lost = wait_for(client, jobs[0]["id"], "completed")
    assert lost["error"] is None and "não está disponível" in lost["folder"]["error"]
    mounted.set()
    second.set()
    wait_for(client, jobs[1]["id"], "completed")
    client.app.state.queue.shutdown(wait=True)
    assert videos(folder) == ["SEMANANEW0.mp4", "SEMANANEW1.mp4"]
    assert client.get(f"/api/jobs/{jobs[0]['id']}").json()["folder"]["saved_at"]


def test_save_on_request(client, folder, monkeypatch):
    fake_run(monkeypatch)
    write_week(folder, ["um"])
    [job] = generate(client, keys_of(client))
    wait_for(client, job["id"], "completed")
    (folder / "SEMANANEW0.mp4").unlink()
    saved = client.put(f"/api/jobs/{job['id']}/folder")
    assert saved.status_code == 200 and saved.json()["folder"]["saved_at"]
    assert videos(folder) == ["SEMANANEW0.mp4"]


def write_jobs(root, statuses, **fields):
    for number, status in enumerate(statuses):
        job_dir = root / "jobs" / f"ab12cd3{number}"
        (job_dir / "intermediate").mkdir(parents=True)
        (job_dir / "intermediate" / "roteiro.txt").write_text("Fala.", encoding="utf-8")
        job = {"id": job_dir.name, "status": status, "title": "T", "batch": "b", "slot": number, **fields}
        (job_dir / "job.json").write_text(
            json.dumps({**job, "created_at": f"2026-12-29T00:00:0{number}+00:00"}), encoding="utf-8"
        )


def test_restart_resumes_queue(root, folder, monkeypatch):
    calls = fake_run(monkeypatch)
    write_jobs(root, ["running", "queued", "queued"], retried=True)
    with open_client(root) as client:
        wait_for(client, "ab12cd32", "completed")
        assert "interrompido" in client.get("/api/jobs/ab12cd30").json()["error"]
    assert [call.split("jobs")[1][1:9] for call in calls] == ["ab12cd31", "ab12cd32"]
    assert videos(folder) == ["SEMANANEW1.mp4", "SEMANANEW2.mp4"]


@pytest.mark.parametrize(
    ("content", "problem"),
    [(None, WEEK_FILE), (b"sem roteiros", "Nenhum roteiro"), (b"\xff\xfe\x00", "UTF-8"), (b"a" * 1_000_001, "grande")],
)
def test_file_problems(client, folder, content, problem):
    (folder / WEEK_FILE).unlink()
    if content is not None:
        (folder / WEEK_FILE).write_bytes(content)
    week = client.get("/api/week").json()
    assert problem in week["problem"] and (week["scripts"], week["required"]) == ([], 0)


@pytest.mark.parametrize("missing", ["voice", "key"])
def test_week_needs_voice_and_key(client, folder, root, monkeypatch, missing):
    (folder / "SEMANANEW0.mp4").touch()
    if missing == "voice":
        (root / "voices" / "default" / "timbre.safetensors").unlink()
    else:
        monkeypatch.delenv("OPENAI_API_KEY")
    assert client.post("/api/week", json={"keys": keys_of(client)[:7]}).status_code == 409
    assert videos(folder) == ["SEMANANEW0.mp4"]


def test_week_needs_only_voice_and_openai(client, folder, monkeypatch):
    fake_run(monkeypatch)
    for name in ("MOTOR_KEY", "PIXABAY_API_KEY", "COVERR_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    assert len(generate(client)) == 7


def test_link_video_stays_out_of_folder(client, folder, monkeypatch):
    fake_run(monkeypatch)
    job = wait_for(client, client.post("/api/jobs", json={"url": URL}).json()["id"], "completed")
    assert job["folder"] is None and videos(folder) == []
    assert client.put(f"/api/jobs/{job['id']}/folder").status_code == 409


def test_interrupted_copy(client, folder, monkeypatch):
    def half_copy(source, target):
        target.write_text("01234", encoding="utf-8")
        raise OSError("disco")

    fake_run(monkeypatch)
    monkeypatch.setattr(shutil, "copyfile", half_copy)
    write_week(folder, ["um"])
    [job] = generate(client, keys_of(client))
    assert wait_for(client, job["id"], "completed")["folder"]["error"]
    assert [path.name for path in folder.iterdir()] == [WEEK_FILE]


PARTS_WEEK = "1) A\nGancho: Oi.\nDesenvolvimento: Mostre a mesa.\nCTA: Vem."


def test_retry_keeps_the_parts(client, folder, monkeypatch, root):
    fake_run(monkeypatch, fail_on("Oi"))
    (folder / WEEK_FILE).write_text(PARTS_WEEK, encoding="utf-8")
    [job] = generate(client, keys_of(client))
    settle(client)
    fake_run(monkeypatch)
    again = client.put(f"/api/jobs/{job['id']}/retry").json()
    wait_for(client, again["id"], "completed")
    for name in ("roteiro.txt", "partes.json"):
        old, new = (root / "jobs" / i / "intermediate" / name for i in (job["id"], again["id"]))
        assert old.read_text(encoding="utf-8") == new.read_text(encoding="utf-8")


def test_job_shows_the_rewritten_speech(client, folder, monkeypatch):
    def rewrite(job_dir, on_step):
        (job_dir / "intermediate" / "fala.txt").write_text("Fala da IA.", encoding="utf-8")

    fake_run(monkeypatch, rewrite)
    write_week(folder, ["um"])
    [job] = generate(client, keys_of(client))
    done = wait_for(client, job["id"], "completed")
    assert (done["script"], done["rewritten"]) == ("Fala da IA.", True)
    fake_run(monkeypatch)
    [other] = generate(client, keys_of(client))
    done = wait_for(client, other["id"], "completed")
    assert (done["script"], done["rewritten"]) == ("Fala do roteiro um.", False)


def test_new_week_moves_the_old_videos(client, folder, monkeypatch):
    for week, count in (("a", 7), ("b", 7), ("c", 3)):
        fake_run(monkeypatch, lambda job_dir, on_step: None)
        write_week(folder, [f"{week} {name}" for name in NAMES[:count]])
        generate(client, keys_of(client))
        settle(client)
        for video in folder.glob("*.mp4"):
            video.write_text(week, encoding="utf-8")
    assert videos(folder) == [f"SEMANANEW{number}.mp4" for number in range(3)]
    assert archived(folder) == [f"SEMANANEW{number}.mp4" for number in range(7)]
    assert {path.read_text(encoding="utf-8") for path in (folder / "SEMANA-ANTERIOR").iterdir()} == {"b"}


def test_archive_resumes_after_a_failure(client, folder, monkeypatch):
    fake_run(monkeypatch)
    for number in range(7):
        (folder / f"SEMANANEW{number}.mp4").write_text("desta semana", encoding="utf-8")
    replace, moved = os.replace, []

    def offline_on_the_fourth(source, target):
        if "SEMANA-ANTERIOR" in str(target):
            if len(moved) == 3:
                raise OSError("Google Drive fechado")
            moved.append(target)
        replace(source, target)

    monkeypatch.setattr(os, "replace", offline_on_the_fourth)
    keys = keys_of(client)[:7]
    assert client.post("/api/week", json={"keys": keys}).status_code == 409
    assert client.get("/api/jobs").json() == []
    monkeypatch.setattr(os, "replace", replace)
    generate(client, keys)
    settle(client)
    old = [folder / "SEMANA-ANTERIOR" / f"SEMANANEW{number}.mp4" for number in range(7)]
    assert [path.read_text(encoding="utf-8") for path in old] == ["desta semana"] * 7
    assert len(archived(folder)) == 7 and len(videos(folder)) == 7


def test_archive_keeps_other_files(client, folder, monkeypatch):
    fake_run(monkeypatch)
    (folder / "SEMANA-ANTERIOR").mkdir()
    for path in (folder / "SEMANA-ANTERIOR" / "notas.txt", folder / "outro.mp4", folder / "SEMANANEW0.mp4"):
        path.write_text("meu", encoding="utf-8")
    write_week(folder, ["um"])
    generate(client, keys_of(client))
    settle(client)
    assert archived(folder) == ["SEMANANEW0.mp4", "notas.txt"]
    assert videos(folder) == ["SEMANANEW0.mp4", "outro.mp4"]


def test_nothing_to_archive_keeps_the_archive(client, folder, monkeypatch):
    fake_run(monkeypatch)
    (folder / "SEMANA-ANTERIOR").mkdir()
    (folder / "SEMANA-ANTERIOR" / "SEMANANEW5.mp4").touch()
    write_week(folder, ["um"])
    generate(client, keys_of(client))
    settle(client)
    assert archived(folder) == ["SEMANANEW5.mp4"]


def test_failed_video_is_retried_once(client, folder, monkeypatch, root):
    fake_run(monkeypatch, fail_on("um"))
    write_week(folder, ["um"])
    generate(client, keys_of(client))
    jobs = settle(client)
    assert [(job["slot"], job["status"]) for job in jobs] == [(0, "failed")] * 2
    assert [client.app.state.queue.get(job["id"]).retried for job in jobs] == [False, True]


def test_retry_that_works_fills_the_folder(client, folder, monkeypatch):
    failures = ["falha uma vez"]

    def body(job_dir, on_step):
        if "quatro" in (job_dir / "intermediate" / "roteiro.txt").read_text(encoding="utf-8") and failures:
            failures.pop()
            raise RuntimeError("falha")

    fake_run(monkeypatch, body)
    generate(client)
    assert len(settle(client)) == 8
    assert videos(folder) == [f"SEMANANEW{number}.mp4" for number in range(7)]


def test_interrupted_weekly_video_continues(root, folder, monkeypatch):
    calls = fake_run(monkeypatch)
    write_jobs(root, ["running", "queued"])
    with open_client(root) as client:
        jobs = settle(client)
    assert len(calls) == 2 and [job["slot"] for job in jobs] == [0, 1, 0]
    assert videos(folder) == ["SEMANANEW0.mp4", "SEMANANEW1.mp4"]


def test_link_job_is_not_retried(client, folder, monkeypatch):
    def fail(job_dir, on_step):
        raise RuntimeError("falha")

    fake_run(monkeypatch, fail)
    client.post("/api/jobs", json={"url": URL})
    assert [job["status"] for job in settle(client)] == ["failed"]


def test_video_left_out_of_the_folder_is_saved_before_the_next_week(client, folder, monkeypatch):
    fake_run(monkeypatch)
    write_week(folder, ["um"])
    monkeypatch.setattr("app.services.drive_folder.save_video", lambda *args: (_ for _ in ()).throw(UserError("fechado")))
    generate(client, keys_of(client))
    settle(client)
    write_week(folder, ["dois"])
    response = client.post("/api/week", json={"keys": keys_of(client)})
    assert response.status_code == 409 and len(client.get("/api/jobs").json()) == 1
    monkeypatch.undo()
    monkeypatch.setenv("DRIVE_FOLDER", str(folder))
    monkeypatch.setattr("os.path.ismount", lambda target: True)
    monkeypatch.setenv("OPENAI_API_KEY", "teste")
    fake_run(monkeypatch)
    generate(client, keys_of(client))
    settle(client)
    assert archived(folder) == videos(folder) == ["SEMANANEW0.mp4"]


def test_script_stays_out_of_the_server_log(client, folder, monkeypatch, caplog):
    message = "Fala secreta do roteiro"

    def fail(job_dir, on_step):
        raise ValueError(message)

    fake_run(monkeypatch, fail)
    write_week(folder, ["um"])
    generate(client, keys_of(client))
    settle(client)
    assert "ValueError" in caplog.text and "secreta" not in caplog.text
