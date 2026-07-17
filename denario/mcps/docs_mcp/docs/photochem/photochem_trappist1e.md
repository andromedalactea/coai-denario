# TRAPPIST-1e / rocky exoplanet photochemistry pattern

Source: [UofA Photochem Workshop — 5_TRAPPIST1e](https://github.com/Nicholaswogan/UofA_Photochem_Workshop/tree/main/5_TRAPPIST1e).

## Scenario

Archean-Earth-like atmosphere (N2–CO2–CH4) around an M-dwarf, with possible
methane-producing biology. Couple climate + photochemistry to answer:

1. Global-mean surface temperature for assumed composition
2. Surface CH4 flux needed to sustain prescribed CH4 (compare to modern Earth
   ~1e11 molecules/cm²/s)
3. Main CH4 destruction paths
4. Hydrocarbon haze production rate vs Titan (~1e-14 g/cm²/s)

## Coupled workflow (condensed)

```python
from photochem import EvoAtmosphere
from photochem.clima import AdiabatClimate

# 1) Climate RCE → atmosphere_init.txt (see photochem_climate.md)
# 2) Photochemistry:
pc = EvoAtmosphere(
    "zahnle_HNOC.yaml",                 # H/N/O/C network for this tutorial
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
pl = pc.production_and_loss("CH4", pc.wrk.usol)
```

## Tips for Denario agents

- Prefer **documented** networks (`zahnle_earth` or tutorial-generated YAML)
  over inventing reaction lists.
- Print CH4 surface flux, top-3 loss reactions, and haze diagnostics to stdout.
- Export P–T–composition profiles for POSEIDON transmission/emission.
- Print `FRAMEWORK_OK: photochem` only after steady state succeeds.
