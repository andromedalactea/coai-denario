# VULCAN overview and quickstart

Source basis: VULCAN upstream README (<https://github.com/exoclime/VULCAN/blob/master/README.md>).

## What VULCAN is

VULCAN is a photochemical kinetics code for exoplanet atmospheres. It can evolve
atmospheric chemistry in time and uses FastChem to initialize chemical
equilibrium states.

Theory references from the upstream README:

- Tsai et al. 2021 (photochemistry)
- Tsai et al. 2017 (without photochemistry)

## Requirements

- Python environment with scientific packages (`numpy`, `scipy`, `sympy`,
  `matplotlib`, optional `Pillow`).
- A C++ compiler (for compiling embedded FastChem).

## Quickstart workflow

1. Compile FastChem:

```bash
cd fastchem_vulcan
make
```

2. Run VULCAN from repo root:

```bash
python vulcan.py
```

3. Plot output:

```bash
cd plot_py
python plot_vulcan.py ../output/HD189.vul H2O,CH4,CO,CO2,NH3,HCN hd189
```

## First parameters users usually edit

The primary control file is `vulcan_cfg.py`.

Common first edits in upstream examples:

- `const_Kzz` (vertical mixing strength)
- `C_H` and other elemental abundance entries
- `use_live_plot` (toggle interactive plotting)
