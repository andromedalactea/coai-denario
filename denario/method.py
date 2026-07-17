import re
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
from .prompts.method import method_planner_prompt, method_researcher_prompt
from .utils import create_work_dir, get_task_result

class Method:
    """
    This class is used to develop a research project methodology based on the data of interest and the project idea.

    Args:
        work_dir: working directory.
    """

    def __init__(self,
                 research_idea: str,
                 keys: KeyManager,
                 work_dir: str | Path,
                 researcher_model = "gpt-5.4-nano",
                 planner_model = "gpt-5.4-nano",
                 plan_reviewer_model = "gpt-5.4-nano",
                 orchestration_model = "gpt-5.4-nano",
                 formatter_model = "gpt-5.4-nano",
                 engineer_model = None,
                 skills: list[str] | None = None,
                ):
        
        self.skills = skills or []
        self.researcher_model = researcher_model
        self.planner_model = planner_model
        self.plan_reviewer_model = plan_reviewer_model
        self.orchestration_model = orchestration_model
        self.formatter_model = formatter_model
        # Default engineer to the same model as the researcher so mixed
        # OpenRouter/OpenAI stacks don't leave a stale OpenRouter base_url on
        # the engineer when only orchestration uses DeepSeek.
        self.engineer_model = engineer_model or researcher_model
        self.api_keys = keys

        self.method_dir = create_work_dir(work_dir, "method")

        # Set prompts
        self.planner_append_instructions = method_planner_prompt.format(research_idea=research_idea)
        self.researcher_append_instructions = method_researcher_prompt.format(research_idea=research_idea)

    def develop_method(self, data_description: str) -> str:
        """
        Develops the methods based on the data description.

        Args:
            data_description: description of the data and tools to be used.
        """

        results = cmbagent.deep_research(data_description,
                              n_plan_reviews = 1,
                              max_n_attempts = 4,
                              max_plan_steps = 4,
                              researcher_model = self.researcher_model,
                              engineer_model = self.engineer_model,
                              planner_model = self.planner_model,
                              plan_reviewer_model = self.plan_reviewer_model,
                              plan_instructions = self.planner_append_instructions,
                              researcher_instructions = self.researcher_append_instructions,
                              work_dir = self.method_dir,
                              api_keys = self.api_keys,
                              default_llm_model = self.orchestration_model,
                              default_formatter_model = self.formatter_model,
                              skills = self.skills,
                             )
        
        chat_history = results['chat_history']
        
        try:
            task_result = get_task_result(chat_history,'researcher_response_formatter')
        except Exception as e:
            raise e
        
        MD_CODE_BLOCK_PATTERN = r"```[ \t]*(?:markdown)[ \t]*\r?\n(.*)\r?\n[ \t]*```"
        extracted_methodology = re.findall(MD_CODE_BLOCK_PATTERN, task_result, flags=re.DOTALL)[0]
        clean_methodology = re.sub(r'^<!--.*?-->\s*\n', '', extracted_methodology)
        return clean_methodology
