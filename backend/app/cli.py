from __future__ import annotations

import argparse
import os
import shutil
import uuid
from pathlib import Path

from app.agent.runner import run_job
from app.agent.tools.download import validate_video_url
from app.agent.tools.motor import missing_motor_keys
from app.agent.tools.voice import create_voice_impl, has_voice
from app.core.config import ROOT
from app.core.errors import UserError


def main(argv: list[str] | None = None, root: Path = ROOT) -> None:
    parser = argparse.ArgumentParser(description="Gera um vídeo com motion graphics a partir de uma fala.")
    parser.add_argument("input", help="Vídeo ou áudio de entrada; com --narrar, também um link")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--narrar", action="store_true", help="Usa a entrada como exemplo e narra com a sua voz")
    mode.add_argument("--criar-voz", action="store_true", help="Cria o perfil de voz com a gravação de entrada")
    args = parser.parse_args(argv)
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
        if args.narrar and (problem := missing_motor_keys()):
            parser.error(problem)
        output = run_job(root, uuid.uuid4().hex[:8], link_or_path, voice_dir if args.narrar else None, print)
    except UserError as error:
        parser.error(str(error))
    print(f"Vídeo pronto: {output}")


if __name__ == "__main__":
    main()
