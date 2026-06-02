import re
import os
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
                ):
        
        self.engineer_model = engineer_model
        self.researcher_model = researcher_model
        self.planner_model = planner_model
        self.plan_reviewer_model = plan_reviewer_model
        self.restart_at_step = restart_at_step
        if hardware_constraints is None:
            hardware_constraints = ""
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
        self.researcher_append_instructions = experiment_researcher_prompt.format(
            research_idea = research_idea,
            methodology = methodology,
        )

    def run_experiment(self, data_description: str, **kwargs):
        """
        Run the experiment.
        TODO: improve docstring
        """

        print(f"Engineer model: {self.engineer_model}")
        print(f"Researcher model: {self.researcher_model}")
        print(f"Planner model: {self.planner_model}")
        print(f"Plan reviewer model: {self.plan_reviewer_model}")
        print(f"Max n attempts: {self.max_n_attempts}")
        print(f"Max n steps: {self.max_n_steps}")
        print(f"Restart at step: {self.restart_at_step}")
        print(f"Hardware constraints: {self.hardware_constraints}")

        results = cmbagent.deep_research(data_description,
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
                            plan_instructions=self.planner_append_instructions,
                            researcher_instructions=self.researcher_append_instructions,
                            engineer_instructions=self.engineer_append_instructions,
                            work_dir = self.experiment_dir,
                            api_keys = self.api_keys,
                            restart_at_step = self.restart_at_step,
                            hardware_constraints = self.hardware_constraints,
                            default_llm_model = self.orchestration_model,
                            default_formatter_model = self.formatter_model
                            )
        chat_history = results['chat_history']
        final_context = results['final_context']
        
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
        self.plot_paths = final_context.get('displayed_images', [])

        return None


