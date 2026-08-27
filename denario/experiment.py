import re
import os
import json
import shutil
from pathlib import Path
try:
    import cmbagent  # type: ignore
except ImportError:
    from cmbagent import cmbagent  # type: ignore

# Some local checkouts expose `cmbagent` as a namespace package where the
# public API lives at `cmbagent.cmbagent`.
if not hasattr(cmbagent, "deep_research"):
    from cmbagent import cmbagent as cmbagent  # type: ignore

from .key_manager import KeyManager
from .prompts.experiment import experiment_planner_prompt, experiment_engineer_prompt, experiment_researcher_prompt
from .runtime_hardware import probe_cuda
from .config import FIGURE_DOSSIERS_FILE, MAX_PAPER_FIGURES
from .utils import create_work_dir, get_task_result

try:
    from cmbagent.functions.figure_review import (
        curate_paper_figures,
        load_figure_dossiers,
        parse_figure_saved_lines,
        save_figure_dossiers,
    )
except ImportError:
    from cmbagent.cmbagent.functions.figure_review import (  # type: ignore
        curate_paper_figures,
        load_figure_dossiers,
        parse_figure_saved_lines,
        save_figure_dossiers,
    )

class Experiment:
    """
    This class is used to perform the experiment.
    TODO: improve docstring
    """

    def __init__(self,
                 research_idea: str,
                 methodology: str,
                 keys: KeyManager,
                 work_dir: str | Path,
                 involved_agents: list[str] = ['engineer', 'researcher'],
                 engineer_model: str = "deepseek/deepseek-v4-flash",
                 researcher_model: str = "deepseek/deepseek-v4-flash",
                 planner_model: str = "deepseek/deepseek-v4-flash",
                 plan_reviewer_model: str = "deepseek/deepseek-v4-flash",
                 restart_at_step: int = -1,
                 hardware_constraints: str | None = None,
                 max_n_attempts: int = 10,
                 max_n_steps: int = 8,
                 orchestration_model = "deepseek/deepseek-v4-flash",
                 formatter_model = "deepseek/deepseek-v4-flash",
                 plot_reviewer_model: str | None = None,
                 skills: list[str] | None = None,
                ):
        
        self.skills = skills or []
        self.plot_reviewer_model = plot_reviewer_model
        self.involved_agents = involved_agents
        self.engineer_model = engineer_model
        self.researcher_model = researcher_model
        self.planner_model = planner_model
        self.plan_reviewer_model = plan_reviewer_model
        self.restart_at_step = restart_at_step
        if hardware_constraints is None:
            hardware_constraints = ""
        cuda = probe_cuda()
        cuda_hw = cuda.hardware_constraints()
        if cuda_hw:
            if hardware_constraints.strip():
                hardware_constraints = hardware_constraints.rstrip() + "\n" + cuda_hw
            else:
                hardware_constraints = cuda_hw
            print(f"[hardware] CUDA detected — agents will be told: {cuda.gpus}")
        else:
            print("[hardware] CUDA not detected — agents will not be told a GPU exists")
        self.hardware_constraints = hardware_constraints
        self.max_n_attempts = max_n_attempts
        self.max_n_steps = max_n_steps
        self.orchestration_model = orchestration_model
        self.formatter_model = formatter_model

        self.api_keys = keys

        self.experiment_dir = create_work_dir(work_dir, "experiment")

        involved_agents_str = ', '.join(involved_agents)

        # Set prompts
        self.planner_append_instructions = experiment_planner_prompt.format(
            research_idea = research_idea,
            methodology = methodology,
            involved_agents_str = involved_agents_str
        )
        self.engineer_append_instructions = experiment_engineer_prompt.format(
            research_idea = research_idea,
            methodology = methodology,
        )
        poseidon_input_data = (os.getenv("POSEIDON_input_data") or "").strip()
        pysyn_cdbs = (os.getenv("PYSYN_CDBS") or "").strip()
        self.engineer_append_instructions += (
            "\n\n"
            "**POSEIDON RUNTIME CONTEXT (authoritative for this run)**\n"
            f"- Runtime `POSEIDON_input_data`: `{poseidon_input_data}`\n"
            f"- Runtime `PYSYN_CDBS`: `{pysyn_cdbs}`\n"
            "- Import (case-sensitive): use `import POSEIDON` or "
            "`from POSEIDON.core import create_star, create_planet, define_model, "
            "make_atmosphere, read_opacities, compute_spectrum, wl_grid_constant_R`. "
            "Do NOT declare the package missing after only `import poseidon` (lowercase) fails; "
            "retry uppercase `import POSEIDON`. Fallback is allowed only if uppercase import raises ModuleNotFoundError.\n"
            "- Before the first POSEIDON call in each relevant step, print these env values and validate:\n"
            "  - `os.path.isfile(os.path.join(os.environ['POSEIDON_input_data'], 'opacity', 'Opacity_database_v1.3.hdf5'))`\n"
            "  - `os.path.isfile(os.path.join(os.environ['POSEIDON_input_data'], 'opacity', 'Opacity_database_cia.hdf5'))`\n"
            "  - `os.path.isdir(os.environ['PYSYN_CDBS'])`\n"
            "- If any validation fails, stop the step and output a clear diagnostic instead of continuing.\n"
            "- Only print `FRAMEWORK_OK: poseidon` after a successful POSEIDON spectrum computation.\n"
            "\n"
            "**POSEIDON MEMORY/STABILITY RULES (mandatory — opacity loading is the #1 OOM/SIGKILL cause)**\n"
            "- `read_opacities` loads large cross-section arrays into RAM. Call it ONCE for the union of all\n"
            "  needed species and REUSE the returned `opac` across every planet/atmosphere/hypothesis. NEVER call\n"
            "  `read_opacities` separately per hypothesis in the same process.\n"
            "- Start CONSERVATIVE, then refine only if it succeeds: spectral resolution `R<=400` (not 1000),\n"
            "  the narrowest wavelength range the science needs, `T_fine`/`log_P_fine` grids no finer than\n"
            "  step 0.2 dex and ~20-30 points, and `N_layers<=50`. Use `opacity_treatment='opacity_sampling'`.\n"
            "- Print a progress line with `flush=True` immediately before and after `read_opacities` and\n"
            "  `compute_spectrum` for EACH hypothesis, and save each spectrum to disk (`np.save`) as soon as it\n"
            "  is computed, so partial progress survives a later crash.\n"
            "- If the process is killed (empty output / OOM / SIGKILL / 'Killed'), do NOT fall back to an analytic\n"
            "  spectrum. Reduce R, wavelength range, layers, and the number of species, then retry.\n"
            "- Downstream steps load the saved spectra by path; a step that prints no output or omits\n"
            "  `FRAMEWORK_OK: poseidon` will be rejected and retried, so make the real run succeed.\n"
            "\n"
            "**POSEIDON COPY-PASTE VALIDATION (use these exact signatures; do not invent kwargs)**\n"
            "- `create_star(R_s, T_eff, log_g, Met)` — four positionals, radii in metres. Never `Teff=` / `R_star=`.\n"
            "- `create_planet(planet_name, R_p, mass=..., gravity=..., T_eq=..., a_p=...)` — `R_p` is positional.\n"
            "  Never `r_planet=` / `semi_major_axis=`. At least one of mass/gravity/log_g is required.\n"
            "- `define_model(name, bulk_species, param_species, PT_profile='isotherm', cloud_model='cloud-free')`\n"
            "- `make_atmosphere(planet, model, P, P_ref, R_p_ref, PT_params, log_X_params)` — `P` is a pressure array.\n"
            "- `read_opacities(model, wl, 'opacity_sampling', T_fine, log_P_fine)`\n"
            "- `compute_spectrum(planet, star, model, atmosphere, opac, wl, spectrum_type='transmission')`\n"
            "- First successful call in a run MUST follow this pattern (then change numbers/species):\n"
            "  ```python\n"
            "  from POSEIDON.core import create_star, create_planet, define_model, make_atmosphere, read_opacities, compute_spectrum, wl_grid_constant_R\n"
            "  from POSEIDON.constants import R_Sun, R_J, M_J\n"
            "  import numpy as np\n"
            "  star = create_star(0.87*R_Sun, 5079.0, 4.56, -0.04)\n"
            "  planet = create_planet('HAT-P-26b', 0.63*R_J, mass=0.07*M_J, T_eq=1043.8)\n"
            "  model = define_model('validation', ['H2', 'He'], ['H2O', 'CH4'], PT_profile='isotherm', cloud_model='cloud-free')\n"
            "  wl = wl_grid_constant_R(0.8, 5.0, 200)\n"
            "  P = np.logspace(np.log10(100.0), np.log10(1.0e-6), 50)\n"
            "  atmosphere = make_atmosphere(planet, model, P, 10.0, 0.63*R_J, np.array([1000.0]), np.array([-3.3, -5.0]))\n"
            "  opac = read_opacities(model, wl, 'opacity_sampling', np.arange(400.0, 1600.0, 50.0), np.arange(-6.0, 2.2, 0.4))\n"
            "  spectrum = compute_spectrum(planet, star, model, atmosphere, opac, wl, spectrum_type='transmission')\n"
            "  print(spectrum.shape)\n"
            "  print('FRAMEWORK_OK: poseidon')\n"
            "  ```\n"
            "- If a TypeError mentions unexpected keyword, copy the snippet above. Do not guess new keyword names."
        )
        pandeia_refdata = (os.getenv("pandeia_refdata") or "").strip()
        pandexo_pysyn = (os.getenv("PANDEXO_PYSYN_CDBS") or "").strip()
        self.engineer_append_instructions += (
            "\n\n"
            "**PANDEXO RUNTIME CONTEXT (authoritative for PandExo steps; separate from POSEIDON paths)**\n"
            f"- Runtime `pandeia_refdata`: `{pandeia_refdata}`\n"
            f"- Runtime `PANDEXO_PYSYN_CDBS`: `{pandexo_pysyn}`\n"
            "- POSEIDON uses `PYSYN_CDBS` for its own stellar grids. Before the first PandExo call in each\n"
            "  relevant step, set synphot for Pandeia/PandExo without overwriting POSEIDON config:\n"
            "  ```python\n"
            "  import os\n"
            "  os.environ['PYSYN_CDBS'] = os.environ['PANDEXO_PYSYN_CDBS']\n"
            "  ```\n"
            "- Validate before `import pandexo.engine.justdoit`:\n"
            "  - `os.path.isdir(os.environ['pandeia_refdata'])`\n"
            "  - `os.path.isfile(os.path.join(os.environ['pandeia_refdata'], 'VERSION_PSF'))`\n"
            "  - `os.path.isdir(os.environ['PANDEXO_PYSYN_CDBS'])`\n"
            "  - all of `grid/`, `comp/`, `mtab/` exist under `PANDEXO_PYSYN_CDBS`\n"
            "- If any validation fails, stop the step and output a clear diagnostic instead of continuing.\n"
            "- Only print `FRAMEWORK_OK: pandexo` after a successful `jdi.run_pandexo(...)` call.\n"
            "- `jdi.load_exo_dict()` defaults to `planet['type']='user'` and `planet['exopath']='filename_planet'`.\n"
            "  That file does not exist. For validation use `type='constant'` (never leave `exopath='filename_planet'`).\n"
            "- Star `type` must be `'phoenix'` or `'user'`. Valid JWST keys include `'MIRI LRS'`.\n"
            "- Prefer `from denario.pandexo_runtime import prepare_pandexo_env, ready_exo_dict` then\n"
            "  `prepare_pandexo_env(); exo = ready_exo_dict()` so template placeholders cannot leak.\n"
            "- Copy this validation pattern:\n"
            "  ```python\n"
            "  os.environ['PYSYN_CDBS'] = os.environ['PANDEXO_PYSYN_CDBS']\n"
            "  import pandexo.engine.justdoit as jdi\n"
            "  exo = jdi.load_exo_dict()\n"
            "  exo['star']['type'] = 'phoenix'\n"
            "  exo['star']['temp'] = 5500.0\n"
            "  exo['star']['logg'] = 4.5\n"
            "  exo['star']['metal'] = 0.0\n"
            "  exo['star']['mag'] = 8.0\n"
            "  exo['star']['ref_wave'] = 1.25\n"
            "  exo['star']['radius'] = 1.0\n"
            "  exo['star']['r_unit'] = 'R_sun'\n"
            "  exo['planet']['type'] = 'constant'\n"
            "  exo['planet']['radius'] = 1.0\n"
            "  exo['planet']['r_unit'] = 'R_jup'\n"
            "  exo['planet']['f_unit'] = 'rp^2/r*^2'\n"
            "  exo['planet']['transit_duration'] = 2.0 * 60.0 * 60.0\n"
            "  exo['planet']['td_unit'] = 's'\n"
            "  exo['observation']['sat_level'] = 80.0\n"
            "  exo['observation']['sat_unit'] = '%'\n"
            "  exo['observation']['noccultations'] = 1\n"
            "  exo['observation']['R'] = None\n"
            "  exo['observation']['baseline'] = 1.0\n"
            "  exo['observation']['baseline_unit'] = 'frac'\n"
            "  exo['observation']['noise_floor'] = 0.0\n"
            "  result = jdi.run_pandexo(exo, ['MIRI LRS'], save_file=False)\n"
            "  print('FRAMEWORK_OK: pandexo')\n"
            "  ```\n"
            "- To use a POSEIDON spectrum: write a two-column file (um, depth), set type='user' and exopath to that path.\n"
        )
        self.engineer_append_instructions += (
            "\n\n"
            "**COBRAPY RUNTIME CONTEXT (authoritative for COBRApy / FBA steps)**\n"
            "- COBRApy 0.32.1 is already installed in the shared COAI venv. Do not pip/conda install a second copy.\n"
            "- There is no `cobra.test` module. `cobra.test.create_test_model` is removed.\n"
            "- Use this validation pattern (or `cobra.test.create_test_model` after the compat shim):\n"
            "  ```python\n"
            "  from cobra.io import load_model\n"
            "  model = load_model('textbook')  # e_coli_core\n"
            "  solution = model.optimize()\n"
            "  print(model.id, len(model.reactions), solution.status, solution.objective_value)\n"
            "  print('FRAMEWORK_OK: cobrapy')\n"
            "  ```\n"
            "- Print `FRAMEWORK_OK: cobrapy` only after FBA returns an optimal objective. Import-only is not enough.\n"
            "- Building a small `cobra.Model` / `Reaction` / `Metabolite` network and calling `optimize()` is also valid COBRApy usage.\n"
            "- `Metabolite(id, formula=..., compartment=...)` — never `component=`. Iterate with `solution.fluxes.to_dict()`.\n"
            "- Print `FRAMEWORK_OK: cobrapy` (accepted equivalently as `FRAMEWORK_OK: cobra`).\n"
        )
        photochem_version = (os.getenv("PHOTOCHEM_VERSION") or "").strip()
        photochem_examples = (os.getenv("PHOTOCHEM_EXAMPLES_DIR") or "").strip()
        self.engineer_append_instructions += (
            "\n\n"
            "**PHOTOCHEM RUNTIME CONTEXT (authoritative for Photochem steps)**\n"
            f"- Runtime `PHOTOCHEM_VERSION`: `{photochem_version or 'unknown'}`\n"
            f"- Runtime `PHOTOCHEM_EXAMPLES_DIR` (ModernEarth templates): `{photochem_examples}`\n"
            "- Photochem is already installed in the shared COAI venv. Do NOT run `conda install` / `conda create`.\n"
            "- Before the first Photochem call in each relevant step, validate:\n"
            "  ```python\n"
            "  import os\n"
            "  import photochem\n"
            "  from photochem import EvoAtmosphere\n"
            "  from photochem_clima_data import DATA_DIR\n"
            "  assert os.path.isdir(DATA_DIR)\n"
            "  assert os.path.isfile(photochem.zahnle_earth)\n"
            "  print('photochem', photochem.__version__, photochem.__file__)\n"
            "  print('LD_LIBRARY_PATH', os.environ.get('LD_LIBRARY_PATH', ''))\n"
            "  ```\n"
            "- Prefer copying `settings.yaml`, `Sun_now.txt`, and `atmosphere.txt` from `PHOTOCHEM_EXAMPLES_DIR` when that directory exists, then adapt them. Use `photochem.zahnle_earth` as the mechanism path unless the plan builds a custom network.\n"
            "- NEVER write `atmosphere-grid` from memory. If Photochem raises `does not contain key \"atmosphere-grid\"` or `\"bottom\"`, copy the example `settings.yaml` again with shutil and only then edit T_surf / rainout / boundary conditions.\n"
            "- Never print `FRAMEWORK_OK: photochem` after a caught exception and synthetic/invented mixing-ratio profiles.\n"
            "- For climate-only steps, `AdiabatClimate` + `species_file_for_climate` / `settings_file_for_climate` / `stars.save_photochem_spectrum` is valid Photochem usage.\n"
            "- Pressures passed to climate `P_i` and `bc_type='press'` must be in dynes/cm^2 (multiply bar values by 1e6).\n"
            "- The code executor already sets `LD_LIBRARY_PATH` to the COAI `.venv/lib` (OpenSSL 3.2+ for Photochem's libcurl). "
            "If you still see `OPENSSL_3.2.0 not found`, print `LD_LIBRARY_PATH` and stop — do NOT invent an analytic photochemistry fallback and do NOT treat that ImportError as 'Photochem unavailable'.\n"
            "- Only print `FRAMEWORK_OK: photochem` after a successful Photochem solver call "
            "(`find_steady_state`, climate `surface_temperature`/`RCE`, or documented gas-giant solve).\n"
        )
        self.engineer_append_instructions += (
            "\n\n"
            "**CANTERA RUNTIME CONTEXT (authoritative for Cantera / thermo steps)**\n"
            "- Cantera 3.x uses snake_case attributes. Copy this pattern:\n"
            "  ```python\n"
            "  import cantera as ct\n"
            "  gas = ct.Solution('gri30.yaml')\n"
            "  gas.TP = 298.15, ct.one_atm\n"
            "  mu_rt = gas.standard_gibbs_RT  # 1-D array, dimensionless mu/RT\n"
            "  i_h2o = gas.species_index('H2O')\n"
            "  i_h2 = gas.species_index('H2')\n"
            "  i_o2 = gas.species_index('O2')\n"
            "  dG = (mu_rt[i_h2o] - mu_rt[i_h2] - 0.5*mu_rt[i_o2]) * ct.gas_constant * gas.T\n"
            "  print('dG_J_per_kmol', dG)\n"
            "  print('FRAMEWORK_OK: cantera')\n"
            "  ```\n"
            "- Never use camelCase: `standardGibbs_RT`, `chemPotentials`. `gas.gibbs_mole` is a scalar mixture value, not per-species.\n"
            "- Optional per-species array: `gas.chemical_potentials` (J/kmol).\n"
            "- gri30.yaml does **not** contain ions (H+, e-), aqueous species, or S8. For those, use NIST/JANAF tabulated DeltaH/DeltaS. Do not spend retries inventing Cantera species names.\n"
        )
        self.engineer_append_instructions += cuda.engineer_instructions()
        self.researcher_append_instructions = experiment_researcher_prompt.format(
            research_idea = research_idea,
            methodology = methodology,
        )

    @property
    def _final_plan_path(self) -> Path:
        return Path(self.experiment_dir) / "planning" / "final_plan.json"

    def _is_degenerate_plan(self) -> bool:
        """Detect the empty/fallback plan that skips all computation.

        When the planner emits an empty message, cmbagent's formatter injects a
        single-step "Draft a concise results summary" plan assigned to the
        researcher. No engineer ever runs, so no figures/results are produced.
        We treat any plan with no engineer step (when the engineer is an
        involved agent) as degenerate.
        """
        if "engineer" not in self.involved_agents:
            return False
        plan_path = self._final_plan_path
        if not plan_path.is_file():
            # No plan written at all -> treat as degenerate so we retry.
            return True
        try:
            plan = json.loads(plan_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return True
        sub_tasks = plan.get("sub_tasks") or []
        if not sub_tasks:
            return True
        has_engineer_step = any(
            isinstance(step, dict)
            and "engineer" in str(step.get("sub_task_agent", "")).lower()
            for step in sub_tasks
        )
        return not has_engineer_step

    def run_experiment(self, data_description: str, **kwargs):
        """
        Run the experiment.
        TODO: improve docstring
        """

        print(f"Engineer model: {self.engineer_model}")
        print(f"Researcher model: {self.researcher_model}")
        print(f"Plot reviewer model: {self.plot_reviewer_model}")
        print(f"Planner model: {self.planner_model}")
        print(f"Plan reviewer model: {self.plan_reviewer_model}")
        print(f"Max n attempts: {self.max_n_attempts}")
        print(f"Max n steps: {self.max_n_steps}")
        print(f"Restart at step: {self.restart_at_step}")
        print(f"Hardware constraints: {self.hardware_constraints}")

        # The planner intermittently returns an empty message, which cmbagent
        # silently turns into a degenerate "write a summary" plan with no
        # engineer step -> no code runs -> no figures. Re-plan a few times
        # before giving up. We only auto-retry on a fresh run (not a resume).
        max_plan_attempts = int(os.getenv("DENARIO_MAX_PLAN_ATTEMPTS", "3"))
        results = None
        for attempt in range(1, max_plan_attempts + 1):
            results = self._run_deep_research(data_description)
            if self.restart_at_step >= 0:
                break
            if not self._is_degenerate_plan():
                break
            if attempt < max_plan_attempts:
                print(
                    f"[warn] Planning produced a degenerate plan with no engineer "
                    f"step (attempt {attempt}/{max_plan_attempts}). The planner "
                    f"likely returned an empty response. Re-planning from scratch..."
                )
        if self.restart_at_step < 0 and self._is_degenerate_plan():
            raise RuntimeError(
                "Experiment planning failed: after "
                f"{max_plan_attempts} attempts the planner only produced a "
                "degenerate plan with no engineer/computational step, so no "
                "results or figures would be generated. Aborting before paper "
                "generation. Re-run the experiment (the planner failure is "
                "intermittent), or set DENARIO_MAX_PLAN_ATTEMPTS higher."
            )

        chat_history = results['chat_history']
        final_context = results['final_context']
        self._finalize_results(chat_history, final_context)
        return None

    def _run_deep_research(self, data_description: str):
        """Single planning+control pass through cmbagent."""
        return cmbagent.deep_research(data_description,
                            n_plan_reviews = 1,
                            max_n_attempts = self.max_n_attempts,
                            max_plan_steps = self.max_n_steps,
                            max_rounds_control = 500,
                            engineer_model = self.engineer_model,
                            researcher_model = self.researcher_model,
                            planner_model = self.planner_model,
                            plan_reviewer_model = self.plan_reviewer_model,
                            idea_maker_model = self.orchestration_model,
                            idea_hater_model = self.orchestration_model,
                            camb_context_model = self.orchestration_model,
                            plot_reviewer_model = self.plot_reviewer_model,
                            plan_instructions=self.planner_append_instructions,
                            researcher_instructions=self.researcher_append_instructions,
                            engineer_instructions=self.engineer_append_instructions,
                            work_dir = self.experiment_dir,
                            api_keys = self.api_keys,
                            restart_at_step = self.restart_at_step,
                            hardware_constraints = self.hardware_constraints,
                            default_llm_model = self.orchestration_model,
                            default_formatter_model = self.formatter_model,
                            skills = self.skills,
                            )

    def _finalize_results(self, chat_history, final_context):
        """Extract the results report and collect figures from a completed run."""
        try:
            task_result = get_task_result(chat_history, 'researcher_response_formatter')
        except Exception:
            attempts_used = final_context.get("n_attempts", "unknown")
            max_attempts = final_context.get("max_n_attempts", "unknown")
            summary = final_context.get("previous_steps_execution_summary", "")
            exhausted = final_context.get("exhausted_steps") or []
            exhausted_txt = (
                f"- Exhausted steps: {exhausted}\n" if exhausted else ""
            )
            task_result = (
                "```markdown\n"
                "# Partial Results\n\n"
                "A final researcher-formatted report was not produced before termination.\n\n"
                f"- Attempts used: {attempts_used}/{max_attempts}\n"
                f"{exhausted_txt}\n"
                "## Latest execution summary\n\n"
                f"{summary}\n"
                "```"
            )
            
        MD_CODE_BLOCK_PATTERN = r"```[ \t]*(?:markdown)[ \t]*\r?\n(.*)\r?\n[ \t]*```"
        matches = re.findall(MD_CODE_BLOCK_PATTERN, task_result, flags=re.DOTALL)
        extracted_results = matches[0] if matches else task_result
        clean_results = re.sub(r'^<!--.*?-->\s*\n', '', extracted_results)
        self.results = clean_results
        displayed_images = final_context.get('displayed_images', [])
        self.plot_paths = self._collect_plot_paths(displayed_images, final_context)

        return None

    def _load_experiment_dossiers(self, final_context: dict | None) -> list[dict]:
        """Load critic dossiers from context or disk under the experiment directory."""
        dossiers: list[dict] = []
        if isinstance(final_context, dict):
            raw = final_context.get("figure_dossiers")
            if isinstance(raw, list):
                dossiers.extend(item for item in raw if isinstance(item, dict))
        search_roots = [
            Path(self.experiment_dir) / "control" / "data" / FIGURE_DOSSIERS_FILE,
            Path(self.experiment_dir) / "data" / FIGURE_DOSSIERS_FILE,
        ]
        for path in Path(self.experiment_dir).rglob(FIGURE_DOSSIERS_FILE):
            search_roots.append(path)
        seen: set[Path] = set()
        for path in search_roots:
            try:
                resolved = path.resolve()
            except OSError:
                continue
            if resolved in seen or not path.is_file():
                continue
            seen.add(resolved)
            loaded = load_figure_dossiers(path)
            existing_keys = {
                (item.get("filename"), item.get("path")) for item in dossiers
            }
            for item in loaded:
                key = (item.get("filename"), item.get("path"))
                if key not in existing_keys:
                    dossiers.append(item)
                    existing_keys.add(key)
        return dossiers

    def _collect_plot_paths(
        self,
        displayed_images: list[str] | None,
        final_context: dict | None = None,
    ) -> list[str]:
        """Return curated preprint figures for the paper writers.

        Only ACCEPTABLE critic-approved plots are copied (capped). The whole
        experiment tree is no longer vacuumed for every PNG. A
        ``figure_dossiers.json`` sidecar is written next to the kept files.
        """
        image_exts = {".png", ".jpg", ".jpeg", ".pdf", ".svg", ".gif"}
        dossiers = self._load_experiment_dossiers(final_context)
        curated = curate_paper_figures(dossiers, max_figures=MAX_PAPER_FIGURES)

        candidates: list[Path] = []
        kept_dossiers: list[dict] = []

        def _append_unique(path: Path, dossier: dict | None = None) -> None:
            if not path.is_file() or path.suffix.lower() not in image_exts:
                return
            resolved = path.resolve()
            if any(existing.resolve() == resolved for existing in candidates):
                return
            candidates.append(path)
            if dossier is not None:
                kept_dossiers.append(dossier)

        if curated:
            for item in curated:
                raw = item.get("path") or ""
                name = item.get("filename") or ""
                for option in filter(None, [raw, name]):
                    path = Path(option)
                    if not path.is_file() and name:
                        matches = [
                            p for p in Path(self.experiment_dir).rglob(name)
                            if p.is_file() and "paper" not in p.parts
                        ]
                        if matches:
                            path = matches[0]
                    if path.is_file():
                        _append_unique(path, item)
                        break
        else:
            saved = parse_figure_saved_lines(
                str((final_context or {}).get("last_execution_output") or "")
                + "\n"
                + str((final_context or {}).get("previous_steps_execution_summary") or "")
                + "\n"
                + str(getattr(self, "results", "") or "")
            )
            for raw, purpose in saved:
                path = Path(raw)
                if not path.is_file():
                    matches = [
                        p for p in Path(self.experiment_dir).rglob(Path(raw).name)
                        if p.is_file() and "paper" not in p.parts
                    ]
                    path = matches[0] if matches else path
                if path.is_file():
                    _append_unique(
                        path,
                        {
                            "filename": path.name,
                            "path": str(path),
                            "verdict": "ACCEPTABLE",
                            "preprint_ready": True,
                            "scientific_purpose": purpose,
                            "scientific_priority": 2,
                        },
                    )
            if not candidates:
                for image_path in displayed_images or []:
                    _append_unique(Path(image_path))
            candidates = candidates[:MAX_PAPER_FIGURES]
            kept_dossiers = kept_dossiers[:MAX_PAPER_FIGURES]

        if not candidates:
            print("Collected 0 plot file(s) for paper generation.")
            return []

        collected_dir = Path(self.experiment_dir) / "collected_plots"
        collected_dir.mkdir(exist_ok=True)
        collected_paths: list[str] = []
        used_names: set[str] = set()
        paper_dossiers: list[dict] = []

        for index, source in enumerate(candidates):
            stem = source.stem
            suffix = source.suffix
            target_name = source.name
            counter = 1
            while target_name in used_names:
                target_name = f"{stem}_{counter}{suffix}"
                counter += 1
            used_names.add(target_name)

            target = collected_dir / target_name
            if source.resolve() != target.resolve():
                shutil.copy2(source, target)
            collected_paths.append(str(target))

            dossier = dict(kept_dossiers[index]) if index < len(kept_dossiers) else {
                "filename": target_name,
                "verdict": "ACCEPTABLE",
                "preprint_ready": True,
            }
            dossier["filename"] = target_name
            dossier["path"] = str(target)
            paper_dossiers.append(dossier)

        dossier_path = collected_dir / FIGURE_DOSSIERS_FILE
        save_figure_dossiers(dossier_path, paper_dossiers)
        collected_paths.append(str(dossier_path))
        print(
            f"Collected {len(paper_dossiers)} curated plot file(s) "
            f"(cap {MAX_PAPER_FIGURES}) for paper generation."
        )
        return collected_paths


