#!/usr/bin/env bash
# Idempotent POSEIDON lowercase import shim.
#
# Upstream package name is case-sensitive ``POSEIDON``. Agents often probe with
# ``import poseidon``; without this shim they treat that as "not installed".
#
# Usage:
#   ./scripts/patch_poseidon_shim.sh [/path/to/POSEIDON]
set -euo pipefail

COAI_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
POSEIDON_ROOT="${1:-${COAI_ROOT}/.deps/POSEIDON}"
if [[ ! -d "${POSEIDON_ROOT}" && -d "${COAI_ROOT}/../POSEIDON" ]]; then
  POSEIDON_ROOT="${COAI_ROOT}/../POSEIDON"
fi

if [[ ! -d "${POSEIDON_ROOT}" ]]; then
  echo "[poseidon-shim] ERROR: POSEIDON root not found: ${POSEIDON_ROOT}" >&2
  exit 1
fi

SHIM_DIR="${POSEIDON_ROOT}/poseidon"
mkdir -p "${SHIM_DIR}"

cat > "${SHIM_DIR}/__init__.py" <<'PY'
"""Lowercase import alias for the POSEIDON package.

The installed distribution exposes the case-sensitive top-level name ``POSEIDON``.
COAI agents frequently probe availability with ``import poseidon`` (lowercase) and
then incorrectly treat ``ModuleNotFoundError: No module named 'poseidon'`` as
"POSEIDON is not installed", which triggers an unauthorized framework fallback.

This shim makes ``import poseidon`` and ``from poseidon.core import ...`` succeed
by forwarding to the real ``POSEIDON`` package sources.
"""

from __future__ import annotations

from pathlib import Path

# This file lives at <repo>/poseidon/__init__.py.
# The real installable package sources live at <repo>/POSEIDON/.
_REAL_PKG_DIR = Path(__file__).resolve().parent.parent / "POSEIDON"

__version__ = "1.4.0"
__all__: list[str] = []
__path__ = [str(_REAL_PKG_DIR)]  # type: ignore[name-defined]


def __getattr__(name: str):
    # Lazy-load attributes/submodules from the real package on demand.
    import importlib

    try:
        return importlib.import_module(f"POSEIDON.{name}")
    except ModuleNotFoundError:
        real = importlib.import_module("POSEIDON")
        return getattr(real, name)
PY

SETUP_PY="${POSEIDON_ROOT}/setup.py"
if [[ -f "${SETUP_PY}" ]]; then
  if grep -q 'packages=\["POSEIDON", "poseidon"\]' "${SETUP_PY}"; then
    echo "[poseidon-shim] setup.py already lists poseidon package"
  elif grep -q 'packages=\["POSEIDON"\]' "${SETUP_PY}"; then
    # Portable in-place edit without requiring GNU sed exclusively.
    python3 - "${SETUP_PY}" <<'PY'
import pathlib
import sys

path = pathlib.Path(sys.argv[1])
text = path.read_text()
old = 'packages=["POSEIDON"],'
new = (
    '    # ``poseidon`` is a lowercase alias so agent probes like ``import poseidon``\n'
    '    # succeed; the real API lives under ``POSEIDON`` (case-sensitive).\n'
    '    packages=["POSEIDON", "poseidon"],'
)
if old not in text:
    raise SystemExit(f"[poseidon-shim] unexpected setup.py packages line in {path}")
path.write_text(text.replace(old, new, 1))
print("[poseidon-shim] patched setup.py packages list")
PY
  else:
    echo "[poseidon-shim] WARNING: could not find packages=[\"POSEIDON\"] in setup.py; shim file written anyway" >&2
  fi
else
  echo "[poseidon-shim] WARNING: no setup.py at ${SETUP_PY}" >&2
fi

echo "[poseidon-shim] OK: ${SHIM_DIR}/__init__.py"
