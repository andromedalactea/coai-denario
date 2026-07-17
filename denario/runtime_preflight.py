"""POSEIDON / PandExo runtime preflight for Denario open-coscientist runs.

Mirrors the successful best-run pattern from root ``main.py`` / ``1780530773``:
validate env vars and critical input files before a long experiment starts.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import dotenv_values


def _prepend_env_path(var_name: str, value: str) -> None:
    current = os.environ.get(var_name, "")
    parts = [p for p in current.split(os.pathsep) if p]
    if value in parts:
        return
    os.environ[var_name] = value if not current else value + os.pathsep + current


def _find_poseidon_root(start: Path | None = None) -> Path | None:
    start = (start or Path.cwd()).resolve()
    candidates = [
        start / "POSEIDON",
        start.parent / "POSEIDON",
        Path("/home/andromedalactea/universityDevelops/thesis/coai/POSEIDON"),
    ]
    for parent in [start, *start.parents]:
        candidates.append(parent / "POSEIDON")
    for c in candidates:
        if c.is_dir():
            return c
    return None


def configure_poseidon_runtime(repo_root: Path | None = None) -> dict[str, dict[str, str]]:
    """Ensure POSEIDON runtime env vars are exported for child processes."""
    resolved: dict[str, dict[str, str]] = {}
    root = Path(repo_root) if repo_root else Path(
        "/home/andromedalactea/universityDevelops/thesis/coai"
    )
    multinest_lib = root / "coai-denario" / ".local" / "MultiNest" / "lib"
    if multinest_lib.is_dir():
        _prepend_env_path("LD_LIBRARY_PATH", str(multinest_lib))
    resolved["LD_LIBRARY_PATH"] = {
        "value": os.environ.get("LD_LIBRARY_PATH", ""),
        "source": "runtime_prepend",
    }

    poseidon_root = _find_poseidon_root(root)
    poseidon_env = (poseidon_root / ".env") if poseidon_root else None
    poseidon_env_values = (
        dotenv_values(str(poseidon_env)) if poseidon_env and poseidon_env.exists() else {}
    )
    for key in (
        "POSEIDON_input_data",
        "PYSYN_CDBS",
        "pandeia_refdata",
        "PANDEXO_PYSYN_CDBS",
    ):
        existing = (os.environ.get(key) or "").strip()
        file_val = str(poseidon_env_values.get(key) or "").strip()
        if existing:
            # Normalize trailing slash for POSEIDON aerosol path concatenation.
            if key == "POSEIDON_input_data" and not existing.endswith(("/", "\\")):
                existing = existing + "/"
                os.environ[key] = existing
            resolved[key] = {"value": existing, "source": "shell_or_process_env"}
        elif file_val:
            if key == "POSEIDON_input_data" and not file_val.endswith(("/", "\\")):
                file_val = file_val + "/"
            os.environ[key] = file_val
            resolved[key] = {
                "value": file_val,
                "source": str(poseidon_env) if poseidon_env else "poseidon_env",
            }
        else:
            resolved[key] = {"value": "", "source": "unset"}
    return resolved


def validate_poseidon_runtime() -> list[str]:
    errors: list[str] = []
    poseidon_input_data = (os.environ.get("POSEIDON_input_data") or "").strip()
    pysyn_cdbs = (os.environ.get("PYSYN_CDBS") or "").strip()

    if not poseidon_input_data:
        errors.append("POSEIDON_input_data is not set.")
    else:
        opacity_dir = Path(poseidon_input_data) / "opacity"
        for name in ("Opacity_database_v1.3.hdf5", "Opacity_database_cia.hdf5"):
            path = opacity_dir / name
            if not path.is_file():
                errors.append(f"Missing required opacity file: {path}")

    if not pysyn_cdbs:
        errors.append("PYSYN_CDBS is not set.")
    elif not Path(pysyn_cdbs).is_dir():
        errors.append(f"PYSYN_CDBS is not a valid directory: {pysyn_cdbs}")
    return errors


def validate_pandexo_runtime() -> list[str]:
    errors: list[str] = []
    pandeia_refdata = (os.environ.get("pandeia_refdata") or "").strip()
    pandexo_pysyn = (os.environ.get("PANDEXO_PYSYN_CDBS") or "").strip()

    if not pandeia_refdata:
        errors.append("pandeia_refdata is not set.")
    else:
        refdata_dir = Path(pandeia_refdata)
        if not refdata_dir.is_dir():
            errors.append(f"pandeia_refdata is not a valid directory: {pandeia_refdata}")
        elif not (refdata_dir / "VERSION_PSF").is_file():
            errors.append(
                f"Missing VERSION_PSF under pandeia_refdata: {refdata_dir / 'VERSION_PSF'}"
            )

    if not pandexo_pysyn:
        errors.append("PANDEXO_PYSYN_CDBS is not set.")
    elif not Path(pandexo_pysyn).is_dir():
        errors.append(f"PANDEXO_PYSYN_CDBS is not a valid directory: {pandexo_pysyn}")
    else:
        trds = Path(pandexo_pysyn)
        for subdir in ("grid", "comp", "mtab"):
            if not (trds / subdir).is_dir():
                errors.append(f"Missing PandExo synphot subdir: {trds / subdir}")
    return errors


def run_framework_preflight(
    *,
    repo_root: Path | None = None,
    fail_hard_on_poseidon: bool = True,
) -> None:
    """Configure + validate POSEIDON/PandExo. Raises SystemExit on hard POSEIDON fail."""
    resolved = configure_poseidon_runtime(repo_root)
    print("[log] POSEIDON runtime configured:")
    for key in ("POSEIDON_input_data", "PYSYN_CDBS", "pandeia_refdata", "PANDEXO_PYSYN_CDBS"):
        info = resolved.get(key, {"value": "", "source": "unset"})
        print(f"[log]  {key}={info['value']} (source={info['source']})")

    poseidon_errors = validate_poseidon_runtime()
    if poseidon_errors:
        print("[error] stage=poseidon_preflight msg=POSEIDON runtime preflight failed:")
        for err in poseidon_errors:
            print(f"[error] stage=poseidon_preflight msg={err}")
            try:
                from cmbagent.utils.error_log import log_run_event

                log_run_event("poseidon_preflight", err, level="error")
            except Exception:
                pass
        if fail_hard_on_poseidon:
            raise SystemExit(1)
    else:
        print("[log] POSEIDON runtime preflight passed.")

    pandexo_errors = validate_pandexo_runtime()
    if pandexo_errors:
        print("[warn] stage=pandexo_preflight msg=PandExo preflight failed (POSEIDON can still proceed):")
        for err in pandexo_errors:
            print(f"[warn] stage=pandexo_preflight msg={err}")
            try:
                from cmbagent.utils.error_log import log_run_event

                log_run_event("pandexo_preflight", err, level="warn")
            except Exception:
                pass
    else:
        print("[log] PandExo runtime preflight passed.")
