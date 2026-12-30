from __future__ import annotations

import json
import logging
import os
import threading
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from app.agent.runner import run_job
from app.agent.tools.voice import has_voice
from app.core.errors import UserError
from app.services.drive_folder import archive_week, save_week_video
from app.services.week_scripts import WeekScript

logger = logging.getLogger("uvicorn.error")


def write_script(job_dir: Path, script: WeekScript) -> Path:
    path = job_dir / "intermediate" / "roteiro.txt"
    path.parent.mkdir(parents=True)
    path.write_text(script.text, encoding="utf-8")
    if script.parts:
        path.with_name("partes.json").write_text(script.parts.model_dump_json(indent=2), encoding="utf-8")
    return path


class FolderCopy(BaseModel):
    saved_at: datetime | None = None
    error: str | None = None


class Job(BaseModel):
    id: str
    url: str | None = None
    # Só nos vídeos da semana: a leva, o número de 0 a 6 e a cópia na pasta do Drive.
    title: str | None = None
    batch: str | None = None
    slot: int | None = None
    folder: FolderCopy | None = None
    # Já é uma nova tentativa: se falhar, espera o usuário.
    retried: bool = False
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
        # Reentrante: também impede que um vídeo antigo seja copiado depois de a pasta ser limpa.
        self.lock = threading.RLock()
        # Um job por vez: cada um usa cerca de 3 GB de memória.
        self._executor = ThreadPoolExecutor(max_workers=1)

    def list_jobs(self) -> list[Job]:
        jobs = [Job.model_validate_json(p.read_text(encoding="utf-8")) for p in self.jobs_dir.glob("*/job.json")]
        return sorted(jobs, key=lambda job: job.created_at, reverse=True)

    def get(self, job_id: str) -> Job | None:
        path = self.jobs_dir / job_id / "job.json"
        return Job.model_validate_json(path.read_text(encoding="utf-8")) if path.is_file() else None

    def submit(self, url: str) -> Job:
        with self.lock:
            # Reenviar um link em andamento não pode gerar outra cobrança.
            for job in self.list_jobs():
                if job.url == url and job.status in ("queued", "running"):
                    return job
            job = Job(id=uuid.uuid4().hex[:8], url=url, created_at=datetime.now(UTC))
            self._save(job)
            self._start(job)
        return job

    def missing_setup(self) -> str | None:
        if not has_voice(self.voice_dir):
            return "Crie antes o perfil de voz com --criar-voz."
        if not os.getenv("OPENAI_API_KEY"):
            return "Defina OPENAI_API_KEY no .env do servidor."
        return None

    def current_week(self) -> dict[int, Job]:
        """O job mais recente de cada número, só da última leva."""
        weekly = [job for job in self.list_jobs() if job.batch]
        return {job.slot: job for job in reversed(weekly) if job.batch == weekly[0].batch}

    def submit_week(self, scripts: list[WeekScript]) -> list[Job]:
        with self.lock:
            if any(job.status in ("queued", "running") for job in self.current_week().values()):
                raise UserError("Os vídeos da semana ainda estão sendo criados.")
            # Um vídeo pronto que não chegou à pasta ficaria fora dela e da semana anterior.
            self.save_pending()
            for job in self.current_week().values():
                if job.folder and job.folder.error and self._video_path(job).is_file():
                    raise UserError(job.folder.error)
            archive_week()
            for old in self.current_week().values():
                if old.folder:
                    self._save(old.model_copy(update={"folder": None}))
            batch, now = uuid.uuid4().hex, datetime.now(UTC)
            jobs = [
                self._create_weekly(script, batch, slot, now + timedelta(microseconds=slot))
                for slot, script in enumerate(scripts)
            ]
            for job in jobs:
                self._start(job)
        return jobs

    def retry_weekly(self, failed: Job) -> Job:
        if not failed.batch:
            raise UserError("Só os vídeos da semana são refeitos assim.")
        with self.lock:
            job = self.current_week().get(failed.slot)
            if not job or job.batch != failed.batch:
                raise UserError("Este vídeo é de uma semana anterior e não pode mais ser refeito.")
            if job.status in ("queued", "running"):
                return job
            if job.status == "completed":
                raise UserError("Este vídeo já está pronto.")
            path = self._script_path(job)
            parts_path = path.with_name("partes.json")
            script = WeekScript(
                key="",
                title=job.title,
                text=path.read_text(encoding="utf-8"),
                parts=json.loads(parts_path.read_text(encoding="utf-8")) if parts_path.is_file() else None,
            )
            again = self._create_weekly(script, job.batch, job.slot, datetime.now(UTC), retried=True)
            self._start(again)
        return again

    def _retry_once(self, failed: Job) -> None:
        """Uma falha passageira não pode deixar a semana incompleta; a segunda espera o usuário."""
        if not failed.batch or failed.retried:
            return
        try:
            self.retry_weekly(failed)
        except UserError as error:
            logger.warning("Job %s ficou sem nova tentativa: %s", failed.id, error)

    def save_to_folder(self, job_id: str) -> Job:
        with self.lock:
            job = next((job for job in self.current_week().values() if job.id == job_id), None)
            if not job or job.status != "completed":
                raise UserError("Só os vídeos prontos da semana atual vão para a pasta.")
            job.folder = self._copy(job)
            self._save(job)
        return job

    def save_pending(self) -> None:
        with self.lock:
            for job in self.current_week().values():
                if job.status == "completed" and not (job.folder and job.folder.saved_at):
                    self.save_to_folder(job.id)

    def resume(self) -> None:
        """Ao subir: quem estava na fila continua; quem estava em criação falha e, se for da semana, tenta mais uma vez."""
        for job in reversed(self.list_jobs()):
            if job.status == "running":
                error = "O servidor foi interrompido. Tente de novo."
                interrupted = job.model_copy(update={"status": "failed", "error": error})
                self._save(interrupted)
                self._retry_once(interrupted)
            elif job.status == "queued":
                self._start(job)
        self.save_pending()

    def shutdown(self, wait: bool = False) -> None:
        self._executor.shutdown(wait=wait, cancel_futures=True)

    def _video_path(self, job: Job) -> Path:
        return self.jobs_dir / job.id / "output" / "output_final.mp4"

    def _script_path(self, job: Job) -> Path:
        return self.jobs_dir / job.id / "intermediate" / "roteiro.txt"

    def _create_weekly(self, script: WeekScript, batch: str, slot: int, created_at: datetime, retried: bool = False) -> Job:
        job = Job(id=uuid.uuid4().hex[:8], title=script.title, batch=batch, slot=slot, created_at=created_at, retried=retried)
        write_script(self.jobs_dir / job.id, script)
        self._save(job)
        return job

    def _start(self, job: Job) -> None:
        self._executor.submit(self._execute, job.model_copy())

    def _copy(self, job: Job) -> FolderCopy:
        try:
            save_week_video(self._video_path(job), job.slot)
        except UserError as error:
            return FolderCopy(error=str(error))
        return FolderCopy(saved_at=datetime.now(UTC))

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
            run_job(self.root, job.id, job.url or str(self._script_path(job)), self.voice_dir, on_step)
        except UserError as error:
            job.status, job.error = "failed", str(error)
        except Exception as error:  # noqa: BLE001 - a fila precisa continuar
            # Sem a mensagem, que pode trazer trechos do roteiro; o detalhe das ferramentas fica no pipeline.log.
            where = "".join(traceback.format_tb(error.__traceback__))
            logger.error("Job %s falhou na etapa %s: %s\n%s", job.id, job.step, type(error).__name__, where)
            job.status, job.error = "failed", "Erro interno. O detalhe está no log do servidor."
        else:
            job.status, job.step = "completed", None
        with self.lock:
            if job.batch and job.status == "completed":
                job.folder = self._copy(job)
            self._save(job)
            if job.status == "failed":
                self._retry_once(job)
        if not (job.folder and job.folder.error):
            self.save_pending()
