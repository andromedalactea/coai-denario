#!/usr/bin/env bash
# Create / refresh the single Denario virtualenv (container or local).
#
# INSTALL_MODE=editable (default): pip install -e this repo + .deps helpers.
# INSTALL_MODE=remote: pip install git+https forks, then still editable-install
# this bind-mounted Denario tree for live development.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DENARIO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
export DENARIO_ROOT
export COAI_ROOT="${COAI_ROOT:-${DENARIO_ROOT}}"

VENV_DIR="${COAI_VENV:-${DENARIO_ROOT}/.venv}"
INSTALL_MODE="${INSTALL_MODE:-editable}"
SKIP_PHOTOCHEM="${SKIP_PHOTOCHEM:-0}"
SKIP_VERIFY="${SKIP_VERIFY:-0}"
PYTHON_BIN="${PYTHON_BIN:-python3}"

OC_GIT="${OC_GIT:-git+https://github.com/andromedalactea/coai-open-coscientist.git@main}"
CMBAGENT_GIT="${CMBAGENT_GIT:-git+https://github.com/andromedalactea/cmbagent.git@main}"
PANDEXO_SPEC="${PANDEXO_SPEC:-pandexo.engine==3.0.0}"
PANDEIA_SPEC="${PANDEIA_SPEC:-pandeia.engine==3.0}"
# Keep 3.0.0 even though GitHub docs now advertise 2026.7: the bind-mounted
# reference tree is pandeia_data-3.0rc3. 2026.7 also needs PSF_DIR (~4 GiB) and
# would break POSEIDON's numpy pin if installed into a second env. One venv only.

DEPS_DIR="${DENARIO_ROOT}/.deps"
CMBAGENT_SRC="${CMBAGENT_SRC:-${DEPS_DIR}/cmbagent}"
OC_SRC="${OC_SRC:-${DEPS_DIR}/coai-open-coscientist}"
POSEIDON_SRC="${POSEIDON_SRC:-${DEPS_DIR}/POSEIDON}"

log() { printf '[bootstrap] %s\n' "$*"; }
die() { printf '[bootstrap] ERROR: %s\n' "$*" >&2; exit 1; }
need_cmd() { command -v "$1" >/dev/null 2>&1 || die "Missing required command: $1"; }

need_cmd "${PYTHON_BIN}"
need_cmd git
need_cmd curl

if ! command -v xelatex >/dev/null 2>&1; then
  die "xelatex is not on PATH. Install texlive-xetex (the runtime Docker image already includes it)."
fi
log "xelatex: $(command -v xelatex)"

git config --global --add safe.directory '*' >/dev/null 2>&1 || true
git config --global --add safe.directory "${DENARIO_ROOT}" >/dev/null 2>&1 || true

"${SCRIPT_DIR}/fetch_deps.sh"

if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
  log "Creating venv at ${VENV_DIR}"
  "${PYTHON_BIN}" -m venv "${VENV_DIR}"
else
  log "Using existing venv at ${VENV_DIR}"
fi

# shellcheck disable=SC1091
source "${VENV_DIR}/bin/activate"
export PATH="${VENV_DIR}/bin:${PATH}"
export PYTHONNOUSERSITE=1

VENV_LIB="${VENV_DIR}/lib"
MULTINEST_LIB="${DENARIO_ROOT}/.local/MultiNest/lib"
NEW_LD="${VENV_LIB}"
if [[ -d "${MULTINEST_LIB}" ]]; then
  NEW_LD="${NEW_LD}:${MULTINEST_LIB}"
fi
if [[ -n "${LD_LIBRARY_PATH:-}" ]]; then
  IFS=':'
  for _p in ${LD_LIBRARY_PATH}; do
    [[ -n "${_p}" ]] || continue
    [[ "${_p}" == "${VENV_LIB}" ]] && continue
    [[ "${_p}" == "${MULTINEST_LIB}" ]] && continue
    NEW_LD="${NEW_LD}:${_p}"
  done
  unset IFS
fi
export LD_LIBRARY_PATH="${NEW_LD}"

log "Upgrading pip tooling"
# Keep setuptools in the pkg_resources range: PandExo still imports pkg_resources.
python -m pip install --upgrade pip wheel "setuptools>=70,<82"

install_editable() {
  local path="$1"
  [[ -d "${path}" ]] || die "Editable path missing: ${path}"
  log "Editable install: ${path}"
  python -m pip install -e "${path}"
}

case "${INSTALL_MODE}" in
  editable)
    [[ -d "${CMBAGENT_SRC}" ]] || die "cmbagent missing: ${CMBAGENT_SRC} (run scripts/fetch_deps.sh)"
    [[ -d "${OC_SRC}" ]] || die "open-coscientist missing: ${OC_SRC} (run scripts/fetch_deps.sh)"

    log "Installing uv for dependency resolution"
    python -m pip install -q "uv>=0.6"

    log "Editable install via uv: cmbagent + open-coscientist + denario"
    if ! uv pip install \
      -e "${CMBAGENT_SRC}" \
      -e "${OC_SRC}" \
      -e "${DENARIO_ROOT}" \
      "openai==2.45.0"
    then
      log "uv single-graph install failed; falling back to staged pip"
      python -m pip install -e "${CMBAGENT_SRC}"
      python -m pip install -e "${OC_SRC}"
      python -m pip install "openai==2.45.0"
      python -m pip install --no-deps -e "${DENARIO_ROOT}"
      python -m pip install \
        "langchain-google-genai" \
        "langchain-anthropic>=0.3.10" \
        "langchain-openai>=0.3.12" \
        "google-cloud-aiplatform" \
        "google-ai-generativelanguage>=0.6.17" \
        "flatbuffers>=24.12.23" \
        "filelock>=3.17.0" \
        "mistralai>=1.12.4,<2" \
        "pymupdf" \
        "pillow" \
        "jsonschema" \
        "futurehouse-client" \
        "json5" \
        "mcp==1.27.1" \
        "python-dotenv" \
        "openai==2.45.0" || true
      python -m pip install "mcp==1.27.1" "openai==2.45.0"
    fi
    python -m pip install -q "mcp==1.27.1" "openai==2.45.0"

    if [[ ! -d "${POSEIDON_SRC}" ]]; then
      die "POSEIDON missing: ${POSEIDON_SRC} (run scripts/fetch_deps.sh)"
    fi
    "${SCRIPT_DIR}/patch_poseidon_shim.sh" "${POSEIDON_SRC}"
    install_editable "${POSEIDON_SRC}"
    ;;
  remote)
    log "Installing uv for dependency resolution"
    python -m pip install -q "uv>=0.6"
    log "Remote install via uv: cmbagent + open-coscientist; denario stays editable"
    uv pip install \
      "${CMBAGENT_GIT}" \
      "${OC_GIT}" \
      "openai==2.45.0" || true
    python -m pip install --no-deps -e "${DENARIO_ROOT}" || python -m pip install -e "${DENARIO_ROOT}" || true
    python -m pip install -q "mcp==1.27.1" "openai==2.45.0"
    if [[ ! -d "${POSEIDON_SRC}/.git" && ! -d "${POSEIDON_SRC}/POSEIDON" ]]; then
      git clone --depth 1 https://github.com/MartianColonist/POSEIDON.git "${POSEIDON_SRC}"
    fi
    "${SCRIPT_DIR}/patch_poseidon_shim.sh" "${POSEIDON_SRC}"
    install_editable "${POSEIDON_SRC}"
    ;;
  *)
    die "Unknown INSTALL_MODE=${INSTALL_MODE} (expected editable|remote)"
    ;;
esac

log "Installing PandExo / Pandeia (${PANDEXO_SPEC}, ${PANDEIA_SPEC})"
python -m pip install "${PANDEIA_SPEC}" "${PANDEXO_SPEC}"
# PandExo/Pandeia may pull numpy 2.x; POSEIDON 1.4 requires numpy<2.
log "Pinning numpy<2 for POSEIDON compatibility"
python -m pip install "numpy>=1.26.4,<2"

if [[ "${SKIP_MULTINEST:-0}" != "1" ]]; then
  log "Building MultiNest into ${DENARIO_ROOT}/.local/MultiNest"
  "${SCRIPT_DIR}/install_multinest.sh" "${DENARIO_ROOT}/.local/MultiNest"
  MULTINEST_LIB="${DENARIO_ROOT}/.local/MultiNest/lib"
  if [[ -d "${MULTINEST_LIB}" ]]; then
    export LD_LIBRARY_PATH="${VENV_LIB}:${MULTINEST_LIB}${LD_LIBRARY_PATH:+:${LD_LIBRARY_PATH}}"
  fi
else
  log "Skipping MultiNest (SKIP_MULTINEST=1)"
fi

if [[ "${SKIP_PHOTOCHEM}" != "1" ]]; then
  log "Installing Photochem into venv (conda-forge transplant)"
  METHOD="${METHOD:-transplant}" \
    SKIP_PHOTOCHEM_SMOKE="${SKIP_PHOTOCHEM_SMOKE:-1}" \
    COAI_ROOT="${DENARIO_ROOT}" \
    "${SCRIPT_DIR}/install_photochem_into_venv.sh" "${VENV_DIR}"
else
  log "Skipping Photochem (SKIP_PHOTOCHEM=1)"
fi

# Science libraries the experiment-engineer agents import (COBRApy, RDKit, Cantera,
# pyinform). PandExo is already installed above; pkg_resources comes from setuptools.
log "Installing agent science extras (cobra, rdkit, cantera, pyinform)"
python -m pip install \
  "setuptools>=70,<82" \
  "cobra" \
  "rdkit" \
  "cantera" \
  "pyinform"
log "Re-pinning numpy<2 after extras (POSEIDON / Photochem)"
python -m pip install "numpy>=1.26.4,<2"

if [[ "${SKIP_VERIFY}" != "1" ]]; then
  log "Verifying imports"
  python - <<'PY'
import importlib

mods = [
    "denario",
    "cmbagent",
    "POSEIDON",
    "poseidon",
    "photochem",
    "pandexo.engine",
    "pandeia.engine",
    "pymultinest",
    "pkg_resources",
    "cobra",
    "rdkit",
    "cantera",
    "pyinform",
]
for candidate in ("open_coscientist", "opencoscientist", "coscientist"):
    try:
        importlib.import_module(candidate)
        mods.append(candidate)
        break
    except ModuleNotFoundError:
        continue
else:
    mods.append("open_coscientist")

failed = []
for name in mods:
    try:
        importlib.import_module(name)
        print(f"  OK  {name}")
    except Exception as exc:
        failed.append((name, exc))
        print(f"  FAIL {name}: {exc}")

if failed:
    raise SystemExit(1)
print("All bootstrap import checks passed.")
PY
  python - <<'PY'
from denario.pandexo_runtime import install_site_pth
path = install_site_pth()
print(f"  PandExo agent hook: {path}")
PY
fi

log "Bootstrap complete: ${VENV_DIR}"
log "LD_LIBRARY_PATH=${LD_LIBRARY_PATH}"
