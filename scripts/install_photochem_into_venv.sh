#!/usr/bin/env bash
# Install Photochem into an existing regular Python venv (NO conda activate for the app).
#
# Why this exists:
#   Upstream Photochem is published mainly on conda-forge. COAI agents share ONE
#   pip/venv environment. This script puts Photochem INTO that venv so agents can
#   `import photochem` without a second conda env.
#
# Strategy (default: transplant):
#   1) Fetch a temporary conda-forge prefix that contains photochem (fetch only).
#   2) Copy Python packages + required shared libs into the target venv.
#   3) Never use the fetch prefix as the COAI runtime.
#
# Optional strategy (METHOD=source):
#   Build Photochem from GitHub with pip/scikit-build when gfortran >= 14 is available.
#
# Usage:
#   ./install_photochem_into_venv.sh
#   ./install_photochem_into_venv.sh /path/to/.venv
#   METHOD=source PHOTOCHEM_SRC=/path/to/photochem ./install_photochem_into_venv.sh /path/to/.venv
#   PHOTOCHEM_VERSION=0.8.4 ./install_photochem_into_venv.sh /path/to/.venv
#
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COAI_ROOT_DEFAULT="$(cd "${SCRIPT_DIR}/.." && pwd)"
COAI_ROOT="${COAI_ROOT:-$COAI_ROOT_DEFAULT}"

TARGET_VENV="${1:-${COAI_ROOT}/.venv}"
METHOD="${METHOD:-transplant}"  # transplant | source
PHOTOCHEM_VERSION="${PHOTOCHEM_VERSION:-0.8.4}"
CLIMA_DATA_VERSION="${CLIMA_DATA_VERSION:-0.3.1}"
FETCH_PREFIX="${FETCH_PREFIX:-${COAI_ROOT}/.photochem_conda_fetch}"
KEEP_FETCH="${KEEP_FETCH:-1}"
PYTHON_VERSION_EXPECTED="${PYTHON_VERSION_EXPECTED:-3.12}"

log() { printf '[photochem-install] %s\n' "$*"; }
die() { printf '[photochem-install] ERROR: %s\n' "$*" >&2; exit 1; }

need_cmd() {
  command -v "$1" >/dev/null 2>&1 || die "Missing required command: $1"
}

[[ -d "${TARGET_VENV}" ]] || die "Target venv not found: ${TARGET_VENV}"
[[ -x "${TARGET_VENV}/bin/python" ]] || die "No python in venv: ${TARGET_VENV}/bin/python"

PY="${TARGET_VENV}/bin/python"
PIP="${TARGET_VENV}/bin/pip"
SITE_PACKAGES="$("${PY}" -c 'import site; print(site.getsitepackages()[0])')"
VENV_LIB="${TARGET_VENV}/lib"

PY_VER="$("${PY}" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
log "Target venv: ${TARGET_VENV}"
log "Python: ${PY_VER} (${PY})"
log "site-packages: ${SITE_PACKAGES}"
log "Method: ${METHOD}"

if [[ "${PY_VER}" != "${PYTHON_VERSION_EXPECTED}" ]]; then
  log "WARNING: expected Python ${PYTHON_VERSION_EXPECTED}, found ${PY_VER}."
  log "Binary transplant packages are pinned for py${PYTHON_VERSION_EXPECTED//./}."
fi

install_pip_runtime_deps() {
  log "Installing pip runtime / plotting deps into venv..."
  "${PIP}" install -q --upgrade pip wheel setuptools
  "${PIP}" install -q \
    "numpy>=1.22,<3" \
    "scipy>=1.9" \
    "pyyaml" \
    "numba" \
    "h5py" \
    "astropy" \
    "astroquery" \
    "stsynphot" \
    "synphot" \
    "threadpoolctl" \
    "requests" \
    "matplotlib"
}

ensure_activate_ld_library_path() {
  # RPATH on photochem*.so usually points at $ORIGIN/../../.. (= venv/lib),
  # but activate_coai.sh also prepends venv/lib for safety with OpenSSL/curl.
  local activate_script="${COAI_ROOT}/scripts/activate_coai.sh"
  if [[ -f "${activate_script}" ]]; then
    if ! grep -q 'LD_LIBRARY_PATH' "${activate_script}"; then
      log "NOTE: ${activate_script} has no LD_LIBRARY_PATH helper; consider adding venv/lib."
    fi
  fi
}

transplant_from_prefix() {
  local prefix="$1"
  [[ -d "${prefix}/lib/python${PY_VER}/site-packages/photochem" ]] \
    || die "Fetch prefix missing photochem for python${PY_VER}: ${prefix}"

  log "Transplanting photochem packages from ${prefix} -> ${SITE_PACKAGES}"
  mkdir -p "${SITE_PACKAGES}" "${VENV_LIB}"

  # Python packages
  rm -rf \
    "${SITE_PACKAGES}/photochem" \
    "${SITE_PACKAGES}/photochem-"*.dist-info \
    "${SITE_PACKAGES}/photochem_clima_data" \
    "${SITE_PACKAGES}/photochem_clima_data-"*.dist-info

  cp -a "${prefix}/lib/python${PY_VER}/site-packages/photochem" "${SITE_PACKAGES}/"
  cp -a "${prefix}/lib/python${PY_VER}/site-packages"/photochem-*.dist-info "${SITE_PACKAGES}/" 2>/dev/null || true

  if [[ -d "${prefix}/lib/python${PY_VER}/site-packages/photochem_clima_data" ]]; then
    cp -a "${prefix}/lib/python${PY_VER}/site-packages/photochem_clima_data" "${SITE_PACKAGES}/"
    cp -a "${prefix}/lib/python${PY_VER}/site-packages"/photochem_clima_data-*.dist-info "${SITE_PACKAGES}/" 2>/dev/null || true
  else
    log "photochem_clima_data missing in prefix; installing from GitHub via pip..."
    "${PIP}" install -q "git+https://github.com/Nicholaswogan/photochem_clima_data.git@v${CLIMA_DATA_VERSION}" \
      || "${PIP}" install -q "git+https://github.com/Nicholaswogan/photochem_clima_data.git"
  fi

  # Shared libraries required by the Fortran/Cython extensions.
  # Copy everything under prefix/lib that looks like a shared lib (skip python tree).
  # Never copy libpython*: putting it on LD_LIBRARY_PATH makes the venv interpreter
  # load conda-forge libpython and breaks stdlib (platform.python_implementation).
  log "Copying shared libraries into ${VENV_LIB}"
  (
    cd "${prefix}/lib"
    find . -maxdepth 1 \( -name 'lib*.so*' -o -name 'lib*.a' \) \
      ! -name 'libpython*' \
      -print0 \
      | while IFS= read -r -d '' f; do
          cp -a --update=none "$f" "${VENV_LIB}/" 2>/dev/null \
            || cp -a -n "$f" "${VENV_LIB}/" 2>/dev/null \
            || cp -a "$f" "${VENV_LIB}/"
        done
  )
  rm -f "${VENV_LIB}"/libpython* 2>/dev/null || true

  # Some conda layouts put OpenMP/Fortran libs only as versioned names.
  for extra in libgfortran.so.5 libgomp.so.1 libquadmath.so.0 libgcc_s.so.1 libstdc++.so.6; do
    if [[ -e "${prefix}/lib/${extra}" && ! -e "${VENV_LIB}/${extra}" ]]; then
      cp -a "${prefix}/lib/${extra}" "${VENV_LIB}/"
    fi
  done
}

fetch_with_micromamba() {
  need_cmd curl
  need_cmd tar
  local mm_dir="${COAI_ROOT}/.micromamba_bin"
  local mm="${mm_dir}/micromamba"
  mkdir -p "${mm_dir}"

  if [[ ! -x "${mm}" ]]; then
    log "Downloading standalone micromamba (used only as a package fetcher)..."
    curl -Ls "https://micro.mamba.pm/api/micromamba/linux-64/latest" | tar -xvj -C "${mm_dir}" bin/micromamba
    mv "${mm_dir}/bin/micromamba" "${mm}"
    rmdir "${mm_dir}/bin" 2>/dev/null || true
  fi

  log "Creating fetch prefix at ${FETCH_PREFIX} (photochem=${PHOTOCHEM_VERSION})..."
  rm -rf "${FETCH_PREFIX}"
  # shellcheck disable=SC2086
  "${mm}" create -y -p "${FETCH_PREFIX}" -c conda-forge \
    "python=${PY_VER}" \
    "photochem=${PHOTOCHEM_VERSION}" \
    "photochem_clima_data=${CLIMA_DATA_VERSION}" \
    matplotlib
}

install_clima_data_pip() {
  log "Installing photochem_clima_data==${CLIMA_DATA_VERSION} from GitHub via pip..."
  "${PIP}" install -q "git+https://github.com/Nicholaswogan/photochem_clima_data.git@v${CLIMA_DATA_VERSION}" \
    || "${PIP}" install -q "git+https://github.com/Nicholaswogan/photochem_clima_data.git"
}

install_from_source() {
  need_cmd cmake
  need_cmd ninja || need_cmd make
  local fc="${FC:-}"
  if [[ -z "${fc}" ]]; then
    if command -v gfortran-14 >/dev/null 2>&1; then
      fc="gfortran-14"
    elif command -v gfortran >/dev/null 2>&1; then
      fc="gfortran"
    else
      die "No Fortran compiler found. Install gfortran >= 14 for Photochem ${PHOTOCHEM_VERSION}."
    fi
  fi
  export FC="${fc}"
  export F77="${fc}"

  local gver
  gver="$("${fc}" -dumpversion | cut -d. -f1)"
  if [[ "${gver}" -lt 14 ]]; then
    die "Photochem ${PHOTOCHEM_VERSION} requires gfortran >= 14 (found ${fc} major ${gver}). Set METHOD=transplant or install gfortran-14."
  fi

  local src="${PHOTOCHEM_SRC:-}"
  if [[ -z "${src}" ]]; then
    src="$(mktemp -d)/photochem"
    log "Cloning photochem v${PHOTOCHEM_VERSION} into ${src}"
    need_cmd git
    git clone --depth 1 --branch "v${PHOTOCHEM_VERSION}" https://github.com/Nicholaswogan/photochem.git "${src}" \
      || git clone --depth 1 https://github.com/Nicholaswogan/photochem.git "${src}"
  fi
  [[ -f "${src}/setup.py" ]] || die "PHOTOCHEM_SRC has no setup.py: ${src}"

  install_clima_data_pip
  log "Installing build deps..."
  "${PIP}" install -q "scikit-build" "cmake>=3.12,<4" "ninja" "cython" "fypp" "numpy"

  log "Building/installing photochem from source (${src}) with FC=${FC}..."
  (
    cd "${src}"
    "${PIP}" install --no-build-isolation -v .
  )
}

case "${METHOD}" in
  transplant)
    install_pip_runtime_deps
    if [[ -d "${FETCH_PREFIX}/lib/python${PY_VER}/site-packages/photochem" ]]; then
      log "Reusing existing fetch prefix: ${FETCH_PREFIX}"
    else
      fetch_with_micromamba
    fi
    transplant_from_prefix "${FETCH_PREFIX}"
    if [[ "${KEEP_FETCH}" != "1" ]]; then
      log "Removing fetch prefix (KEEP_FETCH=0)"
      rm -rf "${FETCH_PREFIX}"
    fi
    ;;
  source)
    install_pip_runtime_deps
    install_from_source
    ;;
  *)
    die "Unknown METHOD=${METHOD} (use transplant or source)"
    ;;
esac

ensure_activate_ld_library_path

log "Running import check..."
"${PY}" - <<'PY'
import photochem
from photochem_clima_data import DATA_DIR
import os
print("photochem", photochem.__version__)
print("DATA_DIR", DATA_DIR, "ok=", os.path.isdir(DATA_DIR))
assert os.path.isfile(photochem.zahnle_earth), "zahnle_earth mechanism missing"
print("IMPORT OK")
PY

TEST_SCRIPT="${SCRIPT_DIR}/test_photochem.py"
if [[ -f "${TEST_SCRIPT}" && "${SKIP_PHOTOCHEM_SMOKE:-0}" != "1" ]]; then
  log "Running ${TEST_SCRIPT}"
  "${PY}" "${TEST_SCRIPT}"
elif [[ "${SKIP_PHOTOCHEM_SMOKE:-0}" == "1" ]]; then
  log "Skipping full Photochem smoke test (SKIP_PHOTOCHEM_SMOKE=1); import check already passed."
else
  log "No test_photochem.py next to installer; skip full smoke test."
fi

log "Done. Activate the COAI venv (not conda) before agent runs:"
log "  source ${COAI_ROOT}/scripts/activate_coai.sh"
log "  python -c \"import photochem; print(photochem.__version__)\""
