from __future__ import annotations

import ctypes
import gc
import wave
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

from app.agent.tools import whisper
from app.agent.tools.ffmpeg import (
    extract_clean_audio_impl,
    inspect_media_impl,
    validate_safe_path,
)
from app.agent.tools.score import transcribe_score_impl
from app.agent.tools.whisper import transcribe_audio_impl
from app.core.errors import UserError

if TYPE_CHECKING:
    from pocket_tts import TTSModel

TTS_LANGUAGE = "portuguese"
# Com 18 s ou mais de referência, o modelo pulou frases ou não falou o texto.
MIN_SAMPLE, MAX_SAMPLE = 10, 15
PAUSE_SECONDS = 0.25


@lru_cache(maxsize=1)
def _load_model() -> TTSModel:
    # Importados aqui porque o PyTorch é pesado e só a narração precisa dele.
    import torch
    from pocket_tts import TTSModel

    torch.set_num_threads(4)
    return TTSModel.load_model(language=TTS_LANGUAGE)


def return_free_memory() -> None:
    """O PyTorch e o Whisper liberam blocos que o glibc guarda: sem isto, o processo cresce a cada frase."""
    gc.collect()
    ctypes.CDLL("libc.so.6").malloc_trim(0)


def release_models() -> None:
    """Devolve a memória dos modelos de voz e de transcrição; a próxima narração os carrega de novo."""
    _load_model.cache_clear()
    whisper._load_model.cache_clear()
    return_free_memory()


def has_voice(voice_dir: Path) -> bool:
    return all((voice_dir / name).is_file() for name in ("timbre.safetensors", "partitura.json"))


def create_voice_impl(sample_path: str, voice_dir: str, allowed_root: str = ".") -> dict[str, Any]:
    """Grava o perfil de voz: timbre comprimido pelo codec e partitura da fala."""
    duration = inspect_media_impl(sample_path, allowed_root)["duration"]
    if not MIN_SAMPLE <= duration <= MAX_SAMPLE:
        raise UserError(
            f"A gravação tem {duration:.1f} s. Use um trecho de {MIN_SAMPLE} a {MAX_SAMPLE} segundos de fala contínua."
        )
    model = _load_model()
    if not model.has_voice_cloning:
        raise UserError(
            "Clonagem indisponível: aceite os termos em https://huggingface.co/kyutai/pocket-tts "
            "e defina HF_TOKEN no .env."
        )
    from pocket_tts import export_model_state

    profile = validate_safe_path(voice_dir, allowed_root)
    profile.mkdir(parents=True, exist_ok=True)
    wav = extract_clean_audio_impl(
        sample_path, str(profile / "amostra.wav"), allowed_root=allowed_root, sample_rate=model.sample_rate
    )
    transcript = transcribe_audio_impl(wav, str(profile / "transcript.json"), allowed_root=allowed_root)
    score = transcribe_score_impl(
        wav, transcript["transcript_path"], str(profile / "partitura.json"), allowed_root
    )
    export_model_state(model.get_state_for_audio_prompt(Path(wav)), profile / "timbre.safetensors")
    return score


def narrate_impl(text: str, voice_dir: str, output_wav: str, allowed_root: str = ".") -> str:
    """Fala o texto com o timbre do perfil e grava WAV mono de 16 bits."""
    if not text.strip():
        raise ValueError("Roteiro vazio.")
    timbre = validate_safe_path(voice_dir, allowed_root) / "timbre.safetensors"
    dst = validate_safe_path(output_wav, allowed_root)
    model = _load_model()
    audio = model.generate_audio(model.get_state_for_audio_prompt(timbre), text)
    with wave.open(str(dst), "wb") as wav:
        wav.setparams((1, 2, model.sample_rate, 0, "NONE", ""))
        wav.writeframes((audio.clamp(-1, 1) * 32767).short().numpy().astype("<i2").tobytes())
    return str(dst)


def join_takes_impl(
    takes: list[str], output_wav: str, allowed_root: str = "."
) -> tuple[str, list[float], float]:
    """Junta as frases com uma pausa depois de cada uma; devolve o caminho, os inícios e a duração."""
    dst = validate_safe_path(output_wav, allowed_root)
    offsets = []
    with wave.open(str(dst), "wb") as out:
        for take in takes:
            with wave.open(str(validate_safe_path(take, allowed_root))) as wav:
                if not offsets:
                    out.setparams(wav.getparams())
                offsets.append(out.tell() / out.getframerate())
                out.writeframes(wav.readframes(wav.getnframes()))
            out.writeframes(bytes(2 * int(PAUSE_SECONDS * out.getframerate())))
        duration = round(out.tell() / out.getframerate(), 2)
    return str(dst), offsets, duration
