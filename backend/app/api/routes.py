from __future__ import annotations

import json
import os
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi import Path as PathParam
from fastapi.responses import FileResponse

from app.agent.tools.voice import has_voice
from app.api.schemas import JobDetail, NewJob, Voice
from app.services.job_queue import Job, JobQueue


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
    if not has_voice(queue.voice_dir):
        raise HTTPException(409, "Crie antes o perfil de voz com --criar-voz.")
    if not os.getenv("OPENAI_API_KEY"):
        raise HTTPException(409, "Defina OPENAI_API_KEY no .env do servidor.")
    return queue.submit(new_job.url)


@router.get("/jobs")
def list_jobs(queue: Queue) -> list[Job]:
    return queue.list_jobs()


@router.get("/jobs/{job_id}")
def get_job(job: FoundJob, queue: Queue) -> JobDetail:
    script = queue.jobs_dir / job.id / "intermediate" / "roteiro.txt"
    return JobDetail(**job.model_dump(), script=script.read_text(encoding="utf-8") if script.is_file() else None)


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
