# vulcan_cfg_HD189.py sample

Source: <https://raw.githubusercontent.com/shami-EEG/VULCAN/master/cfg_examples/vulcan_cfg_HD189.py>

## Scenario intent

Python config variant for HD 189733b with modern options and a solar-abundance
default.

## High-signal settings

- **Abundances:** `use_solar=True`
- **Network:** `thermo/NCHO_photo_network.txt`
- **Atmosphere:** `atm/atm_HD189_Kzz.txt`
- **Diffusion options:** includes `use_vm_mol` toggle
- **Convergence controls:** includes `conver_ignore` list support
- **Condensation:** disabled by default in this sample

## When to use this sample

Use this for HD 189733b runs when you want the newer Python config layout and
updated solver/diffusion switches.
