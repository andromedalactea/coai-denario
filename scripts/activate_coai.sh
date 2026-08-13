#!/usr/bin/env bash
# Activate the unified Denario/COAI virtualenv and optionally check Academic MCP health.
#
# Usage:
#   source scripts/activate_coai.sh
#   source scripts/activate_coai.sh --check-mcp

DENARIO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COAI_ROOT="${COAI_ROOT:-${DENARIO_ROOT}}"
VENV_ACTIVATE="${COAI_ROOT}/.venv/bin/activate"
# Sibling workspace fallback (older coai/ layout with .venv next to this repo).
if [[ ! -f "${VENV_ACTIVATE}" && -f "${DENARIO_ROOT}/../.venv/bin/activate" ]]; then
  COAI_ROOT="$(cd "${DENARIO_ROOT}/.." && pwd)"
  VENV_ACTIVATE="${COAI_ROOT}/.venv/bin/activate"
fi

if [[ ! -f "${VENV_ACTIVATE}" ]]; then
  echo "ERROR: virtualenv not found at ${COAI_ROOT}/.venv" >&2
  echo "Create it with: docker compose run --rm denario bootstrap" >&2
  echo "  or: python3 -m venv ${DENARIO_ROOT}/.venv && ./scripts/bootstrap_venv.sh" >&2
  return 1 2>/dev/null || exit 1
fi

# shellcheck disable=SC1090
source "${VENV_ACTIVATE}"

# Photochem (conda-transplanted into .venv) needs venv shared libs BEFORE system
# OpenSSL. Always put .venv/lib first (reorder if already present elsewhere).
VENV_LIB="${COAI_ROOT}/.venv/lib"
if [[ -d "${VENV_LIB}" ]]; then
  OLD_LD="${LD_LIBRARY_PATH:-}"
  NEW_LD="${VENV_LIB}"
  IFS=':'
  for _p in ${OLD_LD}; do
    [[ -n "${_p}" ]] || continue
    [[ "${_p}" == "${VENV_LIB}" ]] && continue
    NEW_LD="${NEW_LD}:${_p}"
  done
  unset IFS
  export LD_LIBRARY_PATH="${NEW_LD}"
fi

# Prefer centralized root .env; fall back to legacy denario / POSEIDON env files.
# Already-exported variables (e.g. from Docker Compose) win: only fill blanks.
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
_load_env_fill_missing "${COAI_ROOT}/.env"
_load_env_fill_missing "${DENARIO_ROOT}/.deps/POSEIDON/.env"
_load_env_fill_missing "${COAI_ROOT}/POSEIDON/.env"

echo "Activated coai venv: ${COAI_ROOT}/.venv"
echo "  python: $(command -v python)"
echo "  LD_LIBRARY_PATH: ${LD_LIBRARY_PATH:-<unset>}"

if [[ "${1:-}" == "--check-mcp" ]]; then
  MCP_URL="${ACADEMIC_MCP_SERVER_URL:-http://localhost:8889/mcp}"
  # Probe the HTTP origin (strip trailing /mcp for a simple reachability check).
  MCP_ORIGIN="${MCP_URL%/mcp}"
  if command -v curl >/dev/null 2>&1; then
    if curl -sf --max-time 3 "${MCP_ORIGIN}" >/dev/null 2>&1 \
       || curl -sf --max-time 3 -o /dev/null -w "" "${MCP_URL}" >/dev/null 2>&1; then
      echo "Academic MCP reachable at ${MCP_URL}"
    else
      echo "WARNING: Academic MCP not reachable at ${MCP_URL}" >&2
      echo "  Start it before open_coscientist idea generation (port 8889)." >&2
    fi
  else
    echo "WARNING: curl not available; skipped MCP health check." >&2
  fi
fi
