# VULCAN inputs, networks, boundary conditions, outputs

Source basis: VULCAN upstream README (<https://github.com/exoclime/VULCAN/blob/master/README.md>).

## Input files

Key inputs called out by upstream docs:

- Chemical network file (for example `NCHO_photo_network.txt`).
- Atmospheric profile file (pressure, temperature, optional Kzz).
- Stellar UV flux file (`atm/stellar_flux/...`).
- Thermodynamic and cross-section databases in `thermo/`.

## Chemical network customization flow

VULCAN does not hard-code all reaction functions; it generates them via
`make_chem_funs.py` into `chem_funs.py`.

Typical safe sequence:

1. Edit or replace network text file.
2. Ensure all species have required thermodynamic entries (`NASA9` files).
3. Re-run VULCAN without skipping network regeneration.
4. Inspect generated reaction/species listings and solver behavior.

## Boundary conditions

Main modes described in upstream docs:

- `use_topflux=False` and `use_botflux=False`: zero-flux boundaries.
- `use_topflux=True`: read top boundary flux file.
- `use_botflux=True`: read bottom boundary flux / deposition settings.
- Optional lower-boundary fixed mixing ratios via `use_fix_sp_bot`.

## Output and post-processing

- Primary output: `.vul` files in `output/`.
- Plot helper script: `plot_py/plot_vulcan.py`.
- Typical usage:

```bash
python plot_vulcan.py [vulcan_output] [species_csv] [plot_name] [-h]
```

- Output files are pickle-based; upstream notes that core groups are typically
  in `data['variable']`, `data['atm']`, and `data['parameter']`.
