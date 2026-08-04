# Photochem overview and quickstart

Source basis: [Nicholaswogan/photochem](https://github.com/Nicholaswogan/photochem) and the [UofA Photochem Workshop](https://github.com/Nicholaswogan/UofA_Photochem_Workshop).

## What Photochem is

Photochem is a **1-D photochemistry and climate** toolkit for planetary atmospheres (Earth-like, rocky exoplanets, and gas-giant extensions). Core Python entry points:

| Module | Class / symbol | Role |
|--------|----------------|------|
| `photochem` | `EvoAtmosphere` | Photochemical kinetics / steady state |
| `photochem.clima` | `AdiabatClimate` | Climate / RCE / surface temperature |
| `photochem.equilibrate` | `ChemEquiAnalysis` | Chemical equilibrium analysis |
| `photochem` | `zahnle_earth` | Path to default Zahnle Earth reaction YAML |
| `photochem_clima_data` | `DATA_DIR` | Cross sections, mechanisms, thermo data |

Photochem is **not** VULCAN. Prefer Photochem when the research goal names Photochem (or asks for `EvoAtmosphere` / `AdiabatClimate`).

## COAI environment (agents)

In COAI, Photochem is already installed in the **shared virtualenv**. Agents must:

```python
import photochem
from photochem import EvoAtmosphere
from photochem.clima import AdiabatClimate
```

- Do **not** run `conda create` / `conda install photochem`.
- Do **not** invent a custom 1-D photochemical integrator if `import photochem` works.
- Prefer `matplotlib` with `Agg` backend for headless plotting.

## Minimal photochemistry sketch

```python
import photochem
from photochem import EvoAtmosphere

pc = EvoAtmosphere(
    photochem.zahnle_earth,   # reactions + thermo
    "settings.yaml",          # planet / grid / BCs
    "Sun_now.txt",            # stellar UV/optical flux
    "atmosphere.txt",         # T, Kzz, initial mix
)
pc.var.verbose = 0
pc.var.atol = 1e-23
converged = pc.find_steady_state()
surf, top = pc.gas_fluxes()
print("converged", converged, "CH4 surface flux", surf.get("CH4"))
print("FRAMEWORK_OK: photochem")
```

`FRAMEWORK_OK: photochem` is valid only after a **real** Photochem call succeeds (steady-state convergence, climate `surface_temperature`/`RCE`, or another documented solver call)—not after import alone.

## Minimal climate sketch

```python
import numpy as np
from photochem.clima import AdiabatClimate

c = AdiabatClimate("species.yaml", "settings.yaml", "star.txt")
P_i = np.ones(len(c.species_names)) * 1e-10
P_i[c.species_names.index("N2")] = 1.0
P_i[c.species_names.index("H2O")] = 270.0
P_i[c.species_names.index("CO2")] = 400e-6
P_i *= 1e6  # bar -> dynes/cm^2
T_surf = c.surface_temperature(P_i, T_guess=280.0)
print("T_surf", T_surf)
print("FRAMEWORK_OK: photochem")
```

## Template input locations (COAI)

Useful starting files (copy into the working directory; do not rely on cwd being the package root):

- Upstream examples: `.../external/photochem/examples/ModernEarth/` (`settings.yaml`, `Sun_now.txt`, `atmosphere.txt`)
- Workshop Modern Earth: `.../external/UofA_Photochem_Workshop/3_ModernEarthPhotochemistry/input/`
- Runtime path may also be exposed as env `PHOTOCHEM_EXAMPLES_DIR` (ModernEarth directory).

Reaction mechanism: use `photochem.zahnle_earth` (package path) unless the step builds a custom YAML via `photochem.utils.zahnle_rx_and_thermo_files`.
