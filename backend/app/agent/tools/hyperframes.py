from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.agent.tools.ffmpeg import validate_safe_path

# Versão fixa: as opções do CLI mudam entre versões.
HYPERFRAMES_PACKAGE = "hyperframes@0.10.80"
ALLOWED_HF_SUBCOMMANDS = {"lint", "check", "snapshot", "render"}


def _resolve_npx() -> str:
    npx_bin = shutil.which("npx")
    if not npx_bin:
        raise OSError("npx não encontrado no PATH. Instale Node.js 22.19+.")
    return npx_bin


def _run_hf(
    subcommand: str,
    args: list[str],
    cwd: Path,
    log_path: Path | None = None,
    timeout: int = 300,
) -> subprocess.CompletedProcess[str]:
    if subcommand not in ALLOWED_HF_SUBCOMMANDS:
        raise ValueError(f"Subcomando HyperFrames não permitido: {subcommand}")

    npx_bin = _resolve_npx()
    cmd = [npx_bin, "--yes", HYPERFRAMES_PACKAGE, subcommand, *args]
    result = subprocess.run(
        cmd,
        check=False,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        shell=False,
        timeout=timeout,
    )

    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as fp:
            fp.write(f"\n$ {' '.join(cmd)} (cwd={cwd})\n")
            fp.write(f"EXIT={result.returncode}\n")
            if result.stdout:
                fp.write("STDOUT:\n" + result.stdout + "\n")
            if result.stderr:
                fp.write("STDERR:\n" + result.stderr + "\n")
    return result


def _error_detail(res: subprocess.CompletedProcess[str]) -> str:
    # O CLI relata os erros no stdout; o stderr traz sobretudo o progresso.
    return (res.stdout.strip() or res.stderr.strip())[-4000:]


def validate_project_impl(
    project_dir: str,
    snapshots_dir: str | None,
    sample_times: list[float],
    allowed_root: str = ".",
    log_path: str | None = None,
    only_samples: bool = False,
) -> dict[str, Any]:
    """Com only_samples, o check olha só sample_times: no meio de uma troca de cena, um texto cobre outro.

    Sem snapshots_dir, confere e não grava imagens.
    """
    cwd = validate_safe_path(project_dir, allowed_root)
    log_file = Path(log_path) if log_path else None

    errors: list[str] = []
    times = ",".join(f"{t:.3f}" for t in sample_times)
    check_args = ["--at", times, "--no-craft", "--no-faces"] if only_samples else []

    for sub, args in (("lint", []), ("check", check_args)):
        res = _run_hf(sub, args, cwd=cwd, log_path=log_file, timeout=120 + 10 * len(args and sample_times))
        if res.returncode != 0:
            errors.append(f"[{sub}] {_error_detail(res)}")

    if errors:
        return {"ok": False, "errors": "\n".join(errors), "snapshots": []}
    if not snapshots_dir:
        return {"ok": True, "errors": "", "snapshots": []}

    snap_dir = validate_safe_path(snapshots_dir, allowed_root)
    snap_dir.mkdir(parents=True, exist_ok=True)
    # --output é um diretório, que o CLI limpa a cada execução.
    res = _run_hf(
        "snapshot",
        ["--at", times, "--no-end", "--output", str(snap_dir)],
        cwd=cwd,
        log_path=log_file,
        timeout=300,
    )
    if res.returncode != 0:
        return {"ok": False, "errors": f"[snapshot] {_error_detail(res)}", "snapshots": []}

    snapshots = sorted(str(p) for p in snap_dir.glob("frame-*.png"))
    if not snapshots:
        raise RuntimeError(f"HyperFrames não gerou snapshots em {snap_dir}")
    return {"ok": True, "errors": "", "snapshots": snapshots}


def render_project_impl(
    project_dir: str,
    output_mp4: str,
    allowed_root: str = ".",
    log_path: str | None = None,
    timeout: int = 900,
) -> str:
    cwd = validate_safe_path(project_dir, allowed_root)
    out = validate_safe_path(output_mp4, allowed_root)
    out.parent.mkdir(parents=True, exist_ok=True)

    res = _run_hf(
        "render",
        ["--output", str(out)],
        cwd=cwd,
        log_path=Path(log_path) if log_path else None,
        timeout=timeout,
    )
    if res.returncode != 0:
        raise RuntimeError(f"Erro na renderização HyperFrames: {_error_detail(res)}")
    return str(out)


class ValidateHFInput(BaseModel):
    project_dir: str = Field(description="Diretório do projeto HyperFrames.")
    snapshots_dir: str = Field(description="Diretório onde os snapshots serão salvos.")
    sample_times: list[float] = Field(
        min_length=1, description="Instantes a capturar, em segundos."
    )
    allowed_root: str = Field(default=".", description="Diretório raiz permitido.")
    log_path: str | None = Field(default=None, description="Arquivo de log opcional.")


class RenderHFInput(BaseModel):
    project_dir: str = Field(description="Diretório do projeto HyperFrames validado.")
    output_mp4: str = Field(description="Caminho do MP4 de saída.")
    allowed_root: str = Field(default=".", description="Diretório raiz permitido.")
    log_path: str | None = Field(default=None, description="Arquivo de log opcional.")


@tool("hyperframes_validate", args_schema=ValidateHFInput)
def hyperframes_validate(
    project_dir: str,
    snapshots_dir: str,
    sample_times: list[float],
    allowed_root: str = ".",
    log_path: str | None = None,
) -> dict[str, Any]:
    """Executa lint, check e snapshot no projeto HyperFrames."""
    return validate_project_impl(
        project_dir=project_dir,
        snapshots_dir=snapshots_dir,
        sample_times=sample_times,
        allowed_root=allowed_root,
        log_path=log_path,
    )


@tool("hyperframes_render", args_schema=RenderHFInput)
def hyperframes_render(
    project_dir: str,
    output_mp4: str,
    allowed_root: str = ".",
    log_path: str | None = None,
) -> dict[str, str]:
    """Renderiza o projeto HyperFrames validado para MP4."""
    mp4 = render_project_impl(
        project_dir=project_dir,
        output_mp4=output_mp4,
        allowed_root=allowed_root,
        log_path=log_path,
    )
    return {"output_mp4": mp4}