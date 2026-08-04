# Photochem docs for AI routing

Use this file as lightweight routing context before opening a full Photochem document.
All linked files are intended for MCP retrieval with `framework="photochem"`.

## Official resources

- Photochem repo: <https://github.com/Nicholaswogan/photochem>
- Data package: <https://github.com/Nicholaswogan/photochem_clima_data>
- Workshop tutorials: <https://github.com/Nicholaswogan/UofA_Photochem_Workshop>
- COAI runtime note: agents use the **shared pip venv** (`import photochem`). Do **not** `conda activate` a separate Photochem env.

---

## 1. [Photochem overview and quickstart](photochem_overview_and_quickstart.md)

- **document_id:** `photochem_overview_and_quickstart`
- **What it covers:** what Photochem is, import surface, four-file `EvoAtmosphere` init, climate vs photochemistry modules, COAI `FRAMEWORK_OK` contract.
- **Read this when:** first orientation or planning any Photochem step.

## 2. [EvoAtmosphere photochemistry workflow](photochem_evoatmosphere_workflow.md)

- **document_id:** `photochem_evoatmosphere_workflow`
- **What it covers:** Modern-Earth-style API: init, `dat`/`var`/`wrk`, `find_steady_state` / `robust_step`, boundary conditions, `gas_fluxes`, production/loss, `out2atmosphere_txt`.
- **Read this when:** terrestrial / Archean / NCHO photochemistry kinetics.

## 3. [AdiabatClimate climate workflow](photochem_climate_adiabat.md)

- **document_id:** `photochem_climate_adiabat`
- **What it covers:** `AdiabatClimate` init, surface partial pressures (dynes/cm²), `surface_temperature`, RCE, helpers `species_file_for_climate` / `settings_file_for_climate`.
- **Read this when:** surface temperature, habitable-zone, or climate-only steps.

## 4. [Inputs, networks, and model data](photochem_inputs_networks_data.md)

- **document_id:** `photochem_inputs_networks_data`
- **What it covers:** `settings.yaml`, atmosphere.txt, stellar flux, `zahnle_earth` / custom reaction YAML, `photochem_clima_data.DATA_DIR`, custom `data_dir=`.
- **Read this when:** building or debugging input files / chemistry networks.

## 5. [Gas giants extension](photochem_gas_giants.md)

- **document_id:** `photochem_gas_giants`
- **What it covers:** `photochem.extensions.gasgiants.EvoAtmosphereGasGiant`, `zahnle_rx_and_thermo_files`, metallicity / equilibrium coupling.
- **Read this when:** hot Jupiter / brown dwarf photochemistry (e.g. WASP-39b SO₂).

## 6. [Coupled climate + photochemistry (TRAPPIST-1e pattern)](photochem_trappist1e_coupled.md)

- **document_id:** `photochem_trappist1e_coupled`
- **What it covers:** climate first → photochemistry with shared surface pressures; TOA pressure updates.
- **Read this when:** rocky exoplanet scenarios that need both climate and kinetics.

## 7. [COAI runtime and agent contract](photochem_coai_runtime.md)

- **document_id:** `photochem_coai_runtime`
- **What it covers:** shared venv, `LD_LIBRARY_PATH`, example paths, shadowing pitfalls, `FRAMEWORK_OK: photochem`, no conda mid-run.
- **Read this when:** import / library-path failures or writing engineer step success criteria.
