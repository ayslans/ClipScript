from __future__ import annotations

from typing import Any, Literal, TypedDict


class PipelineState(TypedDict):
    job_id: str
    root_dir: str
    job_dir: str
    input_path: str
    music_path: str | None
    voice_dir: str | None
    design_md_path: str
    scenes_dir: str
    log_path: str
    metadata: dict[str, Any]
    audio_clean_path: str
    transcript_path: str
    script_path: str
    voice_path: str
    mood: str
    animation_path: str
    storyboard_path: str
    footage_terms: list[str]
    attempt: int
    max_attempts: int
    validation_passed: bool
    validation_errors: str
    snapshot_paths: list[str]
    output_video_path: str
    status: Literal["running", "completed", "failed"]
    error_message: str
