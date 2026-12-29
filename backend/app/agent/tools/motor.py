from __future__ import annotations

import logging
import math
import os
import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

from app.agent.tools.ffmpeg import validate_safe_path
from app.core.errors import UserError

logger = logging.getLogger("uvicorn.error")

CLIP_SECONDS = 5
POLL_SECONDS = 3
MOTOR_TIMEOUT = 3600  # um minuto de vídeo levou 14 minutos
MAX_POLL_FAILURES = 5
MAX_START_FAILURES = 40  # dois minutos: ao religar o computador, a API pode subir antes do motor
MIN_KEY_LENGTH = 32  # a rota que entrega a narração recusa chaves menores

PROCESSING, COMPLETE, FAILED = 4, 1, -1
# Sem conexão, HTTP inesperado, resposta que não é JSON ou sem os campos do contrato.
BAD_RESPONSE = (httpx.HTTPError, ValueError, KeyError, TypeError)

NO_SCENES = (
    "Não foi possível buscar as cenas no Pexels. Confira a PEXELS_API_KEY ou tente de novo em uma hora."
)


def missing_motor_keys() -> str | None:
    key, pexels = (os.getenv(name, "").strip() for name in ("MOTOR_KEY", "PEXELS_API_KEY"))
    if not key or not pexels:
        return "Defina PEXELS_API_KEY e MOTOR_KEY em backend/.env.motor."
    if len(key) < MIN_KEY_LENGTH:
        return f"A MOTOR_KEY em backend/.env.motor precisa ter {MIN_KEY_LENGTH} caracteres ou mais."
    return None


def motor_client() -> httpx.Client:
    return httpx.Client(
        base_url=os.getenv("MOTOR_URL", "http://motor:8080"),
        headers={"x-api-key": os.getenv("MOTOR_KEY", "")},
        timeout=30,
        trust_env=False,
    )


def _describe(error: Exception) -> str:
    # Sem str(error): a mensagem de um cabeçalho recusado pelo httpx traz a chave.
    status = f" {error.response.status_code}" if isinstance(error, httpx.HTTPStatusError) else ""
    return type(error).__name__ + status


def _unavailable(error: Exception) -> UserError:
    logger.warning("Motor de vídeo sem resposta válida: %s", _describe(error))
    return UserError('O motor de vídeo não respondeu. Confira se o contêiner "motor" está ligado.')


def _data(response: httpx.Response) -> Any:
    response.raise_for_status()
    return response.json()["data"]


def _create_task(client: httpx.Client, job_id: str, script: str, terms: list[str]) -> str:
    body = {
        "video_subject": job_id,
        "video_script": script,
        "video_terms": terms,
        "video_aspect": "9:16",
        "video_source": "pexels",
        "video_clip_duration": CLIP_SECONDS,
        "video_concat_mode": "sequential",
        "match_materials_to_script": True,
        "voice_name": f"chatterbox:{job_id}",
        "bgm_type": "",
        "subtitle_enabled": False,
        "n_threads": 6,  # com o padrão, 2, a junção das cenas leva o dobro do tempo
    }
    try:
        task_id = _data(client.post("/api/v1/videos", json=body))["task_id"]
        # O task_id entra no caminho das próximas chamadas.
        if not re.fullmatch(r"[A-Za-z0-9_-]+", task_id):
            raise ValueError("task_id inválido")
    except BAD_RESPONSE as error:
        raise _unavailable(error) from None
    return task_id


def _poll(
    client: httpx.Client, path: str, is_done: Callable[[dict[str, Any]], bool], max_failures: int
) -> dict[str, Any]:
    """Consulta até `is_done`, tolerando falhas breves. O 404 volta a quem chamou."""
    deadline = time.monotonic() + MOTOR_TIMEOUT
    failures = 0
    while True:
        try:
            data = _data(client.get(path))
            done = is_done(data)
        except BAD_RESPONSE as error:
            if isinstance(error, httpx.HTTPStatusError) and error.response.status_code == 404:
                raise
            failures += 1
            if failures == max_failures:
                raise _unavailable(error) from None
        else:
            failures = 0
            if done:
                return data
        if time.monotonic() > deadline:
            raise UserError("O motor de vídeo passou de 1 hora. Tente de novo.")
        time.sleep(POLL_SECONDS)


def _is_finished(task: dict[str, Any]) -> bool:
    if task["state"] not in (PROCESSING, COMPLETE, FAILED):
        raise ValueError("estado desconhecido")
    return task["state"] != PROCESSING


def _wait(client: httpx.Client, task_id: str) -> dict[str, Any]:
    """Acompanha a tarefa até o fim."""
    try:
        return _poll(client, f"/api/v1/tasks/{task_id}", _is_finished, MAX_POLL_FAILURES)
    except httpx.HTTPStatusError:
        raise UserError("O motor de vídeo foi reiniciado durante a montagem. Tente de novo.") from None


def wait_until_idle() -> None:
    """Espera o motor terminar montagens abandonadas, que não cabem na memória junto com uma narração."""
    with motor_client() as client:
        try:
            # page_size máximo: por padrão, a lista traz só as 10 tarefas mais antigas.
            _poll(
                client,
                "/api/v1/tasks?page_size=1000",
                lambda data: all(map(_is_finished, data["tasks"])),
                MAX_START_FAILURES,
            )
        except httpx.HTTPStatusError as error:
            raise _unavailable(error) from None


def _check(task: dict[str, Any]) -> None:
    if task["state"] == FAILED:
        stage = task.get("failed_stage")
        logger.error("Motor de vídeo falhou na etapa %r: %r", stage, task.get("error"))
        if stage == "audio":
            raise UserError("O motor de vídeo não recebeu a narração. Confira a MOTOR_KEY.")
        if stage == "materials":
            raise UserError(NO_SCENES)
        raise UserError("O motor de vídeo não conseguiu montar as cenas. Tente de novo.")


def _missing_scenes(client: httpx.Client, task: dict[str, Any], task_id: str, terms: list[str]) -> list[int]:
    """Posições dos termos que ficaram sem cena.

    O motor descarta o termo sem vídeo, adianta os seguintes e ainda dá a tarefa como pronta.
    """
    if len(set(terms)) == 1:
        return []
    try:
        response = client.get(f"/api/v1/download/{task_id}/script.json")
        response.raise_for_status()
        found: list[str] = []
        previous = -1
        for source in response.json()["material_sources"]:
            # Quando a posição recua, os termos começam a se repetir para completar a duração.
            if source["keyword_position"] <= previous:
                break
            previous = source["keyword_position"]
            found.append(source["search_term"])
        if not found or not set(found) <= set(terms):
            raise ValueError("cenas sem relação com os termos")
        # O motor para de buscar quando as cenas cobrem o áudio: o termo que não apareceria não faz falta.
        visible = math.ceil(task["audio_duration"] / CLIP_SECONDS)
    except BAD_RESPONSE as error:
        logger.warning("Não foi possível conferir as cenas da tarefa %s: %s", task_id, _describe(error))
        return []

    missing = []
    for index, term in enumerate(terms[:visible]):
        if found and found[0] == term:
            found.pop(0)
        else:
            missing.append(index)
    return missing


def _fill_missing(terms: list[str], missing: list[int]) -> list[str]:
    """Troca cada termo sem cena pelo vizinho mais próximo que teve; no empate, o anterior."""

    def neighbor(index: int) -> str:
        found = [i for i in range(len(terms)) if i not in missing and terms[i] != terms[index]]
        return terms[min(found, key=lambda i: abs(i - index), default=index)]

    return [neighbor(index) if index in missing else term for index, term in enumerate(terms)]


def _download(client: httpx.Client, task_id: str, dst: Path) -> None:
    part = Path(f"{dst}.part")
    try:
        with client.stream("GET", f"/api/v1/download/{task_id}/final-1.mp4") as response:
            response.raise_for_status()
            with part.open("wb") as file:
                for chunk in response.iter_bytes():
                    file.write(chunk)
        os.replace(part, dst)
    except httpx.HTTPError as error:
        raise _unavailable(error) from None
    finally:
        part.unlink(missing_ok=True)


def _delete_task(client: httpx.Client, task_id: str) -> None:
    try:
        client.delete(f"/api/v1/tasks/{task_id}").raise_for_status()
    except httpx.HTTPError as error:
        logger.warning("A tarefa %s não foi apagada do motor de vídeo: %s", task_id, _describe(error))


def create_footage_video_impl(
    job_id: str, script: str, terms: list[str], output_mp4: str, allowed_root: str = "."
) -> str:
    """Monta o vídeo com cenas reais no motor e grava o MP4 no caminho pedido."""
    dst = validate_safe_path(output_mp4, allowed_root)
    with motor_client() as client:
        for _ in range(2):
            task_id = _create_task(client, job_id, script, terms)
            try:
                task = _wait(client, task_id)
                _check(task)
                missing = _missing_scenes(client, task, task_id, terms)
                if not missing:
                    _download(client, task_id, dst)
                    return str(dst)
            finally:
                _delete_task(client, task_id)
            logger.warning("Vídeo %s: sem cena nos trechos %s de %d", job_id, missing, len(terms))
            terms = _fill_missing(terms, missing)
    raise UserError(NO_SCENES)
