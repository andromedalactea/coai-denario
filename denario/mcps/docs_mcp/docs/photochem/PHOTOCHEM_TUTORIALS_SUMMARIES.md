# Photochem docs for AI routing

Use this file as lightweight routing context before opening a full Photochem document.
All linked files are intended for MCP retrieval with `framework="photochem"`.

**Important:** Photochem is a different package from VULCAN. Prefer Photochem when the
research text requires Photochem / `EvoAtmosphere` / Zahnle Earth networks. Do **not**
use VULCAN docs as a substitute for Photochem API guidance.

## Official resources

- Photochem package (Nicholas Wogan): install via `conda install -c conda-forge photochem`
- Workshop tutorials (primary source for these docs):
  <https://github.com/Nicholaswogan/UofA_Photochem_Workshop>
- Companion data package: `photochem_clima_data` (provides `DATA_DIR`, cross sections,
  `zahnle_earth.yaml` reaction mechanism)

## Correct public Python API (do not invent names)

```python
from photochem import EvoAtmosphere, zahnle_earth, DATA_DIR
# Optional climate:
from photochem.clima import AdiabatClimate
# Data package (always installed with photochem):
from photochem_clima_data import DATA_DIR as CLIMA_DATA_DIR
```

**Invalid / hallucinated imports (will fail):**
- `from photochem import Photochem` — there is no `Photochem` class
- `from photochem import Atmosphere` — there is no `Atmosphere` class
- `from photochem.atmosphere import Atmosphere` — module does not exist

Success sentinel for Denario runs: print `FRAMEWORK_OK: photochem` only after a real
`find_steady_state()` (or equivalent robust integration) succeeds.

---

## 1. [Photochem overview and quickstart](photochem_overview_and_quickstart.md)

- **document_id:** `photochem_overview_and_quickstart`
- **What it covers:** what Photochem is, install, correct imports, four input files,
  minimal Modern-Earth steady-state run, `FRAMEWORK_OK` pattern.
- **Read this when:** planning or debugging any Photochem step for the first time.

## 2. [Modern Earth photochemistry](photochem_modern_earth.md)

- **document_id:** `photochem_modern_earth`
- **What it covers:** `EvoAtmosphere` workflow from the UofA workshop Modern Earth
  tutorial — initialize, integrate, change fluxes, production/loss, write atmosphere
  output.
- **Read this when:** simulating Earth-like N2–O2 atmospheres or biosignature /
  technosignature flux anomalies.

## 3. [Inputs, settings, boundary conditions, outputs](photochem_inputs_settings_boundaries.md)

- **document_id:** `photochem_inputs_settings_boundaries`
- **What it covers:** reaction YAML, settings YAML, stellar flux file, atmosphere
  txt, lower BCs (`press` / `flux`), eddy diffusion, `out2atmosphere_txt`.
- **Read this when:** building custom atmospheres or fixing BC / file-format errors.

## 4. [Model data and cross sections](photochem_model_data.md)

- **document_id:** `photochem_model_data`
- **What it covers:** `photochem_clima_data.DATA_DIR`, copying/modifying xsections,
  pointing `EvoAtmosphere(..., data_dir=...)` at a custom data tree.
- **Read this when:** custom photolysis rates or engineered gases need modified
  cross sections.

## 5. [Climate coupling (AdiabatClimate)](photochem_climate.md)

- **document_id:** `photochem_climate`
- **What it covers:** `AdiabatClimate`, RCE, writing `atmosphere_init.txt` for
  photochemistry (TRAPPIST-1e workshop pattern).
- **Read this when:** the step needs T–P structure from climate before kinetics.

## 6. [TRAPPIST-1e / rocky exoplanet pattern](photochem_trappist1e.md)

- **document_id:** `photochem_trappist1e`
- **What it covers:** coupled climate + photochemistry for an M-dwarf rocky world,
  CH4 flux diagnostics, haze production.
- **Read this when:** modeling inhabited rocky exoplanets around M/K dwarfs.

## 7. [Gas giants extension](photochem_gas_giants.md)

- **document_id:** `photochem_gas_giants`
- **What it covers:** `photochem.extensions.gasgiants.EvoAtmosphereGasGiant`,
  metallicity / C/O init, WASP-39b-style workflow.
- **Read this when:** hot-Jupiter / brown-dwarf photochemistry is required.
