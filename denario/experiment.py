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
from .utils import create_work_dir, get_task_result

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
                 max_n_steps: int = 6,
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
            "  `FRAMEWORK_OK: poseidon` will be rejected and retried, so make the real run succeed."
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
            "- For climate-only steps, `AdiabatClimate` + `species_file_for_climate` / `settings_file_for_climate` / `stars.save_photochem_spectrum` is valid Photochem usage.\n"
            "- Pressures passed to climate `P_i` and `bc_type='press'` must be in dynes/cm^2 (multiply bar values by 1e6).\n"
            "- The code executor already sets `LD_LIBRARY_PATH` to the COAI `.venv/lib` (OpenSSL 3.2+ for Photochem's libcurl). "
            "If you still see `OPENSSL_3.2.0 not found`, print `LD_LIBRARY_PATH` and stop — do NOT invent an analytic photochemistry fallback and do NOT treat that ImportError as 'Photochem unavailable'.\n"
            "- Only print `FRAMEWORK_OK: photochem` after a successful Photochem solver call "
            "(`find_steady_state`, climate `surface_temperature`/`RCE`, or documented gas-giant solve).\n"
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
            task_result = (
                "```markdown\n"
                "# Partial Results\n\n"
                "A final researcher-formatted report was not produced before termination.\n\n"
                f"- Attempts used: {attempts_used}/{max_attempts}\n\n"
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
        self.plot_paths = self._collect_plot_paths(displayed_images)

        return None

    def _collect_plot_paths(self, displayed_images: list[str] | None) -> list[str]:
        """Return displayed/generated figures that should be passed to paper agents."""
        image_exts = {".png", ".jpg", ".jpeg", ".pdf", ".svg"}
        candidates: list[Path] = []

        for image_path in displayed_images or []:
            path = Path(image_path)
            if path.exists() and path.suffix.lower() in image_exts:
                candidates.append(path)

        for path in Path(self.experiment_dir).rglob("*"):
            if not path.is_file() or path.suffix.lower() not in image_exts:
                continue
            if "paper" in path.parts:
                continue
            candidates.append(path)

        unique_paths: list[Path] = []
        seen: set[Path] = set()
        for path in candidates:
            resolved = path.resolve()
            if resolved not in seen:
                seen.add(resolved)
                unique_paths.append(path)

        if not unique_paths:
            return []

        collected_dir = Path(self.experiment_dir) / "collected_plots"
        collected_dir.mkdir(exist_ok=True)
        collected_paths: list[str] = []
        used_names: set[str] = set()

        for source in unique_paths:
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

        print(f"Collected {len(collected_paths)} plot file(s) for paper generation.")
        return collected_paths


