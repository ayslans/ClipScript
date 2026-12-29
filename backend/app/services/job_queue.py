from __future__ import annotations

import logging
import os
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from app.agent.runner import run_job
from app.core.errors import UserError

logger = logging.getLogger("uvicorn.error")


class Job(BaseModel):
    id: str
    url: str
    status: Literal["queued", "running", "completed", "failed"] = "queued"
    step: str | None = None
    error: str | None = None
    created_at: datetime


class JobQueue:
    """Fila de um job por vez, com o estado de cada um em job.json."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.jobs_dir = root / "jobs"
        self.voice_dir = root / "voices" / "default"
        self._lock = threading.Lock()
        # Um job por vez: cada um usa cerca de 3 GB de memória.
        self._executor = ThreadPoolExecutor(max_workers=1)

    def list_jobs(self) -> list[Job]:
        jobs = [Job.model_validate_json(p.read_text(encoding="utf-8")) for p in self.jobs_dir.glob("*/job.json")]
        return sorted(jobs, key=lambda job: job.created_at, reverse=True)

    def get(self, job_id: str) -> Job | None:
        path = self.jobs_dir / job_id / "job.json"
        return Job.model_validate_json(path.read_text(encoding="utf-8")) if path.is_file() else None

    def submit(self, url: str) -> Job:
        with self._lock:
            # Reenviar um link em andamento não pode gerar outra cobrança.
            for job in self.list_jobs():
                if job.url == url and job.status in ("queued", "running"):
                    return job
            job = Job(id=uuid.uuid4().hex[:8], url=url, created_at=datetime.now(UTC))
            self._save(job)
        self._executor.submit(self._execute, job.model_copy())
        return job

    def fail_interrupted(self) -> None:
        for job in self.list_jobs():
            if job.status in ("queued", "running"):
                error = "O servidor foi interrompido. Tente de novo."
                self._save(job.model_copy(update={"status": "failed", "error": error}))

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)

    def _save(self, job: Job) -> None:
        path = self.jobs_dir / job.id / "job.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        # A troca atômica impede que uma consulta leia o arquivo pela metade.
        partial = path.with_suffix(".tmp")
        partial.write_text(job.model_dump_json(indent=2), encoding="utf-8")
        os.replace(partial, path)

    def _execute(self, job: Job) -> None:
        def on_step(step: str) -> None:
            job.step = step
            self._save(job)

        job.status = "running"
        self._save(job)
        try:
            run_job(self.root, job.id, job.url, self.voice_dir, on_step)
        except UserError as error:
            job.status, job.error = "failed", str(error)
        except Exception:
            logger.exception("Job %s falhou na etapa %s", job.id, job.step)
            job.status, job.error = "failed", "Erro interno. O detalhe está no log do servidor."
        else:
            job.status, job.step = "completed", None
        self._save(job)
