# VULCAN structure and configuration guide

Source basis: VULCAN upstream README (<https://github.com/exoclime/VULCAN/blob/master/README.md>).

## Repository structure (high-signal map)

- `vulcan.py`: top-level runner.
- `vulcan_cfg.py`: main configuration file for a run.
- `build_atm.py`: atmosphere construction and initialization logic.
- `op.py`: numerical operations and ODE solving logic.
- `store.py`: main classes and state containers.
- `make_chem_funs.py`: generates chemistry functions from network files.
- `chem_funs.py`: generated reaction source/sink and Jacobian functions.
- `thermo/`: thermodynamic and network data.
- `atm/`: atmospheric profile files, stellar flux, and boundary-condition files.
- `output/`: produced `.vul` files.
- `plot_py/`: plotting scripts.

## Practical configuration workflow

1. Start from a known-good config (`cfg_examples`).
2. Copy/rename the chosen file as `vulcan_cfg.py`.
3. Verify:
   - network file path,
   - atmosphere profile path,
   - stellar flux path,
   - boundary-condition options.
4. Run `python vulcan.py`.
5. Inspect convergence and output plots.

## Core configuration dimensions

- **Composition and chemistry:** `atom_list`, `use_solar`, elemental abundances,
  `ini_mix`.
- **Radiative/photochemical inputs:** `use_photo`, stellar geometry parameters,
  cross-section species, scattering species.
- **Vertical transport:** `Kzz_prof`, `use_moldiff`, optional `use_vz`.
- **Atmosphere grid:** `nz`, `P_b`, `P_t`, `atm_type`, TP profile source.
- **Boundary conditions:** top/bottom flux toggles and fixed lower-boundary
  species.
- **Numerical solver:** `ode_solver`, tolerances, time stepping controls.
