# Photochem COAI runtime and agent contract

## Shared venv (no conda runtime)

COAI agents execute inside one pip virtualenv. Photochem **0.8.x** is transplanted/installed into that venv. Upstream workshop install docs use `conda create -n workshop ...`; **do not follow conda runtime steps inside agent code**.

Activate for humans / installers:

```bash
source /path/to/coai/scripts/activate_coai.sh
```

`activate_coai.sh` prepends `.venv/lib` to `LD_LIBRARY_PATH` so Photochem’s native libs (HDF5, gfortran, OpenSSL-compatible curl, …) resolve.

## Import hygiene

- Run Python with cwd that does **not** contain a local folder named `photochem/` or `photochem-src/` that could shadow `site-packages`.
- Prefer:

```python
import photochem
from photochem import EvoAtmosphere, zahnle_earth
from photochem.clima import AdiabatClimate
from photochem_clima_data import DATA_DIR
print(photochem.__version__, photochem.__file__, DATA_DIR)
```

## Example templates

Env (when set by COAI `main.py` / experiment injection):

- `PHOTOCHEM_VERSION` — installed version string
- `PHOTOCHEM_EXAMPLES_DIR` — path to ModernEarth example inputs (`settings.yaml`, `Sun_now.txt`, `atmosphere.txt`)

Copy those three files into the experiment working directory, or build climate inputs with `species_file_for_climate` / `settings_file_for_climate` / `stars.save_photochem_spectrum`.

Mechanism path: `photochem.zahnle_earth` (absolute path into `photochem_clima_data`).

## FRAMEWORK_OK contract

| Allowed evidence | Not enough |
|------------------|------------|
| `find_steady_state()` converged (or documented robust stepper success) | `import photochem` only |
| `AdiabatClimate.surface_temperature` / `RCE` finished with finite T | Printing species lists only |
| Gas-giant extension solve completed | Writing YAML network files only |

Print:

```text
FRAMEWORK_OK: photochem
```

exactly once the real call succeeds, with key numbers (T_surf, fluxes, mole fractions, shapes) already printed for the researcher.

## Failure handling

| Symptom | Action |
|---------|--------|
| `ModuleNotFoundError: photochem` | Report missing install; do not invent a custom kinetics code unless the plan explicitly allows a non-Photochem fallback |
| `OPENSSL_3.2.0 not found` / system `libssl.so.3` | Executor must launch with COAI `.venv/lib` **first** on `LD_LIBRARY_PATH` (via activate_coai.sh / cmbagent python shim). Do **not** treat this as "Photochem unavailable" or invent analytic chemistry. Print `LD_LIBRARY_PATH` and retry. |
| missing `.so` / libhdf5 / libgfortran | Ensure executor inherits COAI `LD_LIBRARY_PATH` (venv `lib`) |
| Shadow import from local `./photochem` | Change cwd or rename local folder |
| Long hangs on steady state | Keep `verbose=0`, consider coarser grid / fewer species; still use Photochem |
| Agents propose `conda install` | Reject; reinstall via COAI transplant script outside the experiment loop |

**Import order note:** importing `ssl`, COBRApy, or urllib before Photochem loads system OpenSSL 3.0 into the process unless `.venv/lib` is already first on `LD_LIBRARY_PATH` at process start. The cmbagent executor shim enforces that ordering.

## Relationship to VULCAN / POSEIDON

- **Photochem**: chemistry + climate library (`import photochem`).
- **VULCAN**: separate kinetics code (cfg/`vulcan.py` workflow)—use only when the plan names VULCAN.
- **POSEIDON**: spectra / retrieval—often consumes abundance profiles *produced* by Photochem; do not use POSEIDON as a photochemistry substitute.
