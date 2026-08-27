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
from POSEIDON.constants import R_Sun, R_J, M_J
```

A lowercase probe also works in the COAI install (`import poseidon`) via an alias shim, but tutorials and docs use uppercase. Prefer uppercase in production code.

| Symptom | Action |
|---------|--------|
| `ModuleNotFoundError: No module named 'poseidon'` (lowercase only) | Retry `import POSEIDON`. Do **not** fall back to petitRADTRANS / analytic spectra. |
| `ModuleNotFoundError: No module named 'POSEIDON'` | Report missing editable install; only then may a documented fallback apply. |
| MultiNest / `libmultinest.so` load error | Ensure executor inherited COAI `LD_LIBRARY_PATH` (cmbagent Poseidon runtime config). Debug; do not fall back. |
| `unexpected keyword argument` on `create_star` / `create_planet` | Copy the working snippet below. Do **not** invent kwargs (`Teff`, `r_planet`, `semi_major_axis`, `planet_name=` as the only arg). |

## Data paths

Validate with `POSEIDON_input_data` (not `POSEIDON/reference_data/opacity_database.hdf5`):

```python
import os
opacity = os.path.join(os.environ["POSEIDON_input_data"], "opacity")
assert os.path.isfile(os.path.join(opacity, "Opacity_database_v1.3.hdf5"))
assert os.path.isfile(os.path.join(opacity, "Opacity_database_cia.hdf5"))
```

## Exact signatures (do not invent keyword names)

```text
create_star(R_s, T_eff, log_g, Met)          # all positional; radii in metres
create_planet(planet_name, R_p, mass=..., gravity=..., T_eq=..., a_p=...)
define_model(model_name, bulk_species, param_species, PT_profile='isotherm', cloud_model='cloud-free')
wl_grid_constant_R(wl_min, wl_max, R)        # um
make_atmosphere(planet, model, P, P_ref, R_p_ref, PT_params, log_X_params)
read_opacities(model, wl, 'opacity_sampling', T_fine, log_P_fine)
compute_spectrum(planet, star, model, atmosphere, opac, wl, spectrum_type='transmission')
```

`create_planet` requires at least one of `mass`, `gravity`, or `log_g`. Radius is the **second positional** argument (`R_p` in metres), not `r_planet=`.

## Copy-paste validation snippet

Copy this block, then change planet/star numbers and species. Do not rename the functions or invent extra kwargs.

```python
import os
import numpy as np
from POSEIDON.core import (
    create_star, create_planet, define_model, make_atmosphere,
    read_opacities, compute_spectrum, wl_grid_constant_R,
)
from POSEIDON.constants import R_Sun, R_J, M_J

R_s = 0.87 * R_Sun
T_s = 5079.0
log_g_s = 4.56
Met_s = -0.04
star = create_star(R_s, T_s, log_g_s, Met_s)

planet_name = 'HAT-P-26b'
R_p = 0.63 * R_J
M_p = 0.07 * M_J
T_eq = 1043.8
planet = create_planet(planet_name, R_p, mass=M_p, T_eq=T_eq)

model = define_model(
    'validation', ['H2', 'He'], ['H2O', 'CH4'],
    PT_profile='isotherm', cloud_model='cloud-free',
)

wl = wl_grid_constant_R(0.8, 5.0, 200)
P = np.logspace(np.log10(100.0), np.log10(1.0e-6), 50)
P_ref = 10.0
R_p_ref = R_p
PT_params = np.array([1000.0])
log_X_params = np.array([-3.3, -5.0])
atmosphere = make_atmosphere(
    planet, model, P, P_ref, R_p_ref, PT_params, log_X_params,
)

T_fine = np.arange(400.0, 1600.0, 50.0)
log_P_fine = np.arange(-6.0, 2.2, 0.4)
print('read_opacities start', flush=True)
opac = read_opacities(model, wl, 'opacity_sampling', T_fine, log_P_fine)
print('read_opacities done', flush=True)
spectrum = compute_spectrum(
    planet, star, model, atmosphere, opac, wl,
    spectrum_type='transmission',
)
print('spectrum shape', spectrum.shape)
print('FRAMEWORK_OK: poseidon')
```

Import-only success is not enough. Call `read_opacities` **once** per process and reuse `opac`. Keep `R<=400` and `N_layers<=50` unless a previous run already succeeded.
