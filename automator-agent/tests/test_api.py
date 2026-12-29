import json
import sys
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import api
from scripts.errors import UserError

URL = "https://youtu.be/abc"


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "teste")
    voice = tmp_path / "voices" / "default"
    voice.mkdir(parents=True)
    (voice / "timbre.safetensors").touch()
    note = {"word": "oi", "start": 0, "end": 1, "note": "Dó3", "midi": 48.0, "loudness_db": -20.0}
    (voice / "partitura.json").write_text(json.dumps({"median_midi": 48.0, "notes": [note]}), encoding="utf-8")
    return tmp_path


@pytest.fixture
def client(root):
    with TestClient(api.create_app(root), base_url="http://localhost") as test_client:
        yield test_client


def fake_run(monkeypatch, body=lambda job_dir, on_step: None):
    calls = []

    def run_job(root, job_id, source, voice_dir, on_step):
        calls.append(source)
        job_dir = root / "jobs" / job_id
        body(job_dir, on_step)
        for name, content in (("intermediate/roteiro.txt", "Meu roteiro."), ("output/output_final.mp4", "0123456789abc")):
            (job_dir / name).parent.mkdir(exist_ok=True)
            (job_dir / name).write_text(content, encoding="utf-8")

    monkeypatch.setattr(api, "run_job", run_job)
    return calls


def wait_for(client, job_id, *statuses):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] in statuses:
            return job
        time.sleep(0.01)
    raise AssertionError(f"job parado em {job}")


def test_voice(client, root):
    assert client.get("/api/voice").json()["notes"][0]["note"] == "Dó3"
    (root / "voices" / "default" / "timbre.safetensors").unlink()
    assert client.get("/api/voice").json() == {"ready": False, "notes": []}
    assert client.post("/api/jobs", json={"url": URL}).status_code == 409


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


def test_restart_marks_interrupted(root):
    job_dir = root / "jobs" / "ab12cd34"
    job_dir.mkdir(parents=True)
    (root / "jobs" / "deadbeef").mkdir()  # job da linha de comando, sem job.json
    job = {"id": "ab12cd34", "url": URL, "status": "running", "step": "render", "error": None}
    (job_dir / "job.json").write_text(
        json.dumps({**job, "created_at": "2026-12-29T00:00:00+00:00"}), encoding="utf-8"
    )
    with TestClient(api.create_app(root), base_url="http://localhost") as client:
        jobs = client.get("/api/jobs").json()
    assert len(jobs) == 1 and jobs[0]["status"] == "failed" and "interrompido" in jobs[0]["error"]


def test_rejects_bad_input(client, root):
    assert client.post("/api/jobs", json={"url": "https://evil.com/a"}).status_code == 422
    assert client.get("/api/jobs/XYZ").status_code == 422
    assert client.get("/api/jobs/..%2f..%2fab").status_code in (404, 422)
    assert client.get("/api/jobs/ab12cd34").status_code == 404
    assert client.get("/api/jobs", headers={"Host": "evil.com"}).status_code == 400
    assert not (root / "jobs").exists()
