# EvoAtmosphere photochemistry workflow

Workshop basis: `3_ModernEarthPhotochemistry` (and Archean / TRAPPIST photochemistry tutorials).

## Constructor

```python
from photochem import EvoAtmosphere
import photochem

pc = EvoAtmosphere(
    mechanism_yaml,   # e.g. photochem.zahnle_earth or custom *.yaml
    settings_yaml,    # settings.yaml
    stellar_flux_txt, # wavelength vs flux
    atmosphere_txt,   # T, eddy diffusion, initial abundances
    # optional: data_dir="path/to/modified_photochem_clima_data"
)
```

## Internal state objects

| Object | Meaning |
|--------|---------|
| `pc.dat` | Immutable-after-init data (species lists, reaction tables, …) |
| `pc.var` | Run settings that may change between integrations (`temperature`, `atol`, `verbose`, …) |
| `pc.wrk` | Working arrays during timesteps (`usol` concentrations, time `tn`, …) |

Useful probes:

```python
print(pc.dat.species_names)
print(pc.var.temperature)
print(pc.wrk.usol.shape)  # (nq, nz) molecules/cm^3
```

Typical quiet settings:

```python
pc.var.verbose = 0
pc.var.atol = 1e-23
# optional for stiff cases:
# pc.var.autodiff = True
# pc.var.upwind_molec_diff = True
```

## Time integration to steady state

Low-level:

```python
pc.initialize_robust_stepper(pc.wrk.usol)
give_up, converged = pc.robust_step()
```

High-level (preferred for agents):

```python
converged = pc.find_steady_state()
assert converged  # or handle failure explicitly
```

Full steady-state solves can take **minutes**. For smoke tests, `prep_atmosphere` + `gas_fluxes` exercises the model without a long integration; science steps should still call `find_steady_state` (or documented gas-giant equivalents) when the plan requires equilibrium chemistry.

## Boundary conditions

```python
# fixed surface flux (molecules/cm^2/s)
pc.set_lower_bc("CH4", bc_type="flux", flux=1e9)

# fixed surface pressure (dynes/cm^2); multiply bar values by 1e6
pc.set_lower_bc("CO2", bc_type="press", press=P_CO2_bar * 1e6)

pc.update_vertical_grid(TOA_pressure=1e-7 * 1e6)  # optional TOA move
```

## Diagnostics after convergence

```python
surf, top = pc.gas_fluxes()          # molecules/cm^2/s
pl = pc.production_and_loss("CH4", pc.wrk.usol)
print(pl.loss_rx[:3], pl.integrated_loss[:3])
sol = pc.mole_fraction_dict()        # includes pressure, mole fractions
pc.out2atmosphere_txt("atmosphere_out.txt", overwrite=True)
```

## Agent success contract

For a photochemistry step, print quantitative diagnostics (convergence flag, key mole fractions or fluxes, shapes), then:

```text
FRAMEWORK_OK: photochem
```

Do not print `FRAMEWORK_OK` after `import` alone, and do not replace Photochem with a hand-rolled kinetics loop when the package imports.
