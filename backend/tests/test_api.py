import json
import threading
import time

import pytest
from helpers import URL, fake_run, open_client, wait_for

from app.core.errors import UserError


def test_voice(client, root):
    assert client.get("/api/voice").json()["notes"][0]["note"] == "Dó3"
    (root / "voices" / "default" / "timbre.safetensors").unlink()
    assert client.get("/api/voice").json() == {"ready": False, "notes": []}
    assert client.post("/api/jobs", json={"url": URL}).status_code == 409


@pytest.mark.parametrize("name", ["MOTOR_KEY", "PEXELS_API_KEY"])
@pytest.mark.parametrize("value", [None, "", " "])
def test_motor_keys_are_required(client, root, monkeypatch, name, value):
    monkeypatch.delenv(name) if value is None else monkeypatch.setenv(name, value)
    response = client.post("/api/jobs", json={"url": URL})
    assert (response.status_code, response.json()["detail"]) == (
        409,
        "Defina PEXELS_API_KEY e MOTOR_KEY em backend/.env.motor.",
    )
    assert not (root / "jobs").exists()


def test_short_motor_key_is_refused(client, root, monkeypatch):
    monkeypatch.setenv("MOTOR_KEY", "x" * 31)
    response = client.post("/api/jobs", json={"url": URL})
    detail = response.json()["detail"]
    assert response.status_code == 409 and "32 caracteres" in detail and "backend/.env.motor" in detail
    assert "xxx" not in detail and not (root / "jobs").exists()


def test_job_lifecycle(client, monkeypatch):
    fake_run(monkeypatch, lambda job_dir, on_step: on_step("render"))
    response = client.post("/api/jobs", json={"url": URL})
    assert response.status_code == 202
    job = wait_for(client, response.json()["id"], "completed")
    assert (job["script"], job["step"], job["error"], job["url"]) == ("Meu roteiro.", None, None, URL)
    assert [item["id"] for item in client.get("/api/jobs").json()] == [job["id"]]
    video = client.get(f"/api/jobs/{job['id']}/video", headers={"Range": "bytes=0-9"})
    assert (video.status_code, video.content, video.headers["content-type"]) == (206, b"0123456789", "video/mp4")
    download = client.get(f"/api/jobs/{job['id']}/video?download=1")
    assert f'attachment; filename="clipscript-{job["id"]}.mp4"' in download.headers["content-disposition"]


@pytest.mark.parametrize(
    ("error", "message"),
    [(UserError("O vídeo é privado."), "O vídeo é privado."), (RuntimeError("/app/jobs/x: falha"), "Erro interno")],
)
def test_failed_job_shows_error(client, monkeypatch, error, message):
    def fail(job_dir, on_step):
        on_step("download")
        raise error

    fake_run(monkeypatch, fail)
    job = wait_for(client, client.post("/api/jobs", json={"url": URL}).json()["id"], "failed")
    assert message in job["error"] and "/app" not in job["error"]
    assert job["step"] == "download"
    assert client.get(f"/api/jobs/{job['id']}/video").status_code == 404


def test_queue_reuses_active_url_and_runs_one_at_a_time(client, monkeypatch):
    release = threading.Event()
    calls = fake_run(monkeypatch, lambda job_dir, on_step: release.wait(5))
    first = client.post("/api/jobs", json={"url": URL}).json()
    wait_for(client, first["id"], "running")
    again = client.post("/api/jobs", json={"url": URL}).json()
    other = client.post("/api/jobs", json={"url": "https://youtu.be/outro"}).json()
    assert again["id"] == first["id"] and calls == [URL]
    assert client.get(f"/api/jobs/{other['id']}").json()["status"] == "queued"
    release.set()
    wait_for(client, other["id"], "completed")
    assert calls == [URL, "https://youtu.be/outro"]


def test_client_ends_only_after_the_running_job(root, monkeypatch):
    started, finished = threading.Event(), threading.Event()

    def body(job_dir, on_step):
        started.set()
        time.sleep(0.3)
        finished.set()

    fake_run(monkeypatch, body)
    with open_client(root) as client:
        client.post("/api/jobs", json={"url": URL})
        assert started.wait(5)
    # Depois daqui o monkeypatch é desfeito, e a fila chamaria o run_job verdadeiro.
    assert finished.is_set()


def test_restart_marks_interrupted(root):
    job_dir = root / "jobs" / "ab12cd34"
    job_dir.mkdir(parents=True)
    (root / "jobs" / "deadbeef").mkdir()  # job da linha de comando, sem job.json
    job = {"id": "ab12cd34", "url": URL, "status": "running", "step": "render", "error": None}
    (job_dir / "job.json").write_text(
        json.dumps({**job, "created_at": "2026-12-29T00:00:00+00:00"}), encoding="utf-8"
    )
    with open_client(root) as client:
        jobs = client.get("/api/jobs").json()
    assert len(jobs) == 1 and jobs[0]["status"] == "failed" and "interrompido" in jobs[0]["error"]


def test_rejects_bad_input(client, root):
    assert client.post("/api/jobs", json={"url": "https://evil.com/a"}).status_code == 422
    assert client.get("/api/jobs/XYZ").status_code == 422
    assert client.get("/api/jobs/..%2f..%2fab").status_code in (404, 422)
    assert client.get("/api/jobs/ab12cd34").status_code == 404
    assert client.get("/api/jobs", headers={"Host": "evil.com"}).status_code == 400
    assert not (root / "jobs").exists()
