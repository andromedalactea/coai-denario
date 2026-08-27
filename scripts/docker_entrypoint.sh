#!/usr/bin/env bash
# Container entrypoint: load env, ensure venv + LD_LIBRARY_PATH, then exec CMD.
#
# Special command:
#   bootstrap   -> runs scripts/bootstrap_venv.sh then exits
set -euo pipefail

DENARIO_ROOT="${DENARIO_ROOT:-${COAI_ROOT:-/workspace}}"
COAI_ROOT="${COAI_ROOT:-${DENARIO_ROOT}}"
cd "${DENARIO_ROOT}"

if command -v git >/dev/null 2>&1; then
  git config --global --add safe.directory '*' >/dev/null 2>&1 || true
fi

_load_env_fill_missing() {
  local env_file="$1"
  [[ -f "${env_file}" ]] || return 0
  while IFS= read -r line || [[ -n "${line}" ]]; do
    [[ -z "${line}" || "${line}" =~ ^[[:space:]]*# ]] && continue
    [[ "${line}" == *=* ]] || continue
    local key="${line%%=*}"
    local val="${line#*=}"
    key="${key%"${key##*[![:space:]]}"}"
    key="${key#"${key%%[![:space:]]*}"}"
    [[ -n "${key}" ]] || continue
    if [[ -z "${!key+x}" || -z "${!key}" ]]; then
      export "${key}=${val}"
    fi
  done < "${env_file}"
}

_load_env_fill_missing "${DENARIO_ROOT}/.env"
_load_env_fill_missing "${DENARIO_ROOT}/.deps/POSEIDON/.env"

VENV_DIR="${COAI_VENV:-${DENARIO_ROOT}/.venv}"
VENV_LIB="${VENV_DIR}/lib"
MULTINEST_LIB="${DENARIO_ROOT}/.local/MultiNest/lib"

ensure_ld_library_path() {
  local new_ld=""
  if [[ -d "${VENV_LIB}" ]]; then
    new_ld="${VENV_LIB}"
  fi
  if [[ -d "${MULTINEST_LIB}" ]]; then
    if [[ -n "${new_ld}" ]]; then
      new_ld="${new_ld}:${MULTINEST_LIB}"
    else
      new_ld="${MULTINEST_LIB}"
    fi
  fi
  if [[ -n "${LD_LIBRARY_PATH:-}" ]]; then
    local old="${LD_LIBRARY_PATH}"
    IFS=':'
    for _p in ${old}; do
      [[ -n "${_p}" ]] || continue
      [[ "${_p}" == "${VENV_LIB}" ]] && continue
      [[ "${_p}" == "${MULTINEST_LIB}" ]] && continue
      if [[ -n "${new_ld}" ]]; then
        new_ld="${new_ld}:${_p}"
      else
        new_ld="${_p}"
      fi
    done
    unset IFS
  fi
  if [[ -n "${new_ld}" ]]; then
    export LD_LIBRARY_PATH="${new_ld}"
  fi
}

ensure_ld_library_path
export PYTHONNOUSERSITE=1
export DENARIO_ROOT COAI_ROOT

if [[ "${1:-}" == "bootstrap" ]]; then
  shift
  exec "${DENARIO_ROOT}/scripts/bootstrap_venv.sh" "$@"
fi

if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
  echo "[entrypoint] No venv at ${VENV_DIR}; running bootstrap..."
  "${DENARIO_ROOT}/scripts/bootstrap_venv.sh"
fi

# shellcheck disable=SC1091
source "${VENV_DIR}/bin/activate"
ensure_ld_library_path
export PATH="${VENV_DIR}/bin:${PATH}"

python - <<'PY' || true
from denario.pandexo_runtime import install_site_pth
install_site_pth()
PY

if [[ "$#" -eq 0 ]]; then
  set -- python tests/main_open_coscientist.py
fi

exec "$@"
