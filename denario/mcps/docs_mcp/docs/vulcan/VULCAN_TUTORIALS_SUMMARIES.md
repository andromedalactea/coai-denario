# VULCAN docs for AI routing

Use this file as lightweight routing context before opening a full Vulcan document.
All linked files are intended for MCP retrieval with `framework="vulcan"`.

## Official resources status

- Main project README: <https://github.com/exoclime/VULCAN/blob/master/README.md>
- Project wiki: <https://github.com/exoclime/VULCAN/wiki>
- A PROTEUS-hosted VULCAN docs site appears in search results (`proteus-framework.org/VULCAN`), but it was not reachable from this environment at generation time.

---

## 1. [VULCAN overview and quickstart](vulcan_overview_and_quickstart.md)

- **document_id:** `vulcan_overview_and_quickstart` (or `vulcan_overview_and_quickstart.md`)
- **What it covers:** project purpose, requirements, FastChem compile step, first run, and first plotting command.
- **Read this when:** you need initial setup/run commands or a high-level orientation.

## 2. [VULCAN structure and configuration guide](vulcan_structure_and_configuration.md)

- **document_id:** `vulcan_structure_and_configuration` (or `vulcan_structure_and_configuration.md`)
- **What it covers:** repository layout, core modules, `vulcan_cfg.py` role, atmosphere/chemistry inputs.
- **Read this when:** you need to map model behavior to source files and configuration knobs.

## 3. [VULCAN inputs, networks, boundary conditions, outputs](vulcan_inputs_networks_boundaries_outputs.md)

- **document_id:** `vulcan_inputs_networks_boundaries_outputs` (or `vulcan_inputs_networks_boundaries_outputs.md`)
- **What it covers:** input file formats, network editing workflow, boundary condition modes, output reading.
- **Read this when:** you are debugging model physics inputs or modifying chemistry networks.

## 4. [cfg_examples README](cfg_examples_readme.md)

- **document_id:** `cfg_examples_readme` (or `cfg_examples_readme.md`)
- **What it covers:** upstream guidance on using cfg examples by renaming to `vulcan_cfg.py`.

## 5. [VULCAN cfg_examples index](cfg_examples_index.md)

- **document_id:** `cfg_examples_index` (or `cfg_examples_index.md`)
- **What it covers:** how `cfg_examples` is organized and what each sample targets.
- **Read this when:** you need to choose a starting config template.

## 6. [cfg_Earth sample](cfg_earth.md)

- **document_id:** `cfg_earth` (or `cfg_earth.md`)
- **What it covers:** Earth-like photochemistry setup, lower boundary forcing, condensation + sulfur/water treatment.

## 7. [cfg_HD189 sample](cfg_hd189.md)

- **document_id:** `cfg_hd189` (or `cfg_hd189.md`)
- **What it covers:** HD 189733b hot-Jupiter photochemistry baseline.

## 8. [cfg_HD209 sample](cfg_hd209.md)

- **document_id:** `cfg_hd209` (or `cfg_hd209.md`)
- **What it covers:** HD 209458b hot-Jupiter photochemistry baseline.

## 9. [cfg_Jupiter sample](cfg_jupiter.md)

- **document_id:** `cfg_jupiter` (or `cfg_jupiter.md`)
- **What it covers:** Jupiter-oriented low-temperature network and condensation setup.

## 10. [vulcan_cfg_Earth.py sample](vulcan_cfg_earth.md)

- **document_id:** `vulcan_cfg_earth` (or `vulcan_cfg_earth.md`)
- **What it covers:** Python config variant for Earth with additional modern options.

## 11. [vulcan_cfg_HD189.py sample](vulcan_cfg_hd189.md)

- **document_id:** `vulcan_cfg_hd189` (or `vulcan_cfg_hd189.md`)
- **What it covers:** Python config variant for HD 189733b with solver and diffusion options.

## 12. [vulcan_cfg_Jupiter.py sample](vulcan_cfg_jupiter.md)

- **document_id:** `vulcan_cfg_jupiter` (or `vulcan_cfg_jupiter.md`)
- **What it covers:** Python config variant for Jupiter with condensation/cold-trap controls.
