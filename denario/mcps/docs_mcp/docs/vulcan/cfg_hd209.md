# cfg_HD209.txt sample

Source: <https://raw.githubusercontent.com/shami-EEG/VULCAN/master/cfg_examples/cfg_HD209.txt>

## Scenario intent

Hot-Jupiter photochemistry setup for HD 209458b with file-driven atmospheric
profiles and standard NCHO network.

## High-signal settings

- **Network:** `thermo/NCHO_photo_network.txt`
- **Atmosphere profile:** `atm/atm_HD209_Kzz.txt`
- **Stellar flux:** `atm/stellar_flux/Gueymard_solar.txt`
- **Initialization:** `ini_mix='EQ'`
- **Planet parameters:** `gs=936.`, `orbit_radius=0.04747`, `r_star=1.203`
- **Transport:** `use_Kzz=True`, `use_moldiff=True`
- **Boundary conditions:** both top and bottom boundary fluxes off
- **Condensation:** disabled

## When to use this sample

Use for HD 209458b-like baseline photochemistry and comparison against HD189
config behavior.
