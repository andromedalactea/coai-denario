# Photochem climate coupling (AdiabatClimate)

Source: [UofA Photochem Workshop — 4_ClimateTutorial](https://github.com/Nicholaswogan/UofA_Photochem_Workshop/tree/main/4_ClimateTutorial)
and TRAPPIST-1e tutorial climate step.

## Import

```python
from photochem.clima import AdiabatClimate
from threadpoolctl import threadpool_limits
_ = threadpool_limits(limits=4)
```

## Initialize

```python
c = AdiabatClimate(
    "input/species_climate.yaml",
    "input/settings_climate.yaml",
    "stellar_flux.txt",
)
```

## Surface pressures and RCE

Surface partial pressures are typically set in **bars**, then converted to
dyn/cm² (`* 1e6`) for the climate solver:

```python
import numpy as np

P_i = np.ones(len(c.species_names)) * 1e-10
P_i[c.species_names.index("H2O")] = 270      # large water reservoir (bars)
P_i[c.species_names.index("N2")] = P_N2
P_i[c.species_names.index("CO2")] = P_CO2
P_i[c.species_names.index("CH4")] = P_CH4
P_i *= 1e6

c.RH = np.ones(len(c.species_names)) * 0.5
c.P_top = 1e-5 * 1e6
c.max_rc_iters = 30
c.convective_newton_step_size = 0.05
c.solve_for_T_trop = True
c.T_trop = c.rad.skin_temperature(0.3)
c.surface_temperature(P_i, T_guess=300)
converged = c.RCE(P_i, c.T_surf, c.T, c.convecting_with_below)
```

## Hand off to photochemistry

```python
eddy = 1e5  # cm^2/s example
c.out2atmosphere_txt(
    "atmosphere_init.txt",
    eddy=np.ones(c.z.shape[0]) * eddy,
    overwrite=True,
)
```

Then initialize `EvoAtmosphere` with that atmosphere file as the fourth argument.

## When climate is optional

For many Denario photochem steps, a prescribed T/P + Kzz atmosphere file is
enough. Use `AdiabatClimate` when the science question depends on
self-consistent surface temperature / RCE under a chosen composition.
