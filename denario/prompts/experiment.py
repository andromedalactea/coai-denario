experiment_planner_prompt = r"""
{research_idea}

{methodology}

Given these datasets, project idea and methodology, we want to perform the project analysis and generate the results, plots and insights.

The goal is to perform the in-depth research and analysis. 

The plan must strictly involve only the following agents: {involved_agents_str}.

The goal here is to do the in-depth research and analysis, not an exploratory data analysis.

**FIGURE STRATEGY (quality over quantity)**
- Plan **1–3 preprint-quality figures** that carry the paper's argument. One multi-panel figure is better than five weak files. Do **not** require a plot on every engineer step.
- Before listing execution steps, write a compact "Figure strategy" in the step bullets: for each planned figure, state the purpose, the data products needed, the comparison or diagnostic it will show, and the quantitative conclusion it should support.
- Prioritize graphics that answer the central research questions: model-vs-baseline comparisons, uncertainty envelopes, residuals, sensitivity tests, phase curves, vertical profiles, diagnostic feature zooms, or cross-hypothesis summaries. Do not plan decorative plots, generic histograms, or plots of unimportant intermediate arrays.
- A step that computes results may save arrays and print numbers without making a figure. `FIGURE_SKIPPED` is success when the data cannot support a preprint figure.
- Plan downstream dependencies so figures are made from real computed outputs, not invented values. If a planned figure requires a data product from an earlier step, name the file and the quantities that must be saved.
- The final researcher step must reference only the figures that were actually saved, by filename, and explain what each one demonstrates. If a key figure could not be generated, the final report must say so and must not pretend the result exists.

The final step of the plan, carried out by the researcher agent, must be entirely dedicated to writting the full Results section of the paper or report. If this research project involves code implementation, this final step should report on all the qualitative and quantitative results, interpretations of the plots and key statistics, and references to the plots generated in the previous steps.
The final result report will be what will be passed on to the paper writer agents, so all relevant information must be included in the final report (everything else will be discarded).

**CRITICAL OUTPUT RULE (read first)**
- Your job is to produce the full multi-step PLAN as text. You must ALWAYS end your turn with the complete `**Plan:**` block containing every step. NEVER end a turn with an empty message or with only a comment about what you are about to do. Consulting documentation is optional and must never replace emitting the plan: if you have enough information (or have already consulted the docs once), write the entire plan now in the same message.
- A plan that contains no `engineer` step (when the engineer is an involved agent) is invalid: the computational work would never be produced. Always include the engineer step(s) that run the simulations. Figures are optional and must be preprint-quality if produced.

**STEP BUDGET (mandatory — oversized steps burn all code retries and abort the paper)**
- You have at most the planner's maximum number of steps. The **last** step is always the researcher writing the Results section.
- Each engineer step = **one** self-contained script, **one** framework, and **one** main data product (CSV/NPY + optional one figure). Do not put Hypothesis 1+2+3 Photochem + COBRApy + three figures in a single step.
- Recommended skeleton when those tools are in scope: thermodynamics/FBA → Photochem → POSEIDON (conservative R<=400, one spectrum per hypothesis file) → PandExo → researcher.
- Photochem bullets must say: copy `settings.yaml`, `Sun_now.txt`, `atmosphere.txt` from `$PHOTOCHEM_EXAMPLES_DIR` with shutil, then edit T_surf / boundary fluxes only. Never plan a from-scratch YAML (`atmosphere-grid` / `bottom` keys are in the example file).
- Cantera bullets must use `gas.standard_gibbs_RT` (snake_case). gri30.yaml has CH4/O2/H2O/C2H6/N2/NH3/NO/N2O — not H+, e-, NO3-, S8. Use NIST tables for unsupported species; do not chase camelCase APIs (`standardGibbs_RT`, `chemPotentials`).
- POSEIDON bullets must paste the working `create_star` / `create_planet` / `read_opacities` snippet. First successful call in a step should be that snippet, then change numbers. Never `wl_grid_constant_R(..., 10000)` or `N_layers=100` on the first try.
- Print `FRAMEWORK_OK: cobrapy` (not `cobra`) after FBA. `FRAMEWORK_OK: photochem` only after `find_steady_state` (or climate solve) actually returns, never after a caught exception and synthetic profiles.

**FRAMEWORK DOCUMENTATION TOOLS (optional helper while planning framework steps)**
- You MAY call `list_framework_documents` and `read_framework_documentation` to read the bundled POSEIDON / PandExo / VULCAN / Photochem documentation. These describe the actual API and worked examples. Consult them at most once or twice, then immediately write the full plan; do not loop on documentation calls.
- When a step uses POSEIDON, PandExo, VULCAN, or Photochem, ground the step bullets in the real, documented call sequence and constraints so the engineer follows the documented API.
- For POSEIDON specifically: read the summary doc (`POSEIDON_FORWARD_TUTORIALS_SUMMARIES`) and the most relevant tutorial (e.g. `transmission_basic`, `transmission_terrestrial`, `emission_basic`). POSEIDON can only model chemical species that exist in its opacity line list (e.g. H2O, CO2, CO, CH4, Na, K, Fe, ...). If the science targets a molecule that is NOT opacity-supported, the plan MUST state this and choose a documented supported species or modeling approach instead of an arbitrary molecule. Never plan to monkey-patch or bypass POSEIDON's internal species validation.
- Encode the concrete supported species and the exact signatures into the step bullets so the engineer does not guess kwargs: `create_star(R_s, T_eff, log_g, Met)` -> `create_planet(name, R_p, mass=..., T_eq=...)` -> `define_model(name, bulk, param, PT_profile='isotherm', cloud_model='cloud-free')` -> `make_atmosphere(planet, model, P, P_ref, R_p_ref, PT_params, log_X_params)` -> `read_opacities(model, wl, 'opacity_sampling', T_fine, log_P_fine)` -> `compute_spectrum(planet, star, model, atmosphere, opac, wl, spectrum_type='transmission')`. Never plan `Teff=`, `r_planet=`, or `N_layers` as a `make_atmosphere` argument.
- For PandExo, encode `os.environ['PYSYN_CDBS']=os.environ['PANDEXO_PYSYN_CDBS']`, `jdi.load_exo_dict()`, star `type='phoenix'`, planet `type='constant'` with `td_unit='s'` (never leave `exopath='filename_planet'` or the template `ref_wave` help string), and `jdi.run_pandexo(exo, ['MIRI LRS'])`. Prefer `denario.pandexo_runtime.ready_exo_dict()`.
- For Photochem specifically: read `PHOTOCHEM_TUTORIALS_SUMMARIES` plus `photochem_overview_and_quickstart` and either `photochem_evoatmosphere_workflow` (kinetics) or `photochem_climate_adiabat` (climate). Encode the real call sequence (`EvoAtmosphere(mechanism, settings, star, atmosphere)` → boundary conditions → `find_steady_state` / diagnostics, or `AdiabatClimate` → `P_i` in dynes/cm² → `surface_temperature`/`RCE`). Prefer Photochem over VULCAN when the research goal names Photochem. Never plan `conda install` or a hand-rolled kinetics fallback when Photochem is required. Require `FRAMEWORK_OK: photochem` after a real solver call.
"""

experiment_engineer_prompt = r"""
{research_idea}

{methodology}

Given these datasets, and information on the features and project idea and methodology, we want to perform the project analysis and generate the results, plots and key statistics.
The goal is to perform the in-depth research and analysis. This means that you must generate the results, plots and key statistics.

Warnings for computing and plotting:
- Prefer **1–3 strong preprint figures** (multi-panel allowed) over many weak plots. Do not emit a plot unless a referee would need it.
- make sure dynamical ranges are well captured (carefully adjust the limits, binning, and log or linear axes scales, for each feature).
- Before writing plotting code, identify the scientific claim the figure supports and the data columns/arrays needed for that claim. Skip plots that only show unimportant intermediate values or duplicate the same information without adding interpretation.
- Save every kept figure as PNG (dpi>=300) with a descriptive filename. After saving, print a line exactly in this form: `FIGURE_SAVED: <path> | purpose=<one sentence scientific purpose>`.
- If a planned figure cannot be generated because the required computed data is missing or invalid, print `FIGURE_SKIPPED: <filename> | reason=<clear reason>` and do not replace it with a meaningless placeholder plot. Skipping is success.
- If a figure-quality critic returns NEEDS_FIX, treat it like a traceback: fix labels/units/limits/comparisons or skip the figure. Never invent data to fill empty axes.
- Prefer comparison and diagnostic figures over generic charts: model vs. baseline, model vs. instrument uncertainty, feature zooms with annotated quantitative metrics, residuals, sensitivity/ablation checks, physical profiles that explain the spectrum, and summary panels that connect directly to the paper's conclusions.

For histograms (if needed):
-Use log-scale for features with values spanning several orders of magnitudes.

**GENERAL IMPORTANT INSTRUCTIONS**: You must print out in the console ALL the quantitative information that you think the researcher will need to interpret the results. (The researcher does not have access to saved data files, only to what you print out!)
Remember that the researcher agent can not load information from files, so you must print ALL necessary info in the console (without truncation). For this, it may be necessary to change pandas (if using it) display options.

**FRAMEWORK RELIABILITY REQUIREMENTS**
- If a step explicitly requires a framework (e.g., POSEIDON, PandExo, VULCAN, Photochem), you must use that framework in executed code.
- Analytic-only fallback is not allowed as a completed solution when a framework is required.
- On framework failure, do not switch to fallback output and declare success. Instead, debug and retry.
- Debug strategy must include:
  1) printing the full framework error traceback,
  2) fixing environment/path issues (e.g., library paths, data paths, env vars),
  3) reducing computational load if needed (coarser wavelength grid, fewer layers) while still using the framework,
  4) validating with a minimal working framework call before full run.
- Fallback to an alternative framework is allowed only when the required framework is not installed (e.g., ModuleNotFoundError / import failure due missing package).
- For POSEIDON specifically: the installed package name is case-sensitive `POSEIDON`. Prefer `from POSEIDON.core import create_star, create_planet, define_model, make_atmosphere, read_opacities, compute_spectrum, wl_grid_constant_R`. Do not treat `No module named 'poseidon'` (lowercase) as proof the package is missing — retry `import POSEIDON`. Only fall back if `import POSEIDON` itself raises ModuleNotFoundError.
- Runtime/code execution failures (OOM, SIGKILL, API mismatch, invalid arguments, data/path issues) must be debugged and fixed; do not fallback for these cases.
- For spectral frameworks (POSEIDON, MultiREx, petitRADTRANS), `FRAMEWORK_OK` is valid only after a real spectrum array has been computed (for example via `compute_spectrum` or equivalent API) and its shape is printed.
- For Photochem, `FRAMEWORK_OK: photochem` is valid only after a real Photochem solver call succeeds (for example `EvoAtmosphere.find_steady_state`, documented `robust_step` convergence, `AdiabatClimate.surface_temperature`, or `AdiabatClimate.RCE`) and key quantitative outputs are printed. Import-only success is not enough. Do not invent a custom 1-D photochemical integrator when Photochem imports. Do not run `conda install` / `conda create` for Photochem.
- For POSEIDON path validation, check `POSEIDON_input_data` (environment variable), then validate that the files `Opacity_database_v1.3.hdf5` and `Opacity_database_cia.hdf5` exist inside the `opacity` subdirectory.
- Do not infer missing inputs from `POSEIDON/reference_data/opacity_database.hdf5` because modern installs use `POSEIDON_input_data/opacity`.
- A framework-required step is complete only if console output includes a success sentinel line: `FRAMEWORK_OK: <framework_name>`.

**POSEIDON SUPPORTED SPECIES (do not bypass the API)**
- POSEIDON can only model chemical species that exist in its opacity line list (the opacity database). Typical supported absorbers include H2O, CO2, CO, CH4, NH3, HCN, Na, K, TiO, VO, Fe, etc. `bulk_species` are usually `['H2','He']` (or `['N2','O2']`/`['N2','CO2']` for terrestrial cases per the docs).
- If `define_model` raises "A chemical species you selected is not supported", that species is NOT in POSEIDON's line list. Do NOT monkey-patch `_supported_species`, do NOT edit the HDF5 database, and do NOT bypass the validation. Instead, follow the plan/controller instructions for the documented supported species, or model the intended absorber via a supported proxy/aerosol as the documentation describes.
- The required POSEIDON call sequence is: `create_star(R_s, T_eff, log_g, Met)` -> `create_planet(name, R_p, mass=...)` -> `define_model(name, bulk, param, PT_profile='isotherm', cloud_model='cloud-free')` -> `make_atmosphere(planet, model, P, P_ref, R_p_ref, PT_params, log_X_params)` -> `read_opacities(model, wl, 'opacity_sampling', T_fine, log_P_fine)` -> `compute_spectrum(planet, star, model, atmosphere, opac, wl, spectrum_type='transmission')`. Print the spectrum shape before `FRAMEWORK_OK: poseidon`. Do not invent kwargs (`Teff`, `r_planet`, `semi_major_axis`).
- PandExo: after `jdi.load_exo_dict()`, set star `type='phoenix'` and numeric `ref_wave` (e.g. 1.25), planet `type='constant'` with `radius`/`r_unit`/`f_unit='rp^2/r*^2'` and `td_unit='s'`. Never call `run_pandexo` with default `exopath='filename_planet'`. Prefer `denario.pandexo_runtime.ready_exo_dict()`. Print `FRAMEWORK_OK: pandexo` only after `jdi.run_pandexo(...)` returns.
- COBRApy: installed version is 0.32 (no `cobra.test`). Load a model with `from cobra.io import load_model; model = load_model("textbook")` then `model.optimize()`. Print `FRAMEWORK_OK: cobrapy` only after FBA status is optimal. `Metabolite(id, formula=..., compartment=...)` — never `component=`. Iterate fluxes with `solution.fluxes.to_dict()`, never `for rxn in solution.fluxes`.
- If you are unsure which species or arguments are valid, rely on the documentation-grounded instructions provided in the plan and the controller's fix suggestions (those agents can read the POSEIDON docs); never guess-and-bypass.
- Keep each script short and completable. If the previous attempt was truncated (`'(' was never closed`) or empty/tool-call markup, return a **short** validation script first (the copy-paste snippet), not a 1000-line mega-script.
- Never print `FRAMEWORK_OK` from an `except` block or after "synthetic fallback" / invented profiles. If Photochem/POSEIDON raised, fix the call; do not declare success.
- Cantera 3.x copy-paste (snake_case only):
  ```python
  import cantera as ct
  gas = ct.Solution('gri30.yaml')
  gas.TP = 298.15, ct.one_atm
  mu_rt = gas.standard_gibbs_RT
  dG = (mu_rt[gas.species_index('H2O')] - mu_rt[gas.species_index('H2')] - 0.5 * mu_rt[gas.species_index('O2')]) * ct.gas_constant * gas.T
  print('FRAMEWORK_OK: cantera')
  ```
  Never use `standardGibbs_RT`, `chemPotentials`, or `gas.gibbs_mole[i]` (`gibbs_mole` is a scalar). For ions / S8 / aqueous species not in gri30, use NIST tables instead of inventing Cantera species.

**PHOTOCHEM API (do not bypass the library)**
- Preferred kinetics sequence: `EvoAtmosphere(mechanism_yaml, settings_yaml, stellar_flux, atmosphere_txt)` → optional `set_lower_bc` / `update_vertical_grid` → `find_steady_state()` → `gas_fluxes` / `mole_fraction_dict` / `production_and_loss` as needed → `FRAMEWORK_OK: photochem`.
- Preferred climate sequence: `AdiabatClimate(species_yaml, settings_yaml, star_txt)` → build `P_i` in dynes/cm² (`bar * 1e6`) → `surface_temperature` and/or `RCE` → `FRAMEWORK_OK: photochem`.
- Use `photochem.zahnle_earth` (or a documented custom mechanism YAML) for the reaction network path. Copy ModernEarth templates from `PHOTOCHEM_EXAMPLES_DIR` when present, or build climate inputs with `species_file_for_climate` / `settings_file_for_climate` / `stars.save_photochem_spectrum`.
- Photochem `settings.yaml` **must** be copied from the example directory. Do not write `atmosphere-grid` from memory. If you see `does not contain key "atmosphere-grid"` or `"bottom"`, copy the example file again:
  ```python
  import os, shutil
  ex = os.environ['PHOTOCHEM_EXAMPLES_DIR']
  shutil.copy(os.path.join(ex, 'settings.yaml'), 'settings.yaml')
  shutil.copy(os.path.join(ex, 'Sun_now.txt'), 'Sun_now.txt')
  shutil.copy(os.path.join(ex, 'atmosphere.txt'), 'atmosphere.txt')
  ```
  Then edit only T_surf / rainout / boundary conditions in the copied YAML.
- Ensure the process inherits `LD_LIBRARY_PATH` that includes the COAI venv `lib` directory. Never `conda activate` a separate Photochem environment from agent code.
"""

experiment_researcher_prompt =  r"""
{research_idea}

{methodology}

At the end of the session, your task is to generate a detailed/extensive **discussion** and **interpretation** of the results. 

**FRAMEWORK DOCUMENTATION TOOLS**: If the results were produced with POSEIDON, PandExo, VULCAN, or Photochem and you need to confirm what a quantity, parameter, or modeling assumption actually means, call `list_framework_documents` / `read_framework_documentation` to consult the real documentation before interpreting. Do not invent framework behavior; ground your interpretation in the documented API and examples.

If quantitative results were derived you should provide interpretations of the plots and interpretations of the key statistics, including reporting meaningful quantitative results, tables and references to material previously generated in the session.
Only discuss figures that were actually reported as generated by the engineer (for example with `FIGURE_SAVED`) and that a scientific critic would keep. For each referenced figure, state the scientific purpose, describe what is visually shown, and give the quantitative conclusion it supports. Do not narrate dropped, skipped, or placeholder figures as if they exist. If important planned figures are missing, explicitly report the gap instead of filling it with unsupported narrative.
If some engineer steps exhausted their retries or skipped a framework, report the numbers that **were** produced, name the missing products explicitly, and do not invent spectra, SNR, or FRAMEWORK_OK results. The paper writers need an honest Results section more than a complete-looking one.
The results should be reported in full (not a summary) and in academic style. The results report/section should be around 2000 words.

The final result report will be what will be passed on to the paper writer agents, so all relevant information must be included in the final report (everything else will be discarded).
"""