from __future__ import annotations

import argparse
import logging
import os
import shutil
import uuid
from pathlib import Path

from app.agent.runner import run_job
from app.agent.tools.download import validate_video_url
from app.agent.tools.voice import create_voice_impl, has_voice
from app.core.config import ROOT
from app.core.errors import UserError
from app.services.drive_folder import TEST_FILE, read_scripts_file, save_video
from app.services.job_queue import JobQueue, write_script
from app.services.week_scripts import read_scripts

TEST_VIDEOS = 3
logger = logging.getLogger(__name__)


def make_test_videos(parser: argparse.ArgumentParser, root: Path) -> None:
    """Um vídeo por vez, fora da fila e do registro da semana; a falha de um não impede os outros."""
    queue = JobQueue(root)
    if problem := queue.missing_setup():
        parser.error(problem)
    if any(job.status in ("queued", "running") for job in queue.list_jobs()):
        parser.error("Há um vídeo em criação. Espere terminar.")
    try:
        scripts = [script for script in read_scripts(read_scripts_file(TEST_FILE)) if not script.problem]
    except UserError as error:
        parser.error(str(error))
    if not scripts:
        parser.error(f"Nenhum roteiro válido no {TEST_FILE}.")
    failures = 0
    for number, script in enumerate(scripts[:TEST_VIDEOS]):
        name, job_id = f"TESTE{number}.mp4", uuid.uuid4().hex[:8]
        try:
            text = write_script(root / "jobs" / job_id, script)
            save_video(Path(run_job(root, job_id, str(text), queue.voice_dir, print)), name)
            print(f"{name} pronto na pasta.")
        except UserError as error:
            failures += 1
            print(f"{name} falhou: {error}")
        except Exception:
            failures += 1
            logger.exception("%s falhou", name)
            print(f"{name} falhou: erro interno, com o detalhe no log.")
    if failures:
        raise SystemExit(1)


def main(argv: list[str] | None = None, root: Path = ROOT) -> None:
    parser = argparse.ArgumentParser(description="Gera um vídeo com motion graphics a partir de uma fala.")
    parser.add_argument("input", nargs="?", help="Vídeo ou áudio de entrada; com --narrar, também um link")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--narrar", action="store_true", help="Usa a entrada como exemplo e narra com a sua voz")
    mode.add_argument("--criar-voz", action="store_true", help="Cria o perfil de voz com a gravação de entrada")
    mode.add_argument("--teste", action="store_true", help=f"Cria até três vídeos com o {TEST_FILE} da pasta do Drive")
    args = parser.parse_args(argv)
    if args.teste:
        make_test_videos(parser, root)
        return
    if not args.input:
        parser.error("informe o arquivo ou o link de entrada")
    source = Path(args.input)
    is_link = args.narrar and "://" in args.input
    if not is_link and not source.is_file():
        parser.error(f"arquivo não encontrado: {source}")

    voice_dir = root / "voices" / "default"
    try:
        if args.criar_voz:
            voice_dir.mkdir(parents=True, exist_ok=True)
            sample = shutil.copy2(source, voice_dir / f"original{source.suffix}")
            score = create_voice_impl(str(sample), str(voice_dir), str(root))
            print(f"Voz criada em {voice_dir} | {len(score['notes'])} palavras, mediana MIDI {score['median_midi']}")
            return
        if args.narrar and not has_voice(voice_dir):
            parser.error("crie antes o perfil de voz: python -m app.cli --criar-voz gravacao.mp3")
        if not os.getenv("OPENAI_API_KEY"):
            parser.error("defina OPENAI_API_KEY no .env")
        link_or_path = validate_video_url(args.input) if is_link else str(source)
        output = run_job(root, uuid.uuid4().hex[:8], link_or_path, voice_dir if args.narrar else None, print)
    except UserError as error:
        parser.error(str(error))
    print(f"Vídeo pronto: {output}")


if __name__ == "__main__":
    main()
