# Photochem model data and cross sections

Source: [UofA Photochem Workshop — ExtraTutorials/ChangingModelData](https://github.com/Nicholaswogan/UofA_Photochem_Workshop/tree/main/ExtraTutorials/ChangingModelData).

## Where the data lives

```python
from photochem_clima_data import DATA_DIR
# equivalently exposed as:
from photochem import DATA_DIR
print(DATA_DIR)
```

Contents include reaction mechanisms, photolysis `xsections/*.h5`, CIA,
Rayleigh, aerosols, and related tables.

## Cross-section HDF5 layout (example CO2)

Arrays (float32):

- `wavelengths` (nm)
- `photoabsorption`, `photodissociation`, `photoionisation` (cm²/molecule)
- group `photodissociation-qy` with per-branch quantum yields

Cross sections are assumed **zero** outside the tabulated wavelength range;
quantum yields should be **constantly extrapolated**.

## Safe modification workflow

1. Copy the full data tree:
   ```python
   import shutil, os
   from photochem_clima_data import DATA_DIR
   shutil.copytree(DATA_DIR, "./data_copy")
   ```
2. Edit files under `./data_copy` (e.g. scale `xsections/CO2.h5`).
3. Initialize Photochem with the custom tree:
   ```python
   from photochem import EvoAtmosphere, zahnle_earth
   pc = EvoAtmosphere(
       zahnle_earth,
       "input/settings.yaml",
       "input/Sun_now.txt",
       "input/atmosphere.txt",
       data_dir="data_copy",
   )
   ```

## Checks before writing a new xsection file

- Quantum yields for a wavelength should sum to ~1.
- Absorption ≥ photodissociation + photoionisation (within tolerance).
- Wavelength grids must be strictly sorted.

## When to use this in COAI / Denario

Use custom `data_dir` when the science case needs **non-standard photolysis**
for engineered gases. For standard biosignature gases (CH4, N2O, O3, …), the
default Zahnle Earth network + bundled xsections are usually enough — prefer
changing **surface fluxes / BCs** first rather than inventing cross sections.
