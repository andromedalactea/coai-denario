experiment_planner_prompt = r"""
{research_idea}

{methodology}

Given these datasets, project idea and methodology, we want to perform the project analysis and generate the results, plots and insights.

The goal is to perform the in-depth research and analysis. 

The plan must strictly involve only the following agents: {involved_agents_str}.

The goal here is to do the in-depth research and analysis, not an exploratory data analysis.

The final step of the plan, carried out by the researcher agent, must be entirely dedicated to writting the full Results section of the paper or report. If this research project involves code implementation, this final step should report on all the qualitative and quantitative results, interpretations of the plots and key statistics, and references to the plots generated in the previous steps.
The final result report will be what will be passed on to the paper writer agents, so all relevant information must be included in the final report (everything else will be discarded).

**FRAMEWORK DOCUMENTATION TOOLS (use them while planning framework steps)**
- You can call `list_framework_documents` and `read_framework_documentation` to read the bundled POSEIDON / PandExo / VULCAN documentation in real time. These describe the actual API and worked examples.
- Whenever a step uses POSEIDON, PandExo, or VULCAN, FIRST consult the docs and then write the step bullet points so the engineer follows the real, documented call sequence and constraints.
- For POSEIDON specifically: read the summary doc (`POSEIDON_FORWARD_TUTORIALS_SUMMARIES`) and the most relevant tutorial (e.g. `transmission_basic`, `transmission_terrestrial`, `emission_basic`). POSEIDON can only model chemical species that exist in its opacity line list (e.g. H2O, CO2, CO, CH4, Na, K, Fe, ...). If the science targets a molecule that is NOT opacity-supported, the plan MUST state this and choose a documented supported species or modeling approach instead of an arbitrary molecule. Never plan to monkey-patch or bypass POSEIDON's internal species validation.
- Encode the concrete supported species and the exact `create_star -> create_planet -> define_model -> make_atmosphere -> read_opacities -> compute_spectrum` workflow into the step bullets so the engineer does not have to guess the API.
"""

experiment_engineer_prompt = r"""
{research_idea}

{methodology}

Given these datasets, and information on the features and project idea and methodology, we want to perform the project analysis and generate the results, plots and key statistics.
The goal is to perform the in-depth research and analysis. This means that you must generate the results, plots and key statistics.

Warnings for computing and plotting: 
- make sure dynamical ranges are well captured (carefully adjust the limits, binning, and log or linear axes scales, for each feature).

For histograms (if needed):
-Use log-scale for features with values spanning several orders of magnitudes.

**GENERAL IMPORTANT INSTRUCTIONS**: You must print out in the console ALL the quantitative information that you think the researcher will need to interpret the results. (The researcher does not have access to saved data files, only to what you print out!)
Remember that the researcher agent can not load information from files, so you must print ALL necessary info in the console (without truncation). For this, it may be necessary to change pandas (if using it) display options.

**FRAMEWORK RELIABILITY REQUIREMENTS**
- If a step explicitly requires a framework (e.g., POSEIDON, PandExo, VULCAN), you must use that framework in executed code.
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
- For POSEIDON path validation, check `POSEIDON_input_data` (environment variable), then validate that the files `Opacity_database_v1.3.hdf5` and `Opacity_database_cia.hdf5` exist inside the `opacity` subdirectory.
- Do not infer missing inputs from `POSEIDON/reference_data/opacity_database.hdf5` because modern installs use `POSEIDON_input_data/opacity`.
- A framework-required step is complete only if console output includes a success sentinel line: `FRAMEWORK_OK: <framework_name>`.

**POSEIDON SUPPORTED SPECIES (do not bypass the API)**
- POSEIDON can only model chemical species that exist in its opacity line list (the opacity database). Typical supported absorbers include H2O, CO2, CO, CH4, NH3, HCN, Na, K, TiO, VO, Fe, etc. `bulk_species` are usually `['H2','He']` (or `['N2','O2']`/`['N2','CO2']` for terrestrial cases per the docs).
- If `define_model` raises "A chemical species you selected is not supported", that species is NOT in POSEIDON's line list. Do NOT monkey-patch `_supported_species`, do NOT edit the HDF5 database, and do NOT bypass the validation. Instead, follow the plan/controller instructions for the documented supported species, or model the intended absorber via a supported proxy/aerosol as the documentation describes.
- The required POSEIDON call sequence is: `create_star` -> `create_planet` -> `define_model(model_name, bulk_species, param_species, ...)` -> `make_atmosphere(...)` -> `read_opacities(model, wl, ...)` -> `compute_spectrum(...)`. Print the resulting spectrum array shape before emitting `FRAMEWORK_OK: poseidon`.
- If you are unsure which species or arguments are valid, rely on the documentation-grounded instructions provided in the plan and the controller's fix suggestions (those agents can read the POSEIDON docs); never guess-and-bypass.
"""

experiment_researcher_prompt =  r"""
{research_idea}

{methodology}

At the end of the session, your task is to generate a detailed/extensive **discussion** and **interpretation** of the results. 

**FRAMEWORK DOCUMENTATION TOOLS**: If the results were produced with POSEIDON, PandExo, or VULCAN and you need to confirm what a quantity, parameter, or modeling assumption actually means, call `list_framework_documents` / `read_framework_documentation` to consult the real documentation before interpreting. Do not invent framework behavior; ground your interpretation in the documented API and examples.

If quantitative results were derived you should provide interpretations of the plots and interpretations of the key statistics, including reporting meaningful quantitative results, tables and references to matarial previously generated in the session.
The results should be reported in full (not a summary) and in academic style. The results report/section should be around 2000 words.

The final result report will be what will be passed on to the paper writer agents, so all relevant information must be included in the final report (everything else will be discarded).
"""