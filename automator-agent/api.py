from __future__ import annotations

import json
import logging
import os
import threading
import uuid
from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, Literal

from agent_graph import ROOT, has_voice, run_job
from fastapi import FastAPI, HTTPException
from fastapi import Path as PathParam
from fastapi.responses import FileResponse
from pydantic import AfterValidator, BaseModel
from scripts.download_tools import validate_video_url
from scripts.errors import UserError
from starlette.middleware.trustedhost import TrustedHostMiddleware

logger = logging.getLogger("uvicorn.error")

JobId = Annotated[str, PathParam(pattern=r"^[0-9a-f]{8}$")]


class NewJob(BaseModel):
    url: Annotated[str, AfterValidator(validate_video_url)]


class Job(BaseModel):
    id: str
    url: str
    status: Literal["queued", "running", "completed", "failed"] = "queued"
    step: str | None = None
    error: str | None = None
    created_at: datetime


class JobDetail(Job):
    script: str | None = None


class Voice(BaseModel):
    ready: bool
    notes: list[dict[str, Any]] = []


def create_app(root: Path = ROOT) -> FastAPI:
    jobs_dir = root / "jobs"
    voice_dir = root / "voices" / "default"
    lock = threading.Lock()
    # Um job por vez: cada um usa cerca de 3 GB de memória.
    executor = ThreadPoolExecutor(max_workers=1)

    def save(job: Job) -> None:
        path = jobs_dir / job.id / "job.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        # A troca atômica impede que uma consulta leia o arquivo pela metade.
        partial = path.with_suffix(".tmp")
        partial.write_text(job.model_dump_json(indent=2), encoding="utf-8")
        os.replace(partial, path)

    def load_all() -> list[Job]:
        jobs = [Job.model_validate_json(p.read_text(encoding="utf-8")) for p in jobs_dir.glob("*/job.json")]
        return sorted(jobs, key=lambda job: job.created_at, reverse=True)

    def load(job_id: str) -> Job:
        path = jobs_dir / job_id / "job.json"
        if not path.is_file():
            raise HTTPException(404, "Vídeo não encontrado.")
        return Job.model_validate_json(path.read_text(encoding="utf-8"))

    def execute(job: Job) -> None:
        def on_step(step: str) -> None:
            job.step = step
            save(job)

        job.status = "running"
        save(job)
        try:
            run_job(root, job.id, job.url, voice_dir, on_step)
        except UserError as error:
            job.status, job.error = "failed", str(error)
        except Exception:
            logger.exception("Job %s falhou na etapa %s", job.id, job.step)
            job.status, job.error = "failed", "Erro interno. O detalhe está no log do servidor."
        else:
            job.status, job.step = "completed", None
        save(job)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        for job in load_all():
            if job.status in ("queued", "running"):
                save(job.model_copy(update={"status": "failed", "error": "O servidor foi interrompido. Tente de novo."}))
        yield
        executor.shutdown(wait=False, cancel_futures=True)

    app = FastAPI(title="ClipScript", lifespan=lifespan)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "api"])

    @app.get("/api/voice")
    def get_voice() -> Voice:
        if not has_voice(voice_dir):
            return Voice(ready=False)
        score = json.loads((voice_dir / "partitura.json").read_text(encoding="utf-8"))
        return Voice(ready=True, notes=score["notes"])

    @app.post("/api/jobs", status_code=202)
    def create_job(new_job: NewJob) -> Job:
        if not has_voice(voice_dir):
            raise HTTPException(409, "Crie antes o perfil de voz com --criar-voz.")
        if not os.getenv("OPENAI_API_KEY"):
            raise HTTPException(409, "Defina OPENAI_API_KEY no .env do servidor.")
        with lock:
            # Reenviar um link em andamento não pode gerar outra cobrança.
            for job in load_all():
                if job.url == new_job.url and job.status in ("queued", "running"):
                    return job
            job = Job(id=uuid.uuid4().hex[:8], url=new_job.url, created_at=datetime.now(UTC))
            save(job)
        executor.submit(execute, job.model_copy())
        return job

    @app.get("/api/jobs")
    def list_jobs() -> list[Job]:
        return load_all()

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: JobId) -> JobDetail:
        job = load(job_id)
        script = jobs_dir / job_id / "intermediate" / "roteiro.txt"
        return JobDetail(**job.model_dump(), script=script.read_text(encoding="utf-8") if script.is_file() else None)

    @app.get("/api/jobs/{job_id}/video")
    def get_video(job_id: JobId, download: bool = False) -> FileResponse:
        if load(job_id).status != "completed":
            raise HTTPException(404, "O vídeo ainda não está pronto.")
        return FileResponse(
            jobs_dir / job_id / "output" / "output_final.mp4",
            media_type="video/mp4",
            filename=f"clipscript-{job_id}.mp4",
            content_disposition_type="attachment" if download else "inline",
        )

    return app


app = create_app()
