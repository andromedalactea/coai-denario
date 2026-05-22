# vulcan_cfg_Earth.py sample

Source: <https://raw.githubusercontent.com/shami-EEG/VULCAN/master/cfg_examples/vulcan_cfg_Earth.py>

## Scenario intent

Python-style Earth configuration variant with additional modern options compared
to legacy `.txt` config examples.

## Key differences vs `cfg_Earth.txt`

- Includes newer knobs such as `fastchem_met_scale`, `use_vm_mol`,
  `stop_conden_time`, `fix_species_from_coldtrap_lev`, and
  `use_ini_cold_trap`.
- Keeps Earth-focused chemistry and boundary assumptions.
- Uses condensation and settling with explicit timing controls.

## High-signal use case

Use this file as a better starting point when you want Earth-like chemistry plus
newer VULCAN configuration options in the same template.
