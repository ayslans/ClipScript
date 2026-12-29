import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

import jwt
from fastapi.testclient import TestClient

from app.agent import runner
from app.agent.nodes import footage
from app.main import create_app
from app.services import job_queue

URL = "https://youtu.be/abc"
SECRET = "segredo-de-teste-com-32-caracteres"


def bearer(secret=SECRET, algorithm="HS256", **claims):
    payload = {"sub": "ana", "exp": int(time.time()) + 60, **claims}
    payload = {name: value for name, value in payload.items() if value is not None}
    return {"Authorization": f"Bearer {jwt.encode(payload, secret, algorithm=algorithm)}"}


@contextmanager
def open_client(root):
    with TestClient(create_app(root), base_url="http://localhost", headers=bearer()) as client:
        try:
            yield client
        finally:
            # Um job em curso depois do monkeypatch chamaria o run_job verdadeiro e baixaria modelos.
            client.app.state.queue.shutdown(wait=True)


def fake_run(monkeypatch, body=lambda job_dir, on_step: None):
    calls = []

    def run_job(root, job_id, source, voice_dir, on_step):
        calls.append(source)
        job_dir = root / "jobs" / job_id
        body(job_dir, on_step)
        script = job_dir / "intermediate" / "roteiro.txt"
        if not script.is_file():  # no vídeo da semana, o roteiro já existe
            script.parent.mkdir(exist_ok=True)
            script.write_text("Meu roteiro.", encoding="utf-8")
        (job_dir / "output").mkdir(exist_ok=True)
        (job_dir / "output" / "output_final.mp4").write_text("0123456789abc", encoding="utf-8")

    monkeypatch.setattr(job_queue, "run_job", run_job)
    return calls


def fake_footage(monkeypatch, seconds, on_call=lambda: None):
    """O motor grava cenas pretas com um tom; devolve os pedidos recebidos."""
    calls = []

    def create(job_id, script, terms, output_mp4, allowed_root="."):
        calls.append((job_id, script, terms))
        on_call()
        Path(output_mp4).parent.mkdir(parents=True, exist_ok=True)
        sources = ["-f", "lavfi", "-i", f"color=black:s=1080x1920:r=30:d={seconds}"]
        sources += ["-f", "lavfi", "-i", f"sine=440:d={seconds}:r=48000"]
        subprocess.run(["ffmpeg", "-v", "error", "-y", *sources, "-c:a", "aac", output_mp4], check=True)
        return output_mp4

    monkeypatch.setattr(footage, "create_footage_video_impl", create)
    monkeypatch.setattr(runner, "wait_until_idle", lambda: None)
    return calls


def wait_for(client, job_id, *statuses, seconds=5):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] in statuses:
            return job
        time.sleep(0.01)
    raise AssertionError(f"job parado em {job}")
