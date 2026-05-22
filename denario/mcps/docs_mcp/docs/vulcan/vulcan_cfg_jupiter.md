# vulcan_cfg_Jupiter.py sample

Source: <https://raw.githubusercontent.com/shami-EEG/VULCAN/master/cfg_examples/vulcan_cfg_Jupiter.py>

## Scenario intent

Python config variant for Jupiter with low-temperature network, condensation,
and cold-trap-aware controls.

## High-signal settings

- **Network:** `thermo/NCHO_photo_network_lowT_Jupiter.txt`
- **Atmosphere profile:** `atm/Jupiter_deep_top.txt`
- **Boundary conditions:** top flux enabled
- **Condensation/cold trap:** `use_condense=True`, `use_settling=True`,
  `use_ini_cold_trap=True`, `fix_species_from_coldtrap_lev=True`
- **Species focus:** condensables include water and ammonia with particle size
  and density parameters

## When to use this sample

Use as the Jupiter baseline when you need modern Python config controls for
condensation timing and cold-trap behavior.
