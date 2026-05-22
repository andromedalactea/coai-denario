# cfg_Jupiter.txt sample

Source: <https://raw.githubusercontent.com/shami-EEG/VULCAN/master/cfg_examples/cfg_Jupiter.txt>

## Scenario intent

Jupiter-focused chemistry with a low-temperature network variant, top-boundary
forcing, and condensation enabled for water and ammonia.

## High-signal settings

- **Network:** `thermo/NCHO_photo_network_lowT_Jupiter.txt`
- **Atmosphere profile:** `atm/Jupiter_vz_up_vtop5.txt`
- **Stellar/geometry:** solar flux at 5.2 AU, diurnal scaling `0.5`
- **Initialization:** `ini_mix='EQ'`, enriched carbon and nitrogen abundance
- **Boundary conditions:** top flux on, bottom flux off
- **Condensation:** enabled with settling and relax species (`H2O`, `NH3`)
- **Condensates:** includes `H2O_l_s`, `NH3_l_s` with particle parameters

## When to use this sample

Use for giant-planet low-temperature chemistry and cloud/condensation sensitivity studies.
