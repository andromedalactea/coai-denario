"""Probe the *current* execution environment for agent hardware context.

CUDA is mentioned to planner/engineer agents only when a working NVIDIA
stack is detected here (nvidia-smi + a GPU). Machines without a GPU get
no CUDA text, so agents do not invent GPU code.
"""

from __future__ import annotations

import importlib
import os
import shutil
import subprocess
from dataclasses import dataclass, field


@dataclass
class CudaProbe:
    available: bool
    driver: str = ""
    gpus: list[str] = field(default_factory=list)
    python_gpu_libs: list[str] = field(default_factory=list)

    def hardware_constraints(self) -> str:
        if not self.available:
            return ""
        gpu_line = "; ".join(self.gpus) if self.gpus else "NVIDIA GPU"
        libs = (
            ", ".join(self.python_gpu_libs)
            if self.python_gpu_libs
            else "none installed (numpy/scipy on CPU)"
        )
        return (
            "NVIDIA CUDA is available in this execution environment "
            f"({gpu_line}; driver {self.driver or 'unknown'}). "
            "Use the GPU only when an already-importable library exposes CUDA "
            f"and it clearly speeds the step. GPU Python libraries: {libs}. "
            "Do not pip-install PyTorch, CUDA toolkits, or extra GPU stacks. "
            "If a GPU import fails, continue on CPU. "
            "Do not plan CUDA work when a step is tiny or I/O-bound."
        )

    def engineer_instructions(self) -> str:
        if not self.available:
            return ""
        gpu_bullets = "\n".join(f"- GPU: {g}" for g in self.gpus) or "- GPU: NVIDIA (details unavailable)"
        if self.python_gpu_libs:
            lib_line = (
                "These GPU Python modules imported successfully and may be used "
                f"after a local import check: {', '.join(self.python_gpu_libs)}."
            )
        else:
            lib_line = (
                "No GPU Python framework (PyTorch, CuPy, JAX, numba.cuda) is installed "
                "in this venv. Keep scientific work on numpy/scipy/CPU. Do not pip-install "
                "torch/cuda. You may still call `nvidia-smi` for diagnostics."
            )
        return (
            "\n\n"
            "**COMPUTE RUNTIME (CUDA — only because a GPU was detected here)**\n"
            f"{gpu_bullets}\n"
            f"- Driver: `{self.driver or 'unknown'}`\n"
            f"- {lib_line}\n"
            "- Before writing GPU-specific code, verify the device in-process "
            "(for example `nvidia-smi` succeeds). If it fails, stay on CPU.\n"
            "- Never `pip install` PyTorch, CUDA, or GPU wheels mid-run.\n"
            "- Use CUDA only when it is likely to help (large arrays, many repeated "
            "numeric kernels). Small scripts should stay on CPU.\n"
        )


def _nvidia_smi_csv() -> tuple[str, list[str]] | None:
    vis = (os.environ.get("CUDA_VISIBLE_DEVICES") or "").strip()
    if vis == "-1":
        return None
    smi = shutil.which("nvidia-smi")
    if smi is None:
        return None
    try:
        proc = subprocess.run(
            [
                smi,
                "--query-gpu=name,memory.total,driver_version",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0 or not (proc.stdout or "").strip():
        return None
    driver = ""
    gpus: list[str] = []
    for raw in proc.stdout.strip().splitlines():
        parts = [p.strip() for p in raw.split(",")]
        if len(parts) < 3:
            continue
        name, mem, driver = parts[0], parts[1], parts[2]
        mem_s = f"{mem} MiB" if mem else ""
        gpus.append(f"{name} ({mem_s} VRAM)".replace(" ()", ""))
    if not gpus:
        return None
    return driver, gpus


def _python_gpu_libs() -> list[str]:
    found: list[str] = []
    try:
        torch = importlib.import_module("torch")
        if bool(getattr(torch, "cuda", None) and torch.cuda.is_available()):
            found.append(f"torch {getattr(torch, '__version__', '')} (cuda)")
    except Exception:
        pass
    try:
        cupy = importlib.import_module("cupy")
        found.append(f"cupy {getattr(cupy, '__version__', '')}")
    except Exception:
        pass
    try:
        jax = importlib.import_module("jax")
        if any("gpu" in str(d).lower() or "cuda" in str(d).lower() for d in jax.devices()):
            found.append(f"jax {getattr(jax, '__version__', '')} (gpu)")
    except Exception:
        pass
    try:
        cuda = importlib.import_module("numba.cuda")
        if bool(cuda.is_available()):
            found.append("numba.cuda")
    except Exception:
        pass
    return found


def probe_cuda() -> CudaProbe:
    parsed = _nvidia_smi_csv()
    if parsed is None:
        return CudaProbe(available=False)
    driver, gpus = parsed
    return CudaProbe(
        available=True,
        driver=driver,
        gpus=gpus,
        python_gpu_libs=_python_gpu_libs(),
    )
