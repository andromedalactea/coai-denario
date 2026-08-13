# Photochem into COAI venv (no conda runtime)

## Goal

Install [Photochem](https://github.com/Nicholaswogan/photochem) so COAI agents can:

```python
import photochem
from photochem import EvoAtmosphere
from photochem.clima import AdiabatClimate
```

inside the **single shared COAI Python virtualenv**, without `conda activate`.

Official docs install with conda (`conda create -n workshop -c conda-forge photochem=...`). COAI cannot use a separate conda env: every research engineer agent shares one pip/venv so libraries (numpy, matplotlib, photochem, VULCAN, POSEIDON, …) are already available when agents write code.

**Rule:** Photochem is connected **into** the COAI app environment. Do **not** restructure COAI to run inside Photochem’s conda env.

## Current status (this machine)

| Item | Value |
|------|--------|
| COAI venv | `/home/andromedalactea/universityDevelops/thesis/coai/.venv` |
| Activate | `source /home/andromedalactea/universityDevelops/thesis/coai/scripts/activate_coai.sh` |
| Photochem | **0.8.4** (already installed and verified) |
| Data package | `photochem_clima_data` 0.3.1 |
| Workshop guide | [UofA 2_Installation](https://github.com/Nicholaswogan/UofA_Photochem_Workshop/tree/main/2_Installation) (conda-based; do not follow for COAI runtime) |

## Quick verify

```bash
source /home/andromedalactea/universityDevelops/thesis/coai/scripts/activate_coai.sh
python /home/andromedalactea/universityDevelops/thesis/coai-open-coscientist/develop-eggs/test_denario_research/external/test_photochem.py
```

Expected last line: `ALL PHOTOCHEM TESTS PASSED`.

## Install for another AI / another machine

Use the script next to this guide:

```bash
# Target must already be a regular venv (python -m venv), not a conda env used by COAI.
chmod +x install_photochem_into_venv.sh
./install_photochem_into_venv.sh /home/andromedalactea/universityDevelops/thesis/coai/.venv
```

Defaults:

- `METHOD=transplant` (recommended)
- `PHOTOCHEM_VERSION=0.8.4`
- Reuses `/home/andromedalactea/universityDevelops/thesis/coai/.photochem_conda_fetch` if present

### Method A — transplant (recommended, no gfortran-14)

Photochem’s compiled Fortran/Cython extensions are distributed on conda-forge. The installer:

1. Uses a **temporary** micromamba/conda-forge **fetch prefix** only as a package downloader (or reuses `.photochem_conda_fetch`).
2. Copies `photochem`, `photochem_clima_data`, and needed `lib*.so*` into the target **venv**.
3. Leaves COAI agents on the venv; they never `conda activate`.

This is not “running COAI under conda”. Conda-forge is only a binary CDN / fetch step.

Requirements: `curl`, network, Python **3.12** in the target venv (matches linux-64 py312 builds).

### Method B — build from source (true compile, no binary fetch)

```bash
# Needs: gfortran >= 14, cmake, ninja/make, HDF5/BLAS available to the linker
sudo apt-get install -y gfortran-14 cmake ninja-build libhdf5-dev
METHOD=source FC=gfortran-14 \
  PHOTOCHEM_SRC=/path/to/photochem \
  ./install_photochem_into_venv.sh /path/to/.venv
```

Notes:

- Photochem **0.8.4** `CMakeLists.txt` requires **gfortran >= 14**. Ubuntu 24.04 default `gfortran` is often 13 → source build fails until `gfortran-14` is installed.
- Runtime data: `pip install git+https://github.com/Nicholaswogan/photochem_clima_data.git` (or the version pin in the script).
- Python deps from `setup.py`: numpy, scipy, pyyaml, numba, h5py, astropy, threadpoolctl, requests (+ climate helpers: astroquery, synphot, stsynphot, matplotlib).

## What agents should assume after install

Already available in the shared venv:

- `photochem` (photochemistry, climate, equilibrium modules)
- `photochem_clima_data` (cross sections, reaction mechanisms, etc.)
- `numpy`, `scipy`, `matplotlib`, `h5py`, `astropy`, …

Agents must **not** create a new conda env or run `conda install photochem` for COAI jobs. If import fails, re-run `install_photochem_into_venv.sh` and `test_photochem.py`.

Agent-facing guides (same pattern as POSEIDON/VULCAN) live in the COAI denario docs MCP:

- Corpus: `coai/coai-denario/denario/mcps/docs_mcp/docs/photochem/`
- Routing index: `PHOTOCHEM_TUTORIALS_SUMMARIES.md`
- AI usage report: `coai/coai-denario/develop-eggs/docs/PHOTOCHEM_USAGE_REPORT_FOR_AI_CONTEXT.md`

Success sentinel after a real Photochem solver call: `FRAMEWORK_OK: photochem`.

## Minimal usage sketch

```python
import photochem
from photochem import EvoAtmosphere

pc = EvoAtmosphere(
    photochem.zahnle_earth,
    "settings.yaml",
    "Sun_now.txt",
    "atmosphere.txt",
)
# See examples under external/photochem/examples/ (ModernEarth, WASP39b, …)
```

Climate smoke pattern is covered in `test_photochem.py` (`AdiabatClimate`).

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `OPENSSL_3.2.0 not found` in `libssl.so.3` when agents `import photochem` | System OpenSSL 3.0 loaded before venv OpenSSL 3.6. Ensure `.venv/lib` is **first** on `LD_LIBRARY_PATH` (fixed in `cmbagent/.../base_agent.py` + `main.py` + python shim). Restart the app after pull. |
| `import photochem` fails with missing `.so` / libhdf5 / libgfortran | Re-run transplant; ensure libs exist under `.venv/lib`. Prefer `source scripts/activate_coai.sh` (sets `LD_LIBRARY_PATH` to venv/lib). |
| Source build: `gfortran >= 14.0.0` fatal error | Install `gfortran-14` or use `METHOD=transplant`. |
| `photochem_clima_data` / `DATA_DIR` missing | `pip install git+https://github.com/Nicholaswogan/photochem_clima_data.git` into the same venv. |
| Wrong Python ABI (not 3.12) for transplant | Use a py3.12 venv, or switch to `METHOD=source`. |
| Agent installed packages into a different env | Always activate COAI `.venv` / `activate_coai.sh` before running agent code. |

## File map

| Path | Role |
|------|------|
| `install_photochem_into_venv.sh` | Installer for AI / humans |
| `test_photochem.py` | Functional smoke test |
| `photochem/` | Local upstream source clone (examples + build tree) |
| `COAI/.venv` | Shared runtime for all COAI agents |
| `COAI/.photochem_conda_fetch` | Optional fetch prefix (not the app env) |
| `COAI/scripts/activate_coai.sh` | Activates venv + library path |

## References

- Photochem: https://github.com/Nicholaswogan/photochem
- Workshop install (conda): https://github.com/Nicholaswogan/UofA_Photochem_Workshop/tree/main/2_Installation
- Data package: https://github.com/Nicholaswogan/photochem_clima_data
- conda-forge feedstock: https://github.com/conda-forge/photochem-feedstock
