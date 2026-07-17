# Photochem overview and quickstart

Source basis: [UofA Photochem Workshop](https://github.com/Nicholaswogan/UofA_Photochem_Workshop)
(Installation + Modern Earth tutorials) and the Photochem package README
(Nicholas Wogan / conda-forge `photochem`).

## What Photochem is

Photochem is a **1-D photochemical and climate model** for planetary atmospheres.
Given stellar UV flux, temperature/eddy structure, reaction network, and boundary
conditions, it finds **steady-state chemical composition** or evolves atmospheres
in time. It is **not** VULCAN; do not mix their APIs.

Cite when used in papers: Wogan et al. (2023) / Wogan et al. (2024) as listed in
the upstream README.

## Install (already preferred path)

```bash
conda install -c conda-forge photochem
# or, in the project venv after build:
python -m pip install photochem
```

This pulls in **`photochem_clima_data`**, which ships reaction mechanisms,
photolysis cross sections, and related tables via `DATA_DIR`.

Verify:

```python
from photochem import EvoAtmosphere, zahnle_earth, DATA_DIR, __version__
print(__version__, zahnle_earth, DATA_DIR)
```

## Four input files for `EvoAtmosphere`

| Input | Role |
|-------|------|
| Reaction / thermo YAML | e.g. `zahnle_earth` path from `from photochem import zahnle_earth` |
| Settings YAML | atmosphere grid, planet mass/radius, water/particles, boundary conditions |
| Stellar UV flux file | wavelength + flux columns (e.g. `Sun_now.txt`) |
| Atmosphere txt | T, Kzz, initial mixing ratios vs altitude/pressure |

Minimal initialization:

```python
from photochem import EvoAtmosphere, zahnle_earth

pc = EvoAtmosphere(
    zahnle_earth,            # reactions & thermodynamics
    "settings.yaml",         # settings
    "Sun_now.txt",           # UV flux
    "atmosphere.txt",        # T, Kzz, initial composition
)
pc.var.verbose = 0
pc.var.atol = 1e-23
```

Workshop notebooks often pass a local `"zahnle_earth.yaml"` copy; using the
bundled `zahnle_earth` path is preferred in automated runs.

## Minimal steady-state run

```python
converged = pc.find_steady_state()
assert converged, "Photochem did not reach steady state"

# Mixing ratios / pressure for downstream POSEIDON profiles:
sol = pc.mole_fraction_dict()  # includes 'pressure' in dyn/cm^2 typically
pc.out2atmosphere_txt("atmosphere_out.txt", overwrite=True)

print("FRAMEWORK_OK: photochem")
```

Alternative step loop (workshop style):

```python
pc.initialize_robust_stepper(pc.wrk.usol)
while True:
    give_up, converged = pc.robust_step()
    if give_up or converged:
        break
```

## Changing a surface flux (technosignature / biosignature pattern)

```python
# molecules/cm^2/s
pc.set_lower_bc("CH4", bc_type="flux", flux=1e9)
converged = pc.find_steady_state()
surf, top = pc.gas_fluxes()
print("CH4 surface flux (maintained):", surf["CH4"])
```

Pressure lower BC (bars → dyn/cm^2: multiply by `1e6`):

```python
pc.set_lower_bc("N2", bc_type="press", press=0.78 * 1e6)
```

## Objects inside `EvoAtmosphere`

- `pc.dat` — static data after init (species names, network)
- `pc.var` — variables between integrations (T profile, atol, verbose, …)
- `pc.wrk` — working arrays during timesteps (`usol` concentrations, time `tn`)

```python
print(pc.dat.species_names)
print(pc.var.temperature)
print(pc.wrk.usol.shape)
```

## Debugging checklist

1. Confirm `import photochem` and `from photochem import EvoAtmosphere, zahnle_earth`.
2. Confirm `photochem_clima_data` / `DATA_DIR` exists.
3. On non-convergence: increase integration time / use `find_steady_state`, reduce
   network complexity, check BCs, check stellar flux units.
4. Never print `FRAMEWORK_OK: photochem` after synthesizing profiles with numpy alone.
5. Never fall back to VULCAN unless Photochem is truly not installed
   (`ModuleNotFoundError`).
