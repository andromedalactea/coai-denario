# POSEIDON COAI runtime and agent contract

## Shared venv

POSEIDON is installed editable from the COAI workspace `POSEIDON/` tree into the shared `.venv`. Agents must use that venv — do not `pip install poseidon` from PyPI mid-run and do not invent analytic spectra when the package imports.

## Import hygiene (critical)

The real top-level package name is **case-sensitive** `POSEIDON`:

```python
import POSEIDON
from POSEIDON.core import (
    create_star,
    create_planet,
    define_model,
    make_atmosphere,
    read_opacities,
    compute_spectrum,
    wl_grid_constant_R,
)
```

A lowercase probe also works in the COAI install (`import poseidon`) via an alias shim, but tutorials and docs use uppercase. Prefer uppercase in production code.

| Symptom | Action |
|---------|--------|
| `ModuleNotFoundError: No module named 'poseidon'` (lowercase only) | Retry `import POSEIDON`. Do **not** fall back to petitRADTRANS / analytic spectra. |
| `ModuleNotFoundError: No module named 'POSEIDON'` | Report missing editable install; only then may a documented fallback apply. |
| MultiNest / `libmultinest.so` load error | Ensure executor inherited COAI `LD_LIBRARY_PATH` (cmbagent Poseidon runtime config). Debug; do not fall back. |

## Data paths

Validate with `POSEIDON_input_data` (not `POSEIDON/reference_data/opacity_database.hdf5`):

```python
import os
opacity = os.path.join(os.environ["POSEIDON_input_data"], "opacity")
assert os.path.isfile(os.path.join(opacity, "Opacity_database_v1.3.hdf5"))
assert os.path.isfile(os.path.join(opacity, "Opacity_database_cia.hdf5"))
```

## Required call sequence

`create_star` → `create_planet` → `define_model(...)` → `make_atmosphere(...)` → `read_opacities(...)` → `compute_spectrum(...)`.

Print the spectrum array shape, then:

```text
FRAMEWORK_OK: poseidon
```

Import-only success is not enough.