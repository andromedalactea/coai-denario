# Photochem inputs, networks, and model data

## Four photochemistry inputs

1. **Mechanism YAML** — reactions + thermodynamics. Default Earth network path: `photochem.zahnle_earth` (inside `photochem_clima_data`). Workshop/custom networks may be generated with `photochem.utils.zahnle_rx_and_thermo_files(...)`.
2. **`settings.yaml`** — atmosphere grid (bottom/top/layers), planet mass/radius/albedo/zenith angle, water/rainout options, particles, **boundary-conditions** list.
3. **Stellar flux file** — wavelength vs flux (Photochem spectrum format; workshop `Sun_now.txt` or `stars.save_photochem_spectrum`).
4. **`atmosphere.txt`** — vertical profiles: temperature, eddy diffusion (`Kzz`), initial gas concentrations.

Species not listed under `boundary-conditions` default to **zero-flux** top and bottom boundaries.

Example lower BC snippet:

```yaml
boundary-conditions:
- name: H2O
  lower-boundary: {type: press, press: 270.0e6}  # dynes/cm^2
```

## Runtime BC changes

After init, prefer API calls over hand-editing YAML mid-run:

```python
pc.set_lower_bc("CH4", bc_type="flux", flux=1e11)
pc.set_lower_bc("N2", bc_type="press", press=1.0 * 1e6)
```

## Reaction rate edits

Elementary/falloff rates live in the mechanism YAML (`k = A T^b exp(-Ea/T)` style). Change the YAML and **re-initialize** `EvoAtmosphere`; do not patch compiled internals.

## `photochem_clima_data`

```python
from photochem_clima_data import DATA_DIR
print(DATA_DIR)  # cross sections, reaction mechanisms, etc.
```

To modify cross sections / data:

1. `shutil.copytree(DATA_DIR, "data_copy")`
2. Edit files under `data_copy`
3. Pass `data_dir="data_copy"` to `EvoAtmosphere(...)`

## Custom networks from Zahnle

```python
from photochem.utils import zahnle_rx_and_thermo_files

zahnle_rx_and_thermo_files(
    atoms_names=["H", "N", "O", "C"],
    rxns_filename="zahnle_HNOC.yaml",
    thermo_filename="zahnle_HNOC_thermo.yaml",  # if required by your version/workflow
)
```

Gas-giant tutorials often pass `remove_reaction_particles=True` and may `exclude_species` (e.g. heavy sulfur condensates) to improve convergence.

## Units cheat sheet

| Quantity | Typical unit in Photochem |
|----------|---------------------------|
| Pressure in BC / climate `P_i` | dynes/cm² (`bar * 1e6`) |
| Number density `usol` | molecules/cm³ |
| Flux BC / `gas_fluxes` | molecules/cm²/s |
| Eddy diffusion `Kzz` | cm²/s |
| Temperature | K |
| Length / altitude in settings | cm |
