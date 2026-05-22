# cfg_Earth.txt sample

Source: <https://raw.githubusercontent.com/shami-EEG/VULCAN/master/cfg_examples/cfg_Earth.txt>

## Scenario intent

Earth-like atmospheric chemistry with photochemistry enabled, explicit lower
boundary forcing, and condensation processes for water/sulfur species.

## High-signal settings

- **Network:** `thermo/SNCHO_full_photo_network.txt`
- **Atmosphere profile:** `atm/atm_Earth_Jan_Kzz.txt`
- **Stellar flux:** `atm/stellar_flux/Gueymard_solar.txt`
- **Initialization:** `ini_mix='const_mix'` with Earth-like major species.
- **Transport:** `use_Kzz=True`, `Kzz_prof='file'`, `use_moldiff=True`.
- **Boundary conditions:** bottom boundary enabled (`use_botflux=True`), with
  fixed lower-boundary species via `use_fix_sp_bot`.
- **Condensation:** enabled (`use_condense=True`, `use_settling=True`), with
  condensables including `H2O` and `H2SO4`.

## When to use this sample

Use this as a base for terrestrial photochemical experiments where lower
boundary conditions and condensate handling matter.
