# Coupled climate + photochemistry (TRAPPIST-1e pattern)

Workshop basis: `5_TRAPPIST1e`.

## Recommended order

1. **Climate** with `AdiabatClimate` → surface temperature / RCE for assumed surface partial pressures (N₂, CO₂, CH₄, H₂O, …).
2. **Photochemistry** with `EvoAtmosphere` using the **same** surface pressures as lower BCs, often with a higher TOA (lower pressure) than the climate grid.

## Climate half (sketch)

```python
from photochem.clima import AdiabatClimate
import numpy as np

c = AdiabatClimate(
    "input/species_climate.yaml",
    "input/settings_climate.yaml",
    "TRAPPIST1e_stellar_flux.txt",
)
P_i = np.ones(len(c.species_names)) * 1e-10
P_i[c.species_names.index("H2O")] = 270.0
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
c.surface_temperature(P_i, T_guess=300.0)
converged = c.RCE(P_i, c.T_surf, c.T, c.convecting_with_below)
```

## Photochemistry half (sketch)

```python
from photochem import EvoAtmosphere

pc = EvoAtmosphere(
    "zahnle_HNOC.yaml",
    "input/settings_photochemistry.yaml",
    "TRAPPIST1e_stellar_flux.txt",
    "atmosphere_init.txt",
)
pc.var.verbose = 0
pc.var.atol = 1e-23
pc.var.upwind_molec_diff = True

pc.set_lower_bc("N2", bc_type="press", press=P_N2 * 1e6)
pc.set_lower_bc("CO2", bc_type="press", press=P_CO2 * 1e6)
pc.set_lower_bc("CH4", bc_type="press", press=P_CH4 * 1e6)
pc.update_vertical_grid(TOA_pressure=1e-7 * 1e6)

converged = pc.find_steady_state()
surf, top = pc.gas_fluxes()
# e.g. CH4 flux needed to sustain prescribed surface mixing ratio
print("FRAMEWORK_OK: photochem")
```

## Agent planning tips

- Keep climate and photochemistry **input files separate** (`settings_climate.yaml` vs `settings_photochemistry.yaml`).
- Pass surface pressures consistently (bar in science text; dynes/cm² into Photochem).
- If the step asks for both T_surf and a kinetic flux/mixing ratio, require both solver successes before `FRAMEWORK_OK: photochem`.
