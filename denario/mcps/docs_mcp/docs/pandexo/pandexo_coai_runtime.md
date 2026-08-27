# PandExo COAI runtime and agent contract

## Shared venv (do not create a second environment)

PandExo 3.0.0 and Pandeia 3.0 are already installed in the **single COAI `.venv`**.
Do not `pip install`, do not `python -m venv pandexo-env`, and do not replace
`jdi.run_pandexo` with a hand-written SNR formula.

Upstream GitHub ([natashabatalha/PandExo](https://github.com/natashabatalha/PandExo))
now documents calendar version **2026.7**. That release needs Pandeia 2026.7
reference data plus a separate ~4 GiB PSF tree (`PSF_DIR`). This app bind-mounts
`pandeia_data-3.0rc3`, so the matching software pin is `pandexo.engine==3.0.0` /
`pandeia.engine==3.0`. The 3.0 Python API names (`load_exo_dict`, `run_pandexo`,
`type='phoenix'`, `type='constant'`) are the same as current GitHub.

## Environment (PandExo vs POSEIDON)

POSEIDON uses `PYSYN_CDBS` for its own stellar grids. PandExo/Pandeia need the
**PandExo** synphot tree. Before the first PandExo import in a step:

```python
import os
os.environ['PYSYN_CDBS'] = os.environ['PANDEXO_PYSYN_CDBS']
```

Validate:

```python
assert os.path.isdir(os.environ['pandeia_refdata'])
assert os.path.isfile(os.path.join(os.environ['pandeia_refdata'], 'VERSION_PSF'))
root = os.environ['PANDEXO_PYSYN_CDBS']
for sub in ('grid', 'comp', 'mtab'):
    assert os.path.isdir(os.path.join(root, sub))
```

Agents inherit these from Compose (`pandeia_refdata=/data/pandeia_refdata`,
`PANDEXO_PYSYN_CDBS=/data/pandexo_trds`). A missing file here is an infrastructure
bug; a `ValueError` converting `'1.25 for J...'` to float is an **input template**
bug (see below).

## Exact API (do not invent)

```python
from denario.pandexo_runtime import prepare_pandexo_env, ready_exo_dict
import pandexo.engine.justdoit as jdi
prepare_pandexo_env()
exo = ready_exo_dict()
result = jdi.run_pandexo(exo, ['MIRI LRS'], save_file=False)
```

`jdi.load_exo_dict()` is also valid after the sanitizer hook is installed, but you
must still overwrite science values. Valid JWST mode strings include `MIRI LRS`,
`NIRCam F444W`, `NIRSpec G395H`, `NIRSpec Prism`. Call `jdi.print_instruments()`
if unsure.

### Star

`exo['star']['type']` must be `'phoenix'` or `'user'`. The template default is the
documentation string `'user, phoenix'`, which is **not** a legal type.

For `'phoenix'` set numeric `temp`, `logg` (PHOENIX grid is roughly 0–5.5; do not
use WD `logg=8`), `metal`, `mag`, `ref_wave` (1.25=J, 1.60=H, 2.22=K microns),
and (for constant planet depth) `radius` + `r_unit`.

### Planet — never leave `exopath='filename_planet'`

Default `load_exo_dict()` sets `planet['type']='user'` and
`planet['exopath']='filename_planet'`. That path does **not** exist. Either:

1. **Preferred for validation:** `type='constant'` with `radius`, `r_unit`,
   `f_unit='rp^2/r*^2'`, plus star `radius`/`r_unit`, or
2. `type='user'` **after** writing a two-column wavelength/depth file and setting
   `exopath` to that real path.

Always set `td_unit='s'` when `transit_duration` is in seconds (e.g. `2*60*60`).
Leaving `td_unit` as `null` crashes JWST timing.

## Copy-paste validation snippet

```python
import os
os.environ['PYSYN_CDBS'] = os.environ['PANDEXO_PYSYN_CDBS']
import pandexo.engine.justdoit as jdi

exo = jdi.load_exo_dict()
exo['star']['type'] = 'phoenix'
exo['star']['temp'] = 5500.0
exo['star']['logg'] = 4.5
exo['star']['metal'] = 0.0
exo['star']['mag'] = 8.0
exo['star']['ref_wave'] = 1.25
exo['star']['radius'] = 1.0
exo['star']['r_unit'] = 'R_sun'
exo['planet']['type'] = 'constant'
exo['planet']['radius'] = 1.0
exo['planet']['r_unit'] = 'R_jup'
exo['planet']['f_unit'] = 'rp^2/r*^2'
exo['planet']['transit_duration'] = 2.0 * 60.0 * 60.0
exo['planet']['td_unit'] = 's'
exo['observation']['sat_level'] = 80.0
exo['observation']['sat_unit'] = '%'
exo['observation']['noccultations'] = 1
exo['observation']['R'] = None
exo['observation']['baseline'] = 1.0
exo['observation']['baseline_unit'] = 'frac'
exo['observation']['noise_floor'] = 0.0

print('run_pandexo start', flush=True)
result = jdi.run_pandexo(exo, ['MIRI LRS'], save_file=False)
print('run_pandexo done', flush=True)
print(type(result))
if isinstance(result, dict):
    print(list(result.keys()))
print('FRAMEWORK_OK: pandexo')
```

Print `FRAMEWORK_OK: pandexo` only after `run_pandexo` returns. Import-only
success is not enough. Never print `FRAMEWORK_OK` from an `except` block.

If you later need a wavelength-dependent depth, write a two-column file
(um, rp^2/r*^2) from a POSEIDON spectrum, set `type='user'`, `exopath` to that
file, and `w_unit`/`f_unit` to match the file.
