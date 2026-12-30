import re
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

import jwt
from fastapi.testclient import TestClient

from app.agent import schemas
from app.agent.drawings.layouts import LAYOUTS
from app.agent.nodes import animation
from app.main import create_app
from app.services import job_queue
from app.services.drive_folder import WEEK_FILE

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


def fake_answers(monkeypatch, module, *answers):
    """O LLM devolve uma resposta por chamada; a lista guarda o texto de cada pedido."""
    asked, queue = [], list(answers)

    class FakeLLM:
        def with_structured_output(self, schema):
            return self

        def invoke(self, messages):
            asked.append("\n".join(message.content for message in messages))
            return queue.pop(0)

    monkeypatch.setattr(module, "get_llm", FakeLLM)
    return asked


def fake_animation(monkeypatch, seconds, validation=None):
    """A IA escolhe cenas válidas e o HyperFrames grava um vídeo preto e mudo; devolve as chamadas, em ordem."""
    calls = []

    class FakeLLM:
        def with_structured_output(self, schema):
            return self

        def invoke(self, messages):
            count = len(re.findall(r"^\d+: ", messages[1].content, re.MULTILINE))
            layouts = [*(("acumulo", "confusao")[index % 2] for index in range(count - 1)), "dm"]
            return schemas.AnimationPlan(scenes=[scene_choice(index, name) for index, name in enumerate(layouts)])

    def validate(project_dir, snapshots_dir, sample_times, allowed_root, log_path, only_samples):
        calls.append(("validate", sample_times))
        return validation or {"ok": True, "errors": "", "snapshots": []}

    def render(project_dir, output_mp4, allowed_root, log_path, timeout):
        calls.append(("render", timeout))
        assert (Path(project_dir) / "index.html").is_file()
        source = ["-f", "lavfi", "-i", f"color=black:s=1080x1920:r=5:d={seconds}"]
        subprocess.run(["ffmpeg", "-v", "error", "-y", *source, "-preset", "ultrafast", output_mp4], check=True)
        return output_mp4

    monkeypatch.setattr(animation, "get_llm", FakeLLM)
    monkeypatch.setattr(animation, "validate_project_impl", validate)
    monkeypatch.setattr(animation, "render_project_impl", render)
    monkeypatch.setattr(animation, "release_models", lambda: calls.append(("release", None)))
    return calls


def scene_choice(index, layout, **changes):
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


def wait_for(client, job_id, *statuses, seconds=5):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] in statuses:
            return job
        time.sleep(0.01)
    raise AssertionError(f"job parado em {job}")


NAMES = ["um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove"]


def write_week(folder, names=NAMES, extra="", file=WEEK_FILE):
    blocks = [f"{index}) Roteiro {name}\nFala do roteiro {name}.\n" for index, name in enumerate(names, 1)]
    (folder / file).write_text("\n".join(blocks) + extra, encoding="utf-8")


def settle(client):
    """Espera a fila esvaziar, com as novas tentativas automáticas; devolve os jobs, do primeiro ao último."""
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        # A nova tentativa nasce logo depois de a falha aparecer: espera também o fim do job que falhou.
        client.app.state.queue._executor.submit(lambda: None).result(5)
        jobs = client.get("/api/jobs").json()
        if not any(job["status"] in ("queued", "running") for job in jobs):
            return jobs[::-1]
        time.sleep(0.01)
    raise AssertionError("a fila não esvaziou")
