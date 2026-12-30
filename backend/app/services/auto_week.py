"""Produção automática: vigia o arquivo semanal e cria os vídeos uma vez por semana."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.core.errors import UserError
from app.services.drive_folder import WEEK_SIZE, read_week_file
from app.services.job_queue import Job, JobQueue
from app.services.week_scripts import WeekScript, read_scripts

logger = logging.getLogger("uvicorn.error")

INTERVAL = 600  # segundos
BRAZIL = timezone(timedelta(hours=-3))


def is_enabled() -> bool:
    return os.getenv("PRODUCAO_AUTOMATICA", "").strip() == "1"


def _week(now: datetime) -> str:
    year, week, _ = now.astimezone(BRAZIL).isocalendar()
    return f"{year}-W{week:02}"


def _digest(content: str) -> str:
    return hashlib.sha256(content.encode()).hexdigest()


def _record_path(jobs_dir: Path) -> Path:
    return jobs_dir / "semana.json"


def _last_week(jobs_dir: Path) -> dict[str, Any]:
    path = _record_path(jobs_dir)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"week": "", "digest": ""}


def _was_used(last: dict[str, Any], content: str) -> bool:
    return _digest(content) in (last["digest"], *last.get("used", []))


def _write_record(jobs_dir: Path, record: str) -> None:
    path = _record_path(jobs_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".tmp")
    partial.write_text(record, encoding="utf-8")
    os.replace(partial, path)


def record_week(jobs_dir: Path, content: str, now: datetime) -> None:
    last, digest = _last_week(jobs_dir), _digest(content)
    used = sorted({*last.get("used", []), last["digest"], digest} - {""})
    _write_record(jobs_dir, json.dumps({"week": _week(now), "digest": digest, "used": used}))


def submit_recorded(queue: JobQueue, scripts: list[WeekScript], content: str, now: datetime) -> list[Job]:
    """O registro vem antes dos jobs: uma queda no meio nunca cobra duas vezes."""
    path = _record_path(queue.jobs_dir)
    with queue.lock:
        before = path.read_text(encoding="utf-8") if path.is_file() else None
        record_week(queue.jobs_dir, content, now)
        try:
            return queue.submit_week(scripts)
        except UserError:
            path.unlink() if before is None else _write_record(queue.jobs_dir, before)
            raise


def week_notice(jobs_dir: Path, content: str, now: datetime) -> str | None:
    if not is_enabled():
        return None
    last = _last_week(jobs_dir)
    if _was_used(last, content):
        return None
    if last["week"] == _week(now):
        return (
            "O arquivo mudou depois da produção desta semana. "
            "Para gerar de novo, escolha os roteiros abaixo."
        )
    return "Produção automática ligada: os sete primeiros roteiros válidos serão usados em até 20 minutos."


class AutoWeek:
    def __init__(self, queue: JobQueue) -> None:
        self._queue = queue
        self._seen = ""
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="auto-week", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def tick(self, now: datetime) -> None:
        try:
            self._queue.save_pending()
            self._produce(now)
        except UserError as error:
            logger.warning("Produção automática aguardando: %s", error)
        except Exception as error:  # noqa: BLE001 - a vigia precisa continuar viva
            # Só o tipo: a mensagem poderia trazer um trecho do roteiro.
            logger.error("Produção automática falhou: %s", type(error).__name__)

    def _run(self) -> None:
        while not self._stop.is_set():
            self.tick(datetime.now(UTC))
            self._stop.wait(INTERVAL)

    def _produce(self, now: datetime) -> None:
        content = read_week_file()
        digest = _digest(content)
        # Duas leituras iguais: o Google Drive pode ainda estar trazendo o arquivo.
        is_stable, self._seen = digest == self._seen, digest
        if not is_stable:
            return
        # Com a trava, a página não cria outra leva entre a consulta ao registro e a gravação dele.
        with self._queue.lock:
            last = _last_week(self._queue.jobs_dir)
            if _was_used(last, content) or last["week"] == _week(now):
                return
            if problem := self._queue.missing_setup():
                raise UserError(problem)
            scripts = [script for script in read_scripts(content) if not script.problem][:WEEK_SIZE]
            if scripts:
                submit_recorded(self._queue, scripts, content, now)
                logger.info("Produção automática: %d vídeos na fila.", len(scripts))
