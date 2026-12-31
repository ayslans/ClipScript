from __future__ import annotations

from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel

from app.agent.tools.download import validate_video_url
from app.services.job_queue import Job
from app.services.week_scripts import WeekScript


class NewJob(BaseModel):
    url: Annotated[str, AfterValidator(validate_video_url)]


class JobDetail(Job):
    script: str | None = None
    # Verdadeiro quando a IA transformou uma orientação de produção em fala.
    rewritten: bool = False
    # Texto que a publicação do vídeo precisa trazer.
    credit: str | None = None
    without_music: bool = False


class Voice(BaseModel):
    ready: bool
    notes: list[dict[str, Any]] = []


class Week(BaseModel):
    scripts: list[WeekScript] = []
    required: int = 0
    problem: str | None = None
    notice: str | None = None


class WeekChoice(BaseModel):
    keys: list[str]
