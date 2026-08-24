#!/usr/bin/env bash
# Build JohannesBuchner/MultiNest into DENARIO_ROOT/.local/MultiNest.
#
# pymultinest (pulled in by POSEIDON) loads libmultinest.so from LD_LIBRARY_PATH.
# Usage:
#   ./scripts/install_multinest.sh
#   ./scripts/install_multinest.sh /path/to/.local/MultiNest
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DENARIO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
DEST="${1:-${DENARIO_ROOT}/.local/MultiNest}"
MULTINEST_GIT="${MULTINEST_GIT:-https://github.com/JohannesBuchner/MultiNest.git}"

log() { printf '[multinest] %s\n' "$*"; }
die() { printf '[multinest] ERROR: %s\n' "$*" >&2; exit 1; }

need_cmd() { command -v "$1" >/dev/null 2>&1 || die "Missing required command: $1"; }
need_cmd cmake
need_cmd git
command -v gfortran >/dev/null 2>&1 || die "Missing gfortran (required to compile MultiNest)"

# `cp -a src existing-dest` nests sources at DEST/MultiNest.
if [[ ! -f "${DEST}/CMakeLists.txt" && -f "${DEST}/MultiNest/CMakeLists.txt" ]]; then
  log "Flattening nested MultiNest sources at ${DEST}/MultiNest"
  tmp="$(mktemp -d)"
  mv "${DEST}/MultiNest" "${tmp}/src"
  rm -rf "${DEST}"
  mv "${tmp}/src" "${DEST}"
  rmdir "${tmp}"
fi

if [[ -f "${DEST}/lib/libmultinest.so" || -f "${DEST}/lib/libmultinest.so.3.10" ]]; then
  log "Already built: ${DEST}/lib/libmultinest.so*"
  ls -l "${DEST}/lib"/libmultinest* 2>/dev/null || true
  exit 0
fi

if [[ ! -d "${DEST}/.git" && ! -f "${DEST}/CMakeLists.txt" ]]; then
  if [[ -e "${DEST}" && -n "$(ls -A "${DEST}" 2>/dev/null || true)" ]]; then
    die "${DEST} exists but is not MultiNest sources (no CMakeLists.txt)"
  fi
  log "Cloning ${MULTINEST_GIT} -> ${DEST}"
  mkdir -p "$(dirname "${DEST}")"
  git clone --depth 1 "${MULTINEST_GIT}" "${DEST}"
else
  log "Using existing MultiNest sources at ${DEST}"
fi

# Host CMakeCache from a previous machine is not reusable.
rm -rf "${DEST}/build"
mkdir -p "${DEST}/build"
log "Configuring and building MultiNest (cmake + make)"
(
  cd "${DEST}/build"
  cmake -DCMAKE_BUILD_TYPE=Release ..
  make -j"$(nproc)"
)

if [[ ! -f "${DEST}/lib/libmultinest.so" ]]; then
  # Some layouts install into build/lib.
  if ls "${DEST}/build/lib"/libmultinest.so* >/dev/null 2>&1; then
    mkdir -p "${DEST}/lib"
    cp -a "${DEST}/build/lib"/libmultinest* "${DEST}/lib/"
  fi
fi

[[ -f "${DEST}/lib/libmultinest.so" || -e "${DEST}/lib"/libmultinest.so* ]] \
  || die "Build finished but libmultinest.so was not found under ${DEST}/lib"

log "OK: $(ls "${DEST}/lib"/libmultinest.so* | tr '\n' ' ')"
