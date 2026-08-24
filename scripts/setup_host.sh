#!/usr/bin/env bash
# One-shot host prep for Docker runtime on this machine.
# Copies helper checkouts / science-data convenience links from the migration
# archive, then leaves fetch_deps.sh / docker compose to finish the stack.
set -euo pipefail

COAI_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DENARIO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
THESIS="${COAI_ROOT}/thesis"
BACKUP="${COAI_ROOT}/compressed/coai-ubuntu-migration-20260813/coai"
PHOTOCHEM_EXAMPLES_SRC="${COAI_ROOT}/compressed/thesis-ubuntu-migrate-20260813/thesis/coai-open-coscientist/develop-eggs/test_denario_research/external/photochem/examples"

log() { printf '[setup-host] %s\n' "$*"; }

log "COAI_ROOT=${COAI_ROOT}"
log "Listing workspace top-level:"
ls -la "${COAI_ROOT}" | sed -n '1,80p'

log "Listing thesis data top-level:"
if [[ -d "${THESIS}" ]]; then
  ls -la "${THESIS}" | sed -n '1,80p'
else
  log "WARNING: thesis data dir missing: ${THESIS}"
fi

if [[ -d "${THESIS}/inputs/inputs" ]]; then
  log "POSEIDON inputs children:"
  ls -la "${THESIS}/inputs/inputs" | sed -n '1,40p'
  for f in Opacity_database_v1.3.hdf5 Opacity_database_cia.hdf5; do
    p="${THESIS}/inputs/inputs/opacity/${f}"
    if [[ -f "${p}" ]]; then
      log "OK  ${p} ($(du -h "${p}" | awk '{print $1}'))"
    else
      log "MISSING ${p}"
    fi
  done
fi

if [[ -d "${THESIS}/pandeia_data-3.0/pandeia_data-3.0rc3" ]]; then
  if [[ -f "${THESIS}/pandeia_data-3.0/pandeia_data-3.0rc3/VERSION_PSF" ]]; then
    log "OK  pandeia VERSION_PSF"
  else
    log "MISSING pandeia VERSION_PSF"
  fi
fi

# PandExo CDBS: prefer a dedicated pandexo_trds tree; otherwise reuse stellar_grids.
PANDEXO_TRDS="${THESIS}/pandexo_trds"
if [[ ! -e "${PANDEXO_TRDS}" ]]; then
  for candidate in \
      "${THESIS}/pandexo_trds" \
      "${THESIS}/synphot1" \
      "${THESIS}/inputs/inputs/stellar_grids"
  do
    if [[ -d "${candidate}/grid" && -d "${candidate}/comp" ]]; then
      log "Creating pandexo_trds -> ${candidate}"
      ln -s "${candidate}" "${PANDEXO_TRDS}"
      break
    fi
  done
fi
if [[ -d "${PANDEXO_TRDS}" || -L "${PANDEXO_TRDS}" ]]; then
  log "PandExo TRDS: ${PANDEXO_TRDS}"
  ls -la "${PANDEXO_TRDS}" | sed -n '1,20p'
  for sub in grid comp mtab; do
    if [[ -d "${PANDEXO_TRDS}/${sub}" ]]; then
      log "OK  ${PANDEXO_TRDS}/${sub}"
    else
      log "MISSING ${PANDEXO_TRDS}/${sub}"
      if [[ "${sub}" == "mtab" ]]; then
        mkdir -p "${PANDEXO_TRDS}/${sub}"
        log "Created empty mtab (synphot tables may still be incomplete)"
      fi
    fi
  done
else
  log "WARNING: could not locate/create pandexo_trds; creating empty stub so Compose can bind-mount"
  mkdir -p "${PANDEXO_TRDS}/grid" "${PANDEXO_TRDS}/comp" "${PANDEXO_TRDS}/mtab"
fi

# Helper checkouts: reuse siblings, else copy from migration backup.
copy_helper() {
  local name="$1" src="$2" dest="$3"
  if [[ -d "${dest}/.git" || -d "${dest}" ]]; then
    log "Helper already present: ${dest}"
    return 0
  fi
  if [[ -d "${src}" ]]; then
    log "Copying ${name} from backup: ${src} -> ${dest}"
    cp -a "${src}" "${dest}"
  else
    log "No backup for ${name}; fetch_deps.sh will clone it"
  fi
}

copy_helper cmbagent "${BACKUP}/cmbagent" "${COAI_ROOT}/cmbagent"
copy_helper coai-open-coscientist "${BACKUP}/coai-open-coscientist" "${COAI_ROOT}/coai-open-coscientist"
copy_helper POSEIDON "${BACKUP}/POSEIDON" "${COAI_ROOT}/POSEIDON"

# IAU404 prompts (gitignored develop-eggs/; required by main_open_coscientist.py).
PROMPTS_SRC="${BACKUP}/coai-denario/develop-eggs/prompts"
PROMPTS_DEST="${DENARIO_ROOT}/develop-eggs/prompts"
if [[ -d "${PROMPTS_SRC}" ]]; then
  mkdir -p "${DENARIO_ROOT}/develop-eggs"
  if [[ ! -f "${PROMPTS_DEST}/astrobiology.md" || ! -f "${PROMPTS_DEST}/00_COMBINED_PLAYLIST.md" ]]; then
    log "Copying IAU404 prompts from backup: ${PROMPTS_SRC}"
    mkdir -p "${PROMPTS_DEST}"
    cp -a "${PROMPTS_SRC}/." "${PROMPTS_DEST}/"
  else
    log "IAU404 prompts already at ${PROMPTS_DEST}"
  fi
else
  log "WARNING: backup prompts missing: ${PROMPTS_SRC}"
fi

# Photochem ModernEarth examples used by smoke tests / agent templates.
EX_DEST="${DENARIO_ROOT}/scripts/photochem/examples"
if [[ -d "${PHOTOCHEM_EXAMPLES_SRC}/ModernEarth" ]]; then
  mkdir -p "${EX_DEST}"
  if [[ ! -d "${EX_DEST}/ModernEarth" ]]; then
    log "Copying Photochem examples from ${PHOTOCHEM_EXAMPLES_SRC}"
    cp -a "${PHOTOCHEM_EXAMPLES_SRC}/." "${EX_DEST}/"
  else
    log "Photochem examples already at ${EX_DEST}"
  fi
else
  log "WARNING: Photochem example source missing: ${PHOTOCHEM_EXAMPLES_SRC}"
fi

# MultiNest sources (rebuild inside the container; do not reuse host binaries).
MN_SRC="${BACKUP}/coai-denario/.local/MultiNest"
MN_DEST="${DENARIO_ROOT}/.local/MultiNest"
if [[ ! -f "${MN_DEST}/CMakeLists.txt" && -d "${MN_SRC}" ]]; then
  log "Copying MultiNest sources (will rebuild in container)"
  mkdir -p "${DENARIO_ROOT}/.local"
  rm -rf "${MN_DEST}"
  cp -a "${MN_SRC}" "${MN_DEST}"
  # Flatten accidental dest/MultiNest nesting from copying into an existing dir.
  if [[ ! -f "${MN_DEST}/CMakeLists.txt" && -f "${MN_DEST}/MultiNest/CMakeLists.txt" ]]; then
    tmp="$(mktemp -d)"
    mv "${MN_DEST}/MultiNest" "${tmp}/src"
    rm -rf "${MN_DEST}"
    mv "${tmp}/src" "${MN_DEST}"
    rmdir "${tmp}"
  fi
  rm -rf "${MN_DEST}/build"
fi

# Photochem fetch prefix: compose bind-mounts HOST_PHOTOCHEM_FETCH.
FETCH="${BACKUP}/.photochem_conda_fetch"
if [[ -d "${FETCH}/lib/python3.12/site-packages/photochem" ]]; then
  log "Photochem fetch cache OK: ${FETCH}"
else
  log "Photochem fetch cache missing/incomplete; bootstrap will micromamba-fetch"
  mkdir -p "${DENARIO_ROOT}/.photochem_conda_fetch"
fi

# Academic MCP cache dir (compose bind-mount).
mkdir -p "${COAI_ROOT}/coai-open-coscientist/mcps/mcp_server_academic/cache" \
  2>/dev/null || mkdir -p "${DENARIO_ROOT}/.deps/coai-open-coscientist/mcps/mcp_server_academic/cache"

chmod +x "${DENARIO_ROOT}/scripts/"*.sh

"${DENARIO_ROOT}/scripts/sync_gpu_compose.sh"

log "Running fetch_deps.sh"
"${DENARIO_ROOT}/scripts/fetch_deps.sh"

log "Host prep done."
log "Next: docker compose build && docker compose run --rm denario bootstrap"
