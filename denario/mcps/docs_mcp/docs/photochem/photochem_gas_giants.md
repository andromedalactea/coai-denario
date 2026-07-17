# Photochem gas giants extension

Source: [UofA Photochem Workshop — ExtraTutorials/GasGiantsAndBrownDwarfs](https://github.com/Nicholaswogan/UofA_Photochem_Workshop/tree/main/ExtraTutorials/GasGiantsAndBrownDwarfs)
(WASP-39b SO2 example following Tsai et al. 2023).

## When to use

Hot Jupiters / brown dwarfs where metallicity and deep equilibrium chemistry
matter. For Earth-like / rocky cases, use plain `EvoAtmosphere` instead.

## Trim reaction + thermo files

```python
from photochem.utils import zahnle_rx_and_thermo_files

zahnle_rx_and_thermo_files(
    atoms_names=["H", "He", "N", "O", "C", "S"],
    rxns_filename="photochem_rxns.yaml",
    thermo_filename="photochem_thermo.yaml",
    remove_reaction_particles=True,
)
# If sulfur chemistry prevents convergence, exclude S3/S4/S8/S8aer or drop "S".
```

## Initialize gas-giant model

```python
from photochem.extensions import gasgiants
from astropy import constants

pc = gasgiants.EvoAtmosphereGasGiant(
    "photochem_rxns.yaml",
    "WASP39b_flux.txt",
    planet_mass_grams,
    planet_radius_cm,
    solar_zenith_angle=83,
    thermo_file="photochem_thermo.yaml",
)
```

## Equilibrium PT initialization

```python
pc.initialize_to_climate_equilibrium_PT(P, T, Kzz, metallicity=10.0, CtoO=1.0)
pc.initialize_robust_stepper(pc.wrk.usol)
# then robust_step / find_steady_state
sol = pc.return_atmosphere()
soleq = pc.return_atmosphere(equilibrium=True)
```

## Denario notes

- Gas-giant runs are heavier; start with fewer atoms and coarser grids.
- Still print `FRAMEWORK_OK: photochem` only after a successful steady-state
  integration (not after equilibrium init alone).
