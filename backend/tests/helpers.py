import time

import jwt

from app.services import job_queue

URL = "https://youtu.be/abc"
SECRET = "segredo-de-teste-com-32-caracteres"


def bearer(secret=SECRET, algorithm="HS256", **claims):
    payload = {"sub": "ana", "exp": int(time.time()) + 60, **claims}
    payload = {name: value for name, value in payload.items() if value is not None}
    return {"Authorization": f"Bearer {jwt.encode(payload, secret, algorithm=algorithm)}"}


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


def wait_for(client, job_id, *statuses):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] in statuses:
            return job
        time.sleep(0.01)
    raise AssertionError(f"job parado em {job}")
