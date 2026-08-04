# AdiabatClimate climate workflow

Workshop basis: `4_ClimateTutorial`, `ExtraTutorials/HabitableZone`, climate half of `5_TRAPPIST1e`.

## Constructor

```python
from photochem.clima import AdiabatClimate
from threadpoolctl import threadpool_limits

_ = threadpool_limits(limits=4)  # recommended; climate uses BLAS heavily

c = AdiabatClimate(
    "species.yaml",   # species + thermo + condensates
    "settings.yaml",  # planet mass/radius/albedo/optics
    "star.txt",       # stellar spectrum
)
```

## Building input files in-code (no workshop tree)

```python
from astropy import constants
from photochem.utils import species_file_for_climate, settings_file_for_climate
from photochem.utils import stars
import numpy as np

species_file_for_climate(
    filename="species.yaml",
    species=["H2O", "N2", "CO2"],
    condensates=["H2O", "CO2"],
)
settings_file_for_climate(
    filename="settings.yaml",
    planet_mass=float(constants.M_earth.cgs.value),
    planet_radius=float(constants.R_earth.cgs.value),
    surface_albedo=0.2,
)
wv = np.logspace(np.log10(0.1), np.log10(100), 1000) * 1e3
flux = stars.blackbody(5700.0, wv) * np.pi
stars.save_photochem_spectrum(
    wv=wv, F=flux, outputfile="star.txt",
    stellar_flux=1360.0, scale_to_planet=True,
)
```

## Surface composition units

`surface_temperature` / `RCE` take **partial pressures in dynes/cm²**. Convert from bar with `* 1e6`.

```python
import numpy as np

P_i = np.ones(len(c.species_names)) * 1e-10
P_i[c.species_names.index("H2O")] = 270.0      # ~1 ocean inventory (bar) in many tutorials
P_i[c.species_names.index("N2")] = 1.0
P_i[c.species_names.index("CO2")] = 400e-6
P_i *= 1e6

c.P_top = 1e-4 * 1e6
c.RH = np.ones(len(c.species_names)) * 0.5
c.T_trop = 215.0            # or c.solve_for_T_trop = True
T_surf = c.surface_temperature(P_i, T_guess=280.0)
```

## Radiative-convective equilibrium

```python
c.max_rc_iters = 30
c.convective_newton_step_size = 0.05  # ~0.05 is typical
T_surf = c.surface_temperature(P_i, T_guess=300.0)
converged = c.RCE(P_i, c.T_surf, c.T, c.convecting_with_below)
print("T_surf", c.T_surf, "converged", converged)
print("FRAMEWORK_OK: photochem")
```

## Agent notes

- Climate steps are valid Photochem usage; still emit `FRAMEWORK_OK: photochem` after a successful `surface_temperature` or `RCE`.
- Prefer writing generated YAML/flux files into the experiment working directory (or a temp dir), not into site-packages.
- Cap threads with `threadpool_limits` to avoid oversubscription in shared executors.
