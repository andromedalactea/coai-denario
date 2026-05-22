# cfg_HD189.txt sample

Source: <https://raw.githubusercontent.com/shami-EEG/VULCAN/master/cfg_examples/cfg_HD189.txt>

## Scenario intent

Hot-Jupiter photochemistry setup for HD 189733b with file-based TP/Kzz profiles
and no condensation.

## High-signal settings

- **Network:** `thermo/NCHO_photo_network.txt`
- **Atmosphere profile:** `atm/atm_HD189_Kzz.txt`
- **Stellar flux:** `atm/stellar_flux/sflux-HD189_Moses11.txt`
- **Initialization:** `ini_mix='EQ'`
- **Planet parameters:** `gs=2140.`, `orbit_radius=0.03142`, `r_star=0.805`
- **Transport:** `use_Kzz=True`, `use_moldiff=True`
- **Boundary conditions:** both top and bottom boundary fluxes off
- **Condensation:** disabled

## When to use this sample

Use as the default gas-giant benchmark for HD 189733b-like runs.
