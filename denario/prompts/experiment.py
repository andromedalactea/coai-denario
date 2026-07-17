experiment_planner_prompt = r"""
{research_idea}

{methodology}

Given these datasets, project idea and methodology, we want to perform the project analysis and generate the results, plots and insights.

The goal is to perform the in-depth research and analysis. 

The plan must strictly involve only the following agents: {involved_agents_str}.

The goal here is to do the in-depth research and analysis, not an exploratory data analysis.

**FIGURE-FIRST RESEARCH PLANNING (mandatory)**
- Before listing execution steps, decide which graphics are necessary to make the scientific argument convincing. The plan must include a compact "Figure strategy" embedded in the step bullets: each figure must have a purpose, the data products needed to make it, the exact comparison or diagnostic it will show, and the quantitative conclusion it is expected to support.
- Prioritize graphics that answer the central research questions: model-vs-baseline comparisons, uncertainty envelopes, residuals, sensitivity tests, phase curves, vertical profiles, diagnostic feature zooms, or cross-hypothesis summaries. Do not plan decorative plots, generic histograms, or plots of unimportant intermediate arrays.
- Every engineer step that creates or transforms quantitative results must either create at least one scientifically necessary figure or explicitly state why no figure is useful for that step.
- **Named figure contract (best-run pattern):** every planned figure must list an exact filename ending in `.png` (e.g. `Fig_H1_spectrum.png`, `fig2b_pandexo.png`) inside the step bullets. Do not defer all plotting to a final "make figures" step.
- **Early plots:** Plan step 1 (or step 2 at latest) MUST produce at least one named science figure after env validation. Ban plans that only save figures in the last engineer step.
- Prefer **5–6 total plan steps** (env/validation + early plot → chemistry/framework → spectrum → observability/PandExo → synthesis/researcher). Do not invent 10+ mega-steps.
- Plan cascade (when those frameworks are in scope): env/path validation → early diagnostic plot → POSEIDON spectrum (`FRAMEWORK_OK: poseidon` + printed array shape) → PandExo observability (`FRAMEWORK_OK: pandexo` after `jdi.run_pandexo`) → researcher synthesis.
- Plan downstream dependencies so figures are made from real computed outputs, not invented values. If a planned figure requires a data product from an earlier step, name the file and the quantities that must be saved.
- The final researcher step must reference the planned figures by filename and explain what each one demonstrates. If a key figure could not be generated, the final report must say so and must not pretend the result exists.

The final step of the plan, carried out by the researcher agent, must be entirely dedicated to writting the full Results section of the paper or report. If this research project involves code implementation, this final step should report on all the qualitative and quantitative results, interpretations of the plots and key statistics, and references to the plots generated in the previous steps.
The final result report will be what will be passed on to the paper writer agents, so all relevant information must be included in the final report (everything else will be discarded).

**CRITICAL OUTPUT RULE (read first)**
- Your job is to produce the full multi-step PLAN as text. You must ALWAYS end your turn with the complete `**Plan:**` block containing every step. NEVER end a turn with an empty message or with only a comment about what you are about to do. Consulting documentation is optional and must never replace emitting the plan: if you have enough information (or have already consulted the docs once), write the entire plan now in the same message.
- A plan that contains no `engineer` step (when the engineer is an involved agent) is invalid: the computational work and figures would never be produced. Always include the engineer step(s) that run the simulations and save the figures.

**FRAMEWORK DOCUMENTATION TOOLS (optional helper while planning framework steps)**
- You MAY call `list_framework_documents` and `read_framework_documentation` to read the bundled POSEIDON / PandExo / VULCAN / Photochem documentation. These describe the actual API and worked examples. Consult them at most once or twice, then immediately write the full plan; do not loop on documentation calls.
- When a step uses POSEIDON, PandExo, VULCAN, or Photochem, ground the step bullets in the real, documented call sequence and constraints so the engineer follows the documented API.
- For Photochem specifically: read `PHOTOCHEM_TUTORIALS_SUMMARIES` then `photochem_overview_and_quickstart` (and `photochem_modern_earth` for Earth-like cases). Required API: `from photochem import EvoAtmosphere, zahnle_earth` then `find_steady_state()`. Never plan `from photochem import Photochem` / `Atmosphere`. Require `FRAMEWORK_OK: photochem` after a real steady-state run — synthetic numpy profiles are not allowed as completion.
- For POSEIDON specifically: read the summary doc (`POSEIDON_FORWARD_TUTORIALS_SUMMARIES`) and the most relevant tutorial (e.g. `transmission_basic`, `transmission_terrestrial`, `emission_basic`). POSEIDON can only model chemical species that exist in its opacity line list (e.g. H2O, CO2, CO, CH4, Na, K, Fe, ...). If the science targets a molecule that is NOT opacity-supported, the plan MUST state this and choose a documented supported species or modeling approach instead of an arbitrary molecule. Never plan to monkey-patch or bypass POSEIDON's internal species validation.
- Encode the concrete supported species and the exact `create_star -> create_planet -> define_model -> make_atmosphere -> read_opacities -> compute_spectrum` workflow into the step bullets so the engineer does not have to guess the API.
- When methods already contain literal API skeletons, copy those call sequences into the plan bullets rather than paraphrasing them away.
- Never plan `FRAMEWORK_OK: <name> (fallback)` as success. Fallback markers are failures when the package is installed.
"""

experiment_engineer_prompt = r"""
{research_idea}

{methodology}

Given these datasets, and information on the features and project idea and methodology, we want to perform the project analysis and generate the results, plots and key statistics.
The goal is to perform the in-depth research and analysis. This means that you must generate the results, plots and key statistics.

Warnings for computing and plotting: 
- make sure dynamical ranges are well captured (carefully adjust the limits, binning, and log or linear axes scales, for each feature).
- Before writing plotting code, identify the scientific claim the figure supports and the data columns/arrays needed for that claim. Skip plots that only show unimportant intermediate values or duplicate the same information without adding interpretation.
- Save every figure with a descriptive filename ending in `.png`, `.pdf`, or `.svg`, at publication quality. After saving, print a line exactly in this form for each figure: `FIGURE_SAVED: <path> | purpose=<one sentence scientific purpose>`.
- If a planned figure cannot be generated because the required computed data is missing or invalid, print `FIGURE_SKIPPED: <filename> | reason=<clear reason>` and do not replace it with a meaningless placeholder plot.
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
- Runtime/code execution failures (OOM, SIGKILL, API mismatch, invalid arguments, data/path issues) must be debugged and fixed; do not fallback for these cases.
- For spectral frameworks (POSEIDON, MultiREx, petitRADTRANS), `FRAMEWORK_OK` is valid only after a real spectrum array has been computed (for example via `compute_spectrum` or equivalent API) and its shape is printed.
- For Photochem, `FRAMEWORK_OK: photochem` is valid only after a real `EvoAtmosphere.find_steady_state()` (or successful robust integration) — never after hand-made numpy VMR profiles. Correct imports: `from photochem import EvoAtmosphere, zahnle_earth` (NOT `Photochem` / `Atmosphere`).
- Photochem input rule: start from a bundled tutorial settings/atmosphere pair (Modern Earth or TRAPPIST-1e under `photochem_clima_data` / package tutorials), copy those files, and change only boundary conditions and stellar flux as needed. Do not invent settings YAML or atmosphere-init schemas from scratch. Never print `FRAMEWORK_SKIPPED: photochem` or write synthetic VMR profiles for a Photochem-required step — on failure print the full traceback and let the step retry.
- For POSEIDON path validation, check `POSEIDON_input_data` (environment variable), then validate with `os.path.join` that these files exist inside the `opacity` subdirectory: `Opacity_database_v1.3.hdf5`, `Opacity_database_cia.hdf5`, and (for Mie/aerosol/cloud workflows) `aerosol_database.hdf5`. Prefer a trailing slash on `POSEIDON_input_data` because some POSEIDON aerosol code concatenates `path + 'opacity/'` without a separator.
- Do not infer missing inputs from `POSEIDON/reference_data/opacity_database.hdf5` because modern installs use `POSEIDON_input_data/opacity`.
- A framework-required step is complete only if console output includes a success sentinel line: `FRAMEWORK_OK: <framework_name>`.
- Never print `FRAMEWORK_OK: <name> (fallback)` when the package is installed — that is treated as failure. Fix the real framework call instead.
- Persist each completed step as `codebase/step_N.py` (do not overwrite older steps).
- Memory-safe defaults when load is high: spectral resolving power R≈400–1000, N_layers≤50–100, load opacities once and reuse. On OOM/SIGKILL shrink grids and retry; never invent analytic spectra.

**NO FAKE SUCCESS / NO SILENT SKIPS (critical — this is why prior runs shipped 0 plots)**
- NEVER print `FRAMEWORK_OK: <name>` from inside an `except:` block or a fallback branch. Print it ONLY on the real success path (e.g. Photochem `find_steady_state()` returned True and profiles were written to disk; POSEIDON `compute_spectrum` returned a real array; `jdi.run_pandexo` returned results).
- Do NOT wrap the whole pipeline in a broad `try/except Exception` that swallows the error, prints a warning, and continues. Let the framework error surface (print the full traceback) so the step is retried and fixed. A step that "completes" with a caught exception is a failure.
- If Photochem does not converge, that is a REAL failure to fix (robust stepper, adjust tolerances/timescales), not a reason to fall back to the initial atmosphere and continue. Never continue the downstream pipeline on non-converged / fallback data.
- Figures are the deliverable. Do NOT emit `FIGURE_SKIPPED: ... not available / not found`. If a figure's data is missing, that means an earlier step failed — fix the earlier data-generation code so the `.npz`/spectrum/PandExo files exist, THEN save the figure and print `FIGURE_SAVED: <path> | purpose=...`. A step that skips its figures for missing data is incomplete and will be rejected.
- Save all figures and data with paths relative to the current working directory (e.g. `data/...`, `figures/...`) and keep every step's outputs in the same working directory so later steps can read them.
- Before finishing a step, verify on disk that each promised figure file actually exists (e.g. `assert os.path.isfile(path)`) and print the confirmed path.

**POSEIDON SUPPORTED SPECIES (do not bypass the API)**
- POSEIDON can only model chemical species that exist in its opacity line list (the opacity database). Typical supported absorbers include H2O, CO2, CO, CH4, NH3, HCN, Na, K, TiO, VO, Fe, etc. `bulk_species` are usually `['H2','He']` (or `['N2','O2']`/`['N2','CO2']` for terrestrial cases per the docs).
- If `define_model` raises "A chemical species you selected is not supported", that species is NOT in POSEIDON's line list. Do NOT monkey-patch `_supported_species`, do NOT edit the HDF5 database, and do NOT bypass the validation. Instead, follow the plan/controller instructions for the documented supported species, or model the intended absorber via a supported proxy/aerosol as the documentation describes.
- The required POSEIDON call sequence is: `create_star` -> `create_planet` -> `define_model(model_name, bulk_species, param_species, ...)` -> `make_atmosphere(...)` -> `read_opacities(model, wl, ...)` -> `compute_spectrum(...)`. Print the resulting spectrum array shape before emitting `FRAMEWORK_OK: poseidon`.
- **POSEIDON return type (critical):** `compute_spectrum(...)` returns a 1-D `numpy.ndarray` (transmission depth or Fp/Fs), NOT a dict. Correct usage: `spectrum = compute_spectrum(...); flux = np.asarray(spectrum)`. NEVER write `spectrum['spectrum']` — that raises `IndexError` because arrays are not keyed by strings.
- If you are unsure which species or arguments are valid, rely on the documentation-grounded instructions provided in the plan and the controller's fix suggestions (those agents can read the POSEIDON docs); never guess-and-bypass.
- **OUTPUT FORMAT (critical):** Reply with plain markdown only: `**Code Explanation:**` then `**Python Code:**` with one ```python fence. NEVER emit tool calls, DSML markup, XML `<invoke>`, or Cursor-style `read`/`write`/`grep`/`bash` tools. Those are rejected and the step retries without executing.
"""

experiment_researcher_prompt =  r"""
{research_idea}

{methodology}

At the end of the session, your task is to generate a detailed/extensive **discussion** and **interpretation** of the results. 

**FRAMEWORK DOCUMENTATION TOOLS**: If the results were produced with POSEIDON, PandExo, VULCAN, or Photochem and you need to confirm what a quantity, parameter, or modeling assumption actually means, call `list_framework_documents` / `read_framework_documentation` to consult the real documentation before interpreting. Do not invent framework behavior; ground your interpretation in the documented API and examples.
**TOOLING RULE**: Never call `write`, `bash`, or `python` tools. Those are not available. Put all notes in your normal markdown reply so the formatter can save them.

If quantitative results were derived you should provide interpretations of the plots and interpretations of the key statistics, including reporting meaningful quantitative results, tables and references to matarial previously generated in the session.
Only discuss figures that were actually reported as generated by the engineer (for example with `FIGURE_SAVED`). For each referenced figure, state the scientific purpose and the quantitative conclusion it supports. If important planned figures are missing, explicitly report the gap instead of filling it with unsupported narrative.
The results should be reported in full (not a summary) and in academic style. The results report/section should be around 2000 words.

The final result report will be what will be passed on to the paper writer agents, so all relevant information must be included in the final report (everything else will be discarded).
"""