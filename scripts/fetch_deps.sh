#!/usr/bin/env bash
# Ensure helper checkouts exist under .deps/ (or reuse sibling folders).
#
# Layout after `git clone` of this Denario repo:
#   denario/
#     .deps/cmbagent              # your fork (or clone)
#     .deps/coai-open-coscientist # your fork (or clone)
#     .deps/POSEIDON              # upstream + shim applied at bootstrap
#
# If this Denario checkout already sits next to those repos (the older
# coai/ workspace), they are reused via HOST_* paths for live sync.
set -euo pipefail

DENARIO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEPS_DIR="${DENARIO_ROOT}/.deps"
PARENT="$(cd "${DENARIO_ROOT}/.." && pwd)"

CMBAGENT_GIT="${CMBAGENT_GIT:-https://github.com/andromedalactea/cmbagent.git}"
CMBAGENT_REF="${CMBAGENT_REF:-main}"
OC_GIT="${OC_GIT:-https://github.com/andromedalactea/coai-open-coscientist.git}"
OC_REF="${OC_REF:-main}"
POSEIDON_GIT="${POSEIDON_GIT:-https://github.com/MartianColonist/POSEIDON.git}"
POSEIDON_REF="${POSEIDON_REF:-main}"

log() { printf '[fetch-deps] %s\n' "$*"; }

clone_into() {
  local dest="$1" url="$2" ref="$3"
  if [[ -d "${dest}/.git" ]]; then
    log "Already present: ${dest}"
    return 0
  fi
  if [[ -d "${dest}" ]] && [[ -n "$(ls -A "${dest}" 2>/dev/null || true)" ]]; then
    log "Non-empty non-git dir, leaving as-is: ${dest}"
    return 0
  fi
  log "Cloning ${url}@${ref} -> ${dest}"
  git clone --depth 1 --branch "${ref}" "${url}" "${dest}"
}

detect_sibling() {
  local name="$1"
  if [[ -d "${PARENT}/${name}" ]]; then
    printf '%s' "${PARENT}/${name}"
    return 0
  fi
  return 1
}

mkdir -p "${DEPS_DIR}"

CMBAGENT_SIBLING="$(detect_sibling cmbagent || true)"
OC_SIBLING="$(detect_sibling coai-open-coscientist || true)"
POSEIDON_SIBLING="$(detect_sibling POSEIDON || true)"

if [[ -n "${CMBAGENT_SIBLING}" ]]; then
  log "Using sibling cmbagent: ${CMBAGENT_SIBLING}"
else
  clone_into "${DEPS_DIR}/cmbagent" "${CMBAGENT_GIT}" "${CMBAGENT_REF}"
fi
if [[ -n "${OC_SIBLING}" ]]; then
  log "Using sibling coai-open-coscientist: ${OC_SIBLING}"
else
  clone_into "${DEPS_DIR}/coai-open-coscientist" "${OC_GIT}" "${OC_REF}"
fi
if [[ -n "${POSEIDON_SIBLING}" ]]; then
  log "Using sibling POSEIDON: ${POSEIDON_SIBLING}"
else
  clone_into "${DEPS_DIR}/POSEIDON" "${POSEIDON_GIT}" "${POSEIDON_REF}"
fi

# Persist HOST_* for Compose volume interpolation (do not overwrite existing).
ENV_FILE="${DENARIO_ROOT}/.env"
touch "${ENV_FILE}"
_ensure_env() {
  local key="$1" val="$2"
  if grep -q "^${key}=" "${ENV_FILE}" 2>/dev/null; then
    return 0
  fi
  printf '\n%s=%s\n' "${key}" "${val}" >> "${ENV_FILE}"
  log "Wrote ${key}=${val} to .env"
}

if [[ -n "${CMBAGENT_SIBLING}" ]]; then
  _ensure_env HOST_CMBAGENT "${CMBAGENT_SIBLING}"
else
  _ensure_env HOST_CMBAGENT "${DEPS_DIR}/cmbagent"
fi
if [[ -n "${OC_SIBLING}" ]]; then
  _ensure_env HOST_OPEN_COSCIENTIST "${OC_SIBLING}"
else
  _ensure_env HOST_OPEN_COSCIENTIST "${DEPS_DIR}/coai-open-coscientist"
fi
if [[ -n "${POSEIDON_SIBLING}" ]]; then
  _ensure_env HOST_POSEIDON "${POSEIDON_SIBLING}"
else
  _ensure_env HOST_POSEIDON "${DEPS_DIR}/POSEIDON"
fi

log "Done. Helper checkouts are ready for bootstrap / Compose."
