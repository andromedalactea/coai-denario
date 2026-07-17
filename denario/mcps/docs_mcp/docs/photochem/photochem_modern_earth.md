# Modern Earth photochemistry

Source: [UofA Photochem Workshop — 3_ModernEarthPhotochemistry](https://github.com/Nicholaswogan/UofA_Photochem_Workshop/tree/main/3_ModernEarthPhotochemistry).

## Goal

Initialize an Earth-like atmosphere with `EvoAtmosphere`, integrate to steady
state, change surface methane flux, and diagnose production/loss.

## Initialize

```python
from photochem import EvoAtmosphere, zahnle_earth

pc = EvoAtmosphere(
    zahnle_earth,          # or "zahnle_earth.yaml" if a local copy is provided
    "input/settings.yaml",
    "input/Sun_now.txt",
    "input/atmosphere.txt",
)
pc.var.verbose = 0
pc.var.atol = 1e-23
```

Inspect species and state:

```python
print(pc.dat.species_names)
print(pc.var.temperature)
print(pc.wrk.usol.shape)  # molecules/cm^3
```

## Integrate to steady state

```python
converged = pc.find_steady_state()
print("converged:", converged)
```

Or with a custom loop that can plot intermediate states:

```python
def find_steady_state(pc):
    pc.initialize_robust_stepper(pc.wrk.usol)
    while True:
        for _ in range(10):
            give_up, converged = pc.robust_step()
            if give_up or converged:
                return converged
        if give_up or converged:
            return converged
```

## Change lower boundary flux

```python
pc.set_lower_bc("CH4", bc_type="flux", flux=1e9)  # molecules/cm^2/s
converged = pc.find_steady_state()
surf, top = pc.gas_fluxes()
print(surf["CH4"])
```

## Production and loss of a species

```python
pl = pc.production_and_loss("CH4", pc.wrk.usol)
print(pl.loss_rx[:3])
print(pl.integrated_loss[:3])

sol = pc.mole_fraction_dict()
# sol["pressure"] is typically dyn/cm^2; divide by 1e6 for bar
```

## Write / reload atmosphere

```python
pc.out2atmosphere_txt("atmosphere_out.txt", overwrite=True)
```

The written file can reinitialize a later `EvoAtmosphere` call as the fourth
argument (atmosphere txt).

## Typical Modern Earth species of interest

`H2O`, `N2`, `O2`, `CO2`, `O3`, `CH4`, condensed water aerosol `H2Oaer`, plus
many intermediates in the Zahnle Earth network.

## Denario / COAI expectations

- Save vertical profiles (P, T, key VMRs) to `data/` as `.npz` / `.txt` for POSEIDON.
- Print key column abundances and surface fluxes to stdout for the researcher.
- Print `FRAMEWORK_OK: photochem` only after `find_steady_state()` returns True
  (or after a documented successful robust integration).
