# Photochem inputs, settings, boundary conditions, outputs

Source: UofA Photochem Workshop Modern Earth + package examples
(`photochem-src/examples/ModernEarth/settings.yaml`).

## Reaction mechanism YAML

Bundled Earth mechanism path:

```python
from photochem import zahnle_earth
print(zahnle_earth)  # .../reaction_mechanisms/zahnle_earth.yaml
```

Reactions include elementary and falloff kinetics with Arrhenius forms
\(k = A T^b \exp(-E_a/T)\). To change rates or add species, edit a **copy** of
the YAML and pass that path as the first `EvoAtmosphere` argument.

## Settings YAML (high level)

Typical keys (see Modern Earth `settings.yaml`):

- `atmosphere-grid`: `bottom`, `top` (cm), `number-of-layers`
- `planet`: `planet-mass` (g), `planet-radius` (cm), `surface-albedo`,
  `solar-zenith-angle`, hydrogen escape, water rainout / relative humidity
- `particles`: condensates (e.g. `H2Oaer`)
- `boundary-conditions`: per-species lower/upper BCs

Example lower pressure BC for water (dyn/cm²):

```yaml
boundary-conditions:
- name: H2O
  lower-boundary: {type: press, press: 270.0e6}
```

Species omitted from boundary-conditions default to **zero-flux** at top and
bottom.

## Runtime BC helpers

Prefer setting BCs in code after init when exploring fluxes:

```python
pc.set_lower_bc("CH4", bc_type="flux", flux=1e10)       # molecules/cm^2/s
pc.set_lower_bc("N2", bc_type="press", press=0.78e6)    # dyn/cm^2
pc.set_lower_bc("CO2", bc_type="press", press=4e-4*1e6)
```

Unit reminder: **1 bar = 1e6 dyn/cm²**.

## Stellar flux file

Text file with wavelength and flux suitable for photolysis (workshop uses
`Sun_now.txt`; TRAPPIST tutorial builds a custom M-dwarf spectrum). Wrong
wavelength units or zero UV will break photochemistry.

## Atmosphere input / output txt

Input atmosphere file supplies the vertical structure and initial composition.
After a run:

```python
pc.out2atmosphere_txt("atmosphere_out.txt", overwrite=True)
```

Climate → photochemistry handoff (workshop):

```python
# from AdiabatClimate instance `c`:
c.out2atmosphere_txt("atmosphere_init.txt", eddy=np.ones(c.z.shape[0]) * Kzz, overwrite=True)
```

## Useful query APIs

```python
surf, top = pc.gas_fluxes()
pl = pc.production_and_loss("CH4", pc.wrk.usol)
sol = pc.mole_fraction_dict()
pc.update_vertical_grid(TOA_pressure=1e-7 * 1e6)  # raise model top (dyn/cm^2)
```

## Common failure modes

| Symptom | Likely cause |
|---------|----------------|
| ImportError for `Photochem` / `Atmosphere` | Hallucinated API — use `EvoAtmosphere` |
| Non-convergence | Bad BCs, too aggressive chemistry, need longer integrate / smaller atol |
| Missing data files | `photochem_clima_data` not installed or wrong `data_dir` |
| Pressure confusion | Forgot bar ↔ dyn/cm² conversion (`* 1e6`) |
