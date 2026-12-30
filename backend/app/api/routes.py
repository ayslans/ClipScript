from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi import Path as PathParam
from fastapi.responses import FileResponse

from app.agent.tools.voice import has_voice
from app.api.schemas import JobDetail, NewJob, Voice, Week, WeekChoice
from app.core.errors import UserError
from app.services.auto_week import submit_recorded, week_notice
from app.services.drive_folder import WEEK_SIZE, read_week_file
from app.services.job_queue import Job, JobQueue
from app.services.week_scripts import WeekScript, read_scripts


def get_queue(request: Request) -> JobQueue:
    return request.app.state.queue


Queue = Annotated[JobQueue, Depends(get_queue)]
JobId = Annotated[str, PathParam(pattern=r"^[0-9a-f]{8}$")]

router = APIRouter(prefix="/api")


def find_job(queue: Queue, job_id: JobId) -> Job:
    job = queue.get(job_id)
    if not job:
        raise HTTPException(404, "Vídeo não encontrado.")
    return job


FoundJob = Annotated[Job, Depends(find_job)]


@router.get("/voice")
def get_voice(queue: Queue) -> Voice:
    if not has_voice(queue.voice_dir):
        return Voice(ready=False)
    score = json.loads((queue.voice_dir / "partitura.json").read_text(encoding="utf-8"))
    return Voice(ready=True, notes=score["notes"])


@router.post("/jobs", status_code=202)
def create_job(new_job: NewJob, queue: Queue) -> Job:
    if problem := queue.missing_setup():
        raise HTTPException(409, problem)
    return queue.submit(new_job.url)


def read_week() -> tuple[str, list[WeekScript]]:
    content = read_week_file()
    scripts = read_scripts(content)
    if not scripts:
        raise UserError('Nenhum roteiro encontrado. Comece cada um com uma linha "1) Título".')
    return content, scripts


def required_scripts(scripts: list[WeekScript]) -> int:
    return min(WEEK_SIZE, sum(not script.problem for script in scripts))


@router.get("/week")
def get_week(queue: Queue) -> Week:
    try:
        content, scripts = read_week()
    except UserError as error:
        return Week(problem=str(error))
    notice = week_notice(queue.jobs_dir, content, datetime.now(UTC))
    return Week(scripts=scripts, required=required_scripts(scripts), notice=notice)


@router.post("/week", status_code=202)
def create_week(choice: WeekChoice, queue: Queue) -> list[Job]:
    if problem := queue.missing_setup():
        raise HTTPException(409, problem)
    content, scripts = read_week()
    required = required_scripts(scripts)
    by_key = {script.key: script for script in scripts}
    if not by_key.keys() >= set(choice.keys):
        raise HTTPException(409, "O arquivo mudou. Confira os roteiros de novo.")
    chosen = [by_key[key] for key in dict.fromkeys(choice.keys)]
    if not chosen or len(choice.keys) != len(chosen) or len(chosen) != required or any(s.problem for s in chosen):
        raise HTTPException(422, f"Escolha {required} roteiros diferentes, sem pendências.")
    return submit_recorded(queue, chosen, content, datetime.now(UTC))


@router.get("/jobs")
def list_jobs(queue: Queue) -> list[Job]:
    return queue.list_jobs()


@router.get("/jobs/{job_id}")
def get_job(job: FoundJob, queue: Queue) -> JobDetail:
    def text(path: str) -> str | None:
        file = queue.jobs_dir / job.id / path
        return file.read_text(encoding="utf-8") if file.is_file() else None

    rewritten = text("intermediate/fala.txt")
    return JobDetail(
        **job.model_dump(),
        script=rewritten or text("intermediate/roteiro.txt"),
        rewritten=bool(rewritten),
        credit=text("output/creditos.txt"),
        without_music=text("output/sem_musica.txt") is not None,
    )


@router.get("/jobs/{job_id}/video")
def get_video(job: FoundJob, queue: Queue, download: bool = False) -> FileResponse:
    if job.status != "completed":
        raise HTTPException(404, "O vídeo ainda não está pronto.")
    return FileResponse(
        queue.jobs_dir / job.id / "output" / "output_final.mp4",
        media_type="video/mp4",
        filename=f"clipscript-{job.id}.mp4",
        content_disposition_type="attachment" if download else "inline",
    )


@router.put("/jobs/{job_id}/retry", status_code=202)
def retry_week_video(job: FoundJob, queue: Queue) -> Job:
    if problem := queue.missing_setup():
        raise HTTPException(409, problem)
    return queue.retry_weekly(job)


@router.put("/jobs/{job_id}/folder")
def save_to_folder(job: FoundJob, queue: Queue) -> Job:
    return queue.save_to_folder(job.id)
