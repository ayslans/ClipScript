from __future__ import annotations

from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel

from app.agent.tools.download import validate_video_url
from app.services.job_queue import Job


class NewJob(BaseModel):
    url: Annotated[str, AfterValidator(validate_video_url)]


class JobDetail(Job):
    script: str | None = None


class Voice(BaseModel):
    ready: bool
    notes: list[dict[str, Any]] = []
