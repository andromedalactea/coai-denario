# Photochem gas giants extension

Workshop basis: `ExtraTutorials/GasGiantsAndBrownDwarfs` (WASP-39b SO₂ example).

## When to use

Use `photochem.extensions.gasgiants` for **hot Jupiter / brown dwarf** photochemistry with metallicity-relative composition, not the Modern-Earth `EvoAtmosphere` four-file pattern alone.

## Build a reduced network

```python
from photochem.utils import zahnle_rx_and_thermo_files

zahnle_rx_and_thermo_files(
    atoms_names=["H", "He", "N", "O", "C", "S"],
    rxns_filename="photochem_rxns.yaml",
    thermo_filename="photochem_thermo.yaml",
    remove_reaction_particles=True,
    # exclude_species=["S3", "S4", "S8", "S8aer"],  # if sulfur stiffens the solve
)
```

## Initialize gas-giant model

```python
from astropy import constants
from photochem.extensions import gasgiants

planet_mass = 0.28 * constants.M_jup.value * 1e3   # grams
planet_radius = 1.279 * constants.R_jup.value * 1e2  # cm

pc = gasgiants.EvoAtmosphereGasGiant(
    "photochem_rxns.yaml",
    "WASP39b_flux.txt",
    planet_mass,
    planet_radius,
    solar_zenith_angle=83.0,
    thermo_file="photochem_thermo.yaml",
)
pc.gdat.verbose = False
```

Equilibrium chemistry helpers attach via `pc.gdat.gas` (`ChemEquiAnalysis`). Follow workshop cells for metallicity / deep-atmosphere initialization and steady-state integration.

## Agent notes

- Prefer documented gas-giant APIs over forcing a terrestrial `settings.yaml` onto a hot Jupiter.
- Convergence issues: reduce sulfur particle chemistry, loosen tolerances carefully, and print `give_up`/`converged` diagnostics.
- Emit `FRAMEWORK_OK: photochem` only after a successful gas-giant Photochem solve (not after network file generation alone).
