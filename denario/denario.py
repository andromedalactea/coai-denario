from typing import List
import asyncio
import time
import os
import shutil
import json
from pathlib import Path
from PIL import Image 

try:
    import cmbagent  # type: ignore
except ImportError:
    from cmbagent import cmbagent  # type: ignore

# Some local checkouts expose `cmbagent` as a namespace package where the
# public API lives at `cmbagent.cmbagent`.
if not hasattr(cmbagent, "get_keywords") or not hasattr(cmbagent, "preprocess_task"):
    from cmbagent import cmbagent as cmbagent  # type: ignore

from .config import DEFAUL_PROJECT_NAME, INPUT_FILES, PLOTS_FOLDER, DESCRIPTION_FILE, IDEA_FILE, METHOD_FILE, RESULTS_FILE, LITERATURE_FILE, DOCS_CONTEXT_FOLDER, DOCS_CONTEXT_FILE
from .research import Research
from .key_manager import KeyManager
from .llm import LLM, models
from .paper_agents.journal import Journal
from .idea import Idea
from .method import Method
from .experiment import Experiment
from .paper_agents.agents_graph import build_graph
from .utils import llm_parser, input_check, check_file_paths, in_notebook
from .langgraph_agents.agents_graph import build_lg_graph
from .framework_docs_context import (
    build_docs_requests,
    call_docs_mcp_read_framework_documentation,
    infer_frameworks_from_research_text,
    render_docs_context_markdown,
    replace_or_append_docs_context_block,
)

preprocess_task = cmbagent.preprocess_task

class Denario:
    """
    Denario main class. Allows to set the data and tools description, generate a research idea, generate methodology and compute the results. The it can generate the latex draft of a scientific article with a given journal style from the computed results.
    
    It uses two main backends:

    - `cmbagent`,  for detailed planning and control involving numerous agents for the idea, methods and results generation.
    - `langgraph`, for faster idea and method generation, and for the paper writing.

    Args:
        research: Research object to use as initial state. If `None`, a default Research() is 
            created (and may be populated from files in project_dir/input_files via set_all()).
        project_dir: Directory project. If `None`, create a `project` folder in the current directory.
        clear_project_dir: Clear all files in project directory when initializing if `True`.
    """

    def __init__(self,
                 research: Research | None = None,
                 project_dir: str | None = None, 
                 clear_project_dir: bool = False,
                 skills: list[str] | None = None,
                 ):
        
        # Skills activated by default for every cmbagent-backed stage
        # (idea/method/results). Individual calls can override via their own
        # ``skills`` argument. See ``Denario.available_skills()``.
        self.skills = list(skills) if skills else []

        if project_dir is None:
            project_dir = os.path.join( os.getcwd(), DEFAUL_PROJECT_NAME )
        if not os.path.exists(project_dir):
            os.mkdir(project_dir)

        if research is None:
            research = Research()  # Initialize with default values
        self.research = research
        self.clear_project_dir = clear_project_dir

        if os.path.exists(project_dir) and clear_project_dir:
            shutil.rmtree(project_dir)
            os.makedirs(project_dir, exist_ok=True)
        self.project_dir = project_dir

        self.plots_folder = os.path.join(self.project_dir, INPUT_FILES, PLOTS_FOLDER)
        # Ensure the folder exists
        os.makedirs(self.plots_folder, exist_ok=True)

        self._setup_input_files()

        # Get keys from environment if they exist
        self.keys = KeyManager()
        self.keys.get_keys_from_env()

        self.run_in_notebook = in_notebook()

        self.set_all()

    def _setup_input_files(self) -> None:
        input_files_dir = os.path.join(self.project_dir, INPUT_FILES)
        
        # If directory exists and want to clear it, remove it and all its contents
        if os.path.exists(input_files_dir) and self.clear_project_dir:
            shutil.rmtree(input_files_dir)
            
        # Create fresh input_files directory
        os.makedirs(input_files_dir, exist_ok=True)

    def reset(self) -> None:
        """Reset Research object"""

        self.research = Research()

    #---
    # Skills
    #---

    @staticmethod
    def available_skills() -> list[dict]:
        """List the skills that can be attached to the agents.

        Each entry has ``name``, ``description`` and the ``agents`` it targets.
        Skills are reusable text capabilities (e.g. ``best_plots``) injected
        into the relevant agents' instructions. Add a new skill by dropping a
        Markdown file in cmbagent's ``skills/library/`` folder (or any folder
        listed in the ``CMBAGENT_SKILLS_PATH`` environment variable).
        """
        return cmbagent.available_skills()

    def set_skills(self, skills: list[str] | None) -> None:
        """Set the default skills applied to all cmbagent-backed stages."""
        self.skills = list(skills) if skills else []

    def _resolve_skills(self, skills: list[str] | None) -> list[str]:
        """Per-call override of skills, falling back to the instance default."""
        return list(skills) if skills is not None else list(self.skills)

    #---
    # Setters
    #---

    def setter(self, field: str | None, file: str) -> str:
        """Base method for setting the content of idea, method or results."""

        if field is None:
            try:
                with open(os.path.join(self.project_dir, INPUT_FILES, file), 'r') as f:
                    field = f.read()
            except FileNotFoundError:
                raise FileNotFoundError("Please provide an input string or path to a markdown file.")

        field = input_check(field)
                
        with open(os.path.join(self.project_dir, INPUT_FILES, file), 'w') as f:
            f.write(field)

        return field

    def set_data_description(self, data_description: str | None = None) -> None:
        """
        Set the description of the data and tools to be used by the agents.

        Args:
            data_description: String or path to markdown file including the description of the tools and data. If None, assume that a `data_description.md` is present in `project_dir/input_files`.
        """

        self.research.data_description = self.setter(data_description, DESCRIPTION_FILE)

        check_file_paths(self.research.data_description)

    def set_idea(self, idea: str | None = None) -> None:
        """Manually set an idea, either directly from a string or providing the path of a markdown file with the idea."""

        self.research.idea = self.setter(idea, IDEA_FILE)

    def set_method(self, method: str | None = None) -> None:
        """Manually set methods, either directly from a string or providing the path of a markdown file with the methods."""
        
        self.research.methodology = self.setter(method, METHOD_FILE)

    def set_results(self, results: str | None = None) -> None:
        """Manually set the results, either directly from a string or providing the path of a markdown file with the results."""
        
        self.research.results = self.setter(results, RESULTS_FILE)

    def set_plots(self, plots: list[str] | list[Image.Image] | None = None) -> None:
        """Manually set the plots from their path."""

        if plots is None:
            plots = [str(p) for p in (Path(self.project_dir) / "input_files" / "Plots").glob("*.png")]

        for i, plot in enumerate(plots):
            if isinstance(plot,str):
                plot_path= Path(plot)
                img = Image.open(plot_path)
                plot_name = str(plot_path.name)
            else:
                img = plot
                plot_name = f"plot_{i}.png"
            
            img.save( os.path.join(self.project_dir, INPUT_FILES, PLOTS_FOLDER, plot_name) )

    def set_all(self) -> None:
        """Set all Research fields if present in the working directory"""

        for setter in (
            self.set_data_description,
            self.set_idea,
            self.set_method,
            self.set_results,
            self.set_plots,
        ):
            try:
                setter()
            except FileNotFoundError:
                pass

    #---
    # Printers
    #---

    def printer(self, content: str) -> None:
        """Method to show the content depending on the execution environment, whether Jupyter notebook or Python script."""

        if self.run_in_notebook:
            from IPython.display import display, Markdown
            display(Markdown(content))
        else:
            print(content)

    def show_data_description(self) -> None:
        """Show the data description set by the `set_data_description` method."""

        self.printer(self.research.data_description)

    def show_idea(self) -> None:
        """Show the provided or generated idea by the `set_idea` or `get_idea` methods."""

        self.printer(self.research.idea)

    def show_method(self) -> None:
        """Show the provided or generated methods by `set_method` or `get_method`."""

        self.printer(self.research.methodology)

    def show_results(self) -> None:
        """Show the obtained results."""

        self.printer(self.research.results)

    def show_keywords(self) -> None:
        """Show the keywords."""

        print(self.research.keywords)

        if isinstance(self.research.keywords, dict):
            # Handle dict format (AAS keywords with URLs)
            keyword_list = "\n".join(
                                [f"- [{keyword}]({self.research.keywords[keyword]})" for keyword in self.research.keywords]
                            )
        else:
            # Handle list format (UNESCO keywords)
            keyword_list = "\n".join([f"- {keyword}" for keyword in self.research.keywords])
        
        self.printer(keyword_list)

    #---
    # Generative modules
    #---

    def enhance_data_description(self,
                                 summarizer_model: str, 
                                 summarizer_response_formatter_model: str) -> None:
        """
        Enhance the data description using the preprocess_task from cmbagent.

        Args:
            summarizer_model: LLM to be used for summarization.
            summarizer_response_formatter_model: LLM to be used for formatting the summarization response.
        """

        # Check if data description exists
        if not hasattr(self.research, 'data_description') or not self.research.data_description:
            # Try to load from file if it exists
            try:
                with open(os.path.join(self.project_dir, INPUT_FILES, DESCRIPTION_FILE), 'r') as f:
                    self.research.data_description = f.read()
            except FileNotFoundError:
                raise ValueError("No data description found. Please set a data description first before enhancing it.")

        # Get the enhanced text from preprocess_task
        enhanced_text = preprocess_task(self.research.data_description,
                                        work_dir = self.project_dir,
                                        summarizer_model = summarizer_model,
                                        summarizer_response_formatter_model = summarizer_response_formatter_model
                                        )
        
        # Debug: Check if the enhanced text is different from original
        print(f"Original text length: {len(self.research.data_description)}")
        print(f"Enhanced text length: {len(enhanced_text)}")
        print(f"Texts are different: {self.research.data_description != enhanced_text}")
        
        # If the enhanced text is the same as original, try reading from enhanced_input.md
        if self.research.data_description == enhanced_text:
            enhanced_input_path = os.path.join(self.project_dir, "enhanced_input.md")
            if os.path.exists(enhanced_input_path):
                print("Reading enhanced content from enhanced_input.md")
                with open(enhanced_input_path, 'r', encoding='utf-8') as f:
                    enhanced_text = f.read()
                print(f"Enhanced text from file length: {len(enhanced_text)}")
        
        # Update the research object with enhanced text
        self.research.data_description = enhanced_text

        # Create the input_files directory if it doesn't exist
        input_files_dir = os.path.join(self.project_dir, INPUT_FILES)
        if not os.path.exists(input_files_dir):
            os.makedirs(input_files_dir, exist_ok=True)

        # Write the enhanced text to data_description.md
        with open(os.path.join(input_files_dir, DESCRIPTION_FILE), 'w', encoding='utf-8') as f:
            f.write(enhanced_text)

        # set the enhanced text to the research object
        self.research.data_description = enhanced_text
            
        print(f"Enhanced text written to: {os.path.join(input_files_dir, DESCRIPTION_FILE)}")

    def add_framework_docs_context(
        self,
        frameworks: list[str] | None = None,
        max_documents_per_framework: int = 8,
        include_catalog: bool = False,
        timeout_seconds: int = 90,
        strict: bool = False,
    ) -> dict:
        """
        Retrieve framework documentation via docs MCP and append adapted context to data description.

        This method is intended to run after the project idea is available and before `get_method()`.

        Args:
            frameworks: Explicit framework keys (e.g., `["poseidon"]`). If None, infer from current research text.
            max_documents_per_framework: Maximum number of docs selected per framework.
            include_catalog: Whether to include framework catalog metadata in MCP response.
            timeout_seconds: Timeout for MCP stdio calls.
            strict: If True, raise on MCP retrieval failures; otherwise keep data description unchanged on failure.

        Returns:
            Dictionary with request summary and artifact paths.
        """

        if self.research.data_description == "":
            with open(os.path.join(self.project_dir, INPUT_FILES, DESCRIPTION_FILE), "r") as f:
                self.research.data_description = f.read()

        idea_text = self.research.idea.strip()
        if idea_text == "":
            idea_path = os.path.join(self.project_dir, INPUT_FILES, IDEA_FILE)
            if os.path.exists(idea_path):
                with open(idea_path, "r") as f:
                    idea_text = f.read().strip()

        methodology_text = self.research.methodology.strip()
        if methodology_text == "":
            method_path = os.path.join(self.project_dir, INPUT_FILES, METHOD_FILE)
            if os.path.exists(method_path):
                with open(method_path, "r") as f:
                    methodology_text = f.read().strip()

        research_text = "\n\n".join(
            [
                self.research.data_description,
                idea_text,
                methodology_text,
            ]
        ).strip()

        if frameworks is None:
            frameworks = infer_frameworks_from_research_text(research_text)

        grouped_requests = build_docs_requests(
            frameworks=frameworks,
            research_text=research_text,
            max_documents=max_documents_per_framework,
        )
        if len(grouped_requests) == 0:
            message = "No docs requests were generated from the current research state."
            if strict:
                raise ValueError(message)
            print(message)
            return {
                "requested_groups": [],
                "resolved": 0,
                "appended_chars": 0,
                "artifacts": {},
            }

        print("Retrieving framework docs context via MCP...")
        print(f"Framework groups: {[group['framework'] for group in grouped_requests]}")
        for group in grouped_requests:
            print(f" - {group['framework']}: {len(group['document_ids'])} docs")

        try:
            mcp_response = call_docs_mcp_read_framework_documentation(
                requests=grouped_requests,
                include_catalog=include_catalog,
                timeout_seconds=timeout_seconds,
            )
        except Exception as exc:
            if strict:
                raise
            print(f"Warning: failed to retrieve docs context from MCP: {exc}")
            return {
                "requested_groups": grouped_requests,
                "resolved": 0,
                "appended_chars": 0,
                "artifacts": {},
                "error": str(exc),
            }

        payload = mcp_response.payload
        docs_context = render_docs_context_markdown(payload, grouped_requests)
        updated_data_description = replace_or_append_docs_context_block(
            self.research.data_description,
            docs_context,
        )

        input_files_dir = os.path.join(self.project_dir, INPUT_FILES)
        os.makedirs(input_files_dir, exist_ok=True)
        docs_context_dir = os.path.join(input_files_dir, DOCS_CONTEXT_FOLDER)
        os.makedirs(docs_context_dir, exist_ok=True)

        timestamp = time.strftime("%Y%m%d_%H%M%S")
        request_path = os.path.join(docs_context_dir, f"mcp_request_{timestamp}.json")
        response_path = os.path.join(docs_context_dir, f"mcp_response_{timestamp}.json")
        report_path = os.path.join(docs_context_dir, f"docs_context_report_{timestamp}.md")
        latest_context_path = os.path.join(docs_context_dir, DOCS_CONTEXT_FILE)

        with open(request_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "requests": grouped_requests,
                    "include_catalog": include_catalog,
                    "timeout_seconds": timeout_seconds,
                },
                f,
                indent=2,
            )
        with open(response_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(
                "\n".join(
                    [
                        "# Docs Context Retrieval Report",
                        "",
                        f"- Requested groups: {len(grouped_requests)}",
                        f"- Requested docs: {sum(len(group['document_ids']) for group in grouped_requests)}",
                        f"- Resolved docs: {payload.get('resolved', 0)}",
                        f"- Timestamp: {timestamp}",
                        "",
                        "## Selected framework/doc IDs",
                        *[
                            f"- `{group['framework']}`: {', '.join(group['document_ids'])}"
                            for group in grouped_requests
                        ],
                        "",
                        "## Context block preview",
                        "",
                        docs_context[:6000] + ("\n\n[... truncated ...]\n" if len(docs_context) > 6000 else ""),
                    ]
                )
            )
        with open(latest_context_path, "w", encoding="utf-8") as f:
            f.write(docs_context)

        with open(os.path.join(input_files_dir, DESCRIPTION_FILE), "w", encoding="utf-8") as f:
            f.write(updated_data_description)

        self.research.data_description = updated_data_description

        appended_chars = len(docs_context)
        print(f"Docs context retrieved: resolved {payload.get('resolved', 0)} / requested {payload.get('requested', 0)} docs.")
        print(f"Docs context appended chars: {appended_chars}")
        print(f"Docs context artifacts saved in: {docs_context_dir}")

        if mcp_response.stderr_tail.strip() != "":
            stderr_log_path = os.path.join(docs_context_dir, f"mcp_stderr_{timestamp}.log")
            with open(stderr_log_path, "w", encoding="utf-8") as f:
                f.write(mcp_response.stderr_tail)
        else:
            stderr_log_path = ""

        return {
            "requested_groups": grouped_requests,
            "resolved": payload.get("resolved", 0),
            "appended_chars": appended_chars,
            "artifacts": {
                "request": request_path,
                "response": response_path,
                "report": report_path,
                "context": latest_context_path,
                "stderr": stderr_log_path,
            },
        }

    def get_idea(self,
                 mode = "fast",
                 llm: LLM | str = models["deepseek/deepseek-v4-flash"],
                 idea_maker_model: LLM | str = models["deepseek/deepseek-v4-flash"],
                 idea_hater_model: LLM | str = models["deepseek/deepseek-v4-flash"],
                 planner_model: LLM | str = models["deepseek/deepseek-v4-flash"],
                 plan_reviewer_model: LLM | str = models["deepseek/deepseek-v4-flash"],
                 orchestration_model: LLM | str = models["deepseek/deepseek-v4-flash"],
                 formatter_model: LLM | str = models["deepseek/deepseek-v4-flash"],
                 skills: list[str] | None = None,
                 top_n: int = 1,
                 **open_coscientist_kwargs,
                ):
        """Generate an idea making use of the data and tools described in `data_description.md`.

        Args:
            mode: ``"fast"``, ``"cmbagent"``, or ``"open_coscientist"``.
            llm: the LLM to be used for the fast mode.
            idea_maker_model: the LLM to be used for the idea maker agent.
            idea_hater_model: the LLM to be used for the idea hater agent.
            planner_model: the LLM to be used for the planner agent.
            plan_reviewer_model: the LLM to be used for the plan reviewer agent.
            orchestration_model: the LLM to be used for the orchestration of the agents.
            formatter_model: the LLM to be used for formatting the responses of the agents.
            top_n: for ``open_coscientist``, how many top Elo hypotheses become
                Denario threads (default 1 = best hypothesis only).
            **open_coscientist_kwargs: forwarded to :meth:`get_idea_open_coscientist`.
        """

        print(f"Generating idea with {mode} mode")

        if mode == "fast":
            self.get_idea_fast(llm=llm)
            return None
        elif mode == "cmbagent":
            self.get_idea_cmagent(idea_maker_model=idea_maker_model,
                                  idea_hater_model=idea_hater_model,
                                  planner_model=planner_model,
                                  plan_reviewer_model=plan_reviewer_model,
                                  orchestration_model=orchestration_model,
                                  formatter_model=formatter_model,
                                  skills=skills)
            return None
        elif mode in ("open_coscientist", "opencoscientist", "coscientist"):
            return self.get_idea_open_coscientist(top_n=top_n, **open_coscientist_kwargs)
        else:
            raise ValueError(
                "Mode must be either 'fast', 'cmbagent', or 'open_coscientist'"
            )

    def get_idea_open_coscientist(
        self,
        top_n: int = 1,
        model_name: str | None = None,
        max_iterations: int | None = None,
        initial_hypotheses_count: int | None = None,
        evolution_max_count: int | None = None,
        tools_config: str | None = None,
        enable_literature_review: bool | None = None,
        enable_tool_calling: bool | None = None,
        check_mcp: bool = True,
        verbose: bool = True,
    ) -> list["Denario"]:
        """Generate ideas via open-coscientist and fan out top-N Denario threads.

        Runs literature-grounded hypothesis generation once, ranks by Elo, and
        materializes the top ``top_n`` hypotheses as Denario projects:

        - Rank 1 updates **this** instance (``idea.md`` + coscientist bibliography).
        - Ranks 2..N create sibling project dirs ``{project_dir}_h{i}``.

        When ``verbose=True`` (default), streams the same Rich live progress as
        standalone open-coscientist (``examples/run.py``).

        Each thread is ready for ``get_method_fast`` → ``get_results`` →
        ``get_paper(..., citation_source="coscientist")``.

        Returns:
            List of :class:`Denario` instances (length ``top_n``), best first.
        """
        from .idea_open_coscientist import (
            copy_data_description,
            materialize_thread_artifacts,
            run_open_coscientist,
        )

        if self.research.data_description == "":
            desc_path = os.path.join(self.project_dir, INPUT_FILES, DESCRIPTION_FILE)
            with open(desc_path, "r", encoding="utf-8") as f:
                self.research.data_description = f.read()

        print(
            f"Running open-coscientist (top_n={top_n}, verbose={verbose}) — "
            "requires Academic MCP on ACADEMIC_MCP_SERVER_URL"
        )
        oc_result = run_open_coscientist(
            self.research.data_description,
            project_dir=self.project_dir,
            top_n=top_n,
            model_name=model_name,
            max_iterations=max_iterations,
            initial_hypotheses_count=initial_hypotheses_count,
            evolution_max_count=evolution_max_count,
            tools_config=tools_config,
            enable_literature_review=enable_literature_review,
            enable_tool_calling=enable_tool_calling,
            check_mcp=check_mcp,
            verbose=verbose,
        )

        threads: list[Denario] = []
        for i, hyp in enumerate(oc_result.selected):
            if i == 0:
                den = self
            else:
                sibling_dir = f"{self.project_dir}_h{i + 1}"
                os.makedirs(sibling_dir, exist_ok=True)
                den = Denario(project_dir=sibling_dir, skills=list(self.skills))
                copy_data_description(self.project_dir, sibling_dir)
                den.research.data_description = self.research.data_description

            paths = materialize_thread_artifacts(
                den.project_dir, oc_result, hypothesis_index=i
            )
            idea_text = Path(paths["idea_path"]).read_text(encoding="utf-8")
            den.research.idea = idea_text
            den.research.citation_source = "coscientist"
            den.research.coscientist_run_dir = oc_result.run_dir or ""
            threads.append(den)
            elo = hyp.get("elo_rating")
            preview = (hyp.get("text") or "").strip().replace("\n", " ")
            if len(preview) > 160:
                preview = preview[:157] + "..."
            print(
                f"  Thread {i + 1}/{len(oc_result.selected)}: "
                f"project={den.project_dir} elo={elo}"
            )
            print(f"    idea.md  → {paths['idea_path']} ({len(idea_text)} chars)")
            print(f"    bib      → {paths['bibliography']}")
            print(f"    preview  → {preview}")

        print(
            f"Open-coscientist complete: {len(oc_result.hypotheses)} hypotheses, "
            f"{len(threads)} Denario thread(s). "
            f"Run folder: {oc_result.run_dir}"
        )
        print(
            "Denario handoff ready: input_files/idea.md + "
            "input_files/coscientist/{bibliography.bib,references.json,meta.json}"
        )
        return threads

    def run_open_coscientist_threads(
        self,
        top_n: int = 1,
        *,
        llm: LLM | str = models["deepseek/deepseek-v4-flash"],
        journal: Journal = Journal.AAS,
        writer: str = "scientist",
        run_methods: bool = True,
        run_results: bool = True,
        run_paper: bool = True,
        **open_coscientist_kwargs,
    ) -> list["Denario"]:
        """Full fan-out: open-coscientist ideas → method → results → paper.

        Each of the top-N threads runs the downstream Denario pipeline with
        ``citation_source="coscientist"`` (no Perplexity).
        """
        threads = self.get_idea_open_coscientist(top_n=top_n, **open_coscientist_kwargs)
        for i, den in enumerate(threads, start=1):
            print(f"\n=== Denario thread {i}/{len(threads)}: {den.project_dir} ===")
            if run_methods:
                den.get_method_fast(llm=llm)
            if run_results:
                try:
                    den.get_results(
                        engineer_model=llm,
                        researcher_model=llm,
                        planner_model=llm,
                        plan_reviewer_model=llm,
                        orchestration_model=llm,
                        formatter_model=llm,
                    )
                except RuntimeError as exc:
                    print(f"[abort] get_results failed for {den.project_dir}: {exc}")
                    continue
            if run_paper:
                if not getattr(den.research, "results_ok", False):
                    print(
                        f"[abort] Skipping get_paper for {den.project_dir}: "
                        f"{getattr(den.research, 'results_failure_reason', '') or 'results not OK'}"
                    )
                else:
                    den.get_paper(
                        journal=journal,
                        llm=llm,
                        writer=writer,
                        add_citations=True,
                        citation_source="coscientist",
                    )
        return threads

    def get_idea_cmagent(self,
                    idea_maker_model: LLM | str = models["gpt-5.4-nano"],
                    idea_hater_model: LLM | str = models["gpt-5.4-nano"],
                    planner_model: LLM | str = models["gpt-5.4-nano"],
                    plan_reviewer_model: LLM | str = models["gpt-5.4-nano"],
                    orchestration_model: LLM | str = models["gpt-5.4-nano"],
                    formatter_model: LLM | str = models["gpt-5.4-nano"],
                    skills: list[str] | None = None,
                ) -> None:
        """Generate an idea making use of the data and tools described in `data_description.md` with the cmbagent backend.
        
        Args:
            idea_maker_model: the LLM to be used for the idea maker agent.
            idea_hater_model: the LLM to be used for the idea hater agent.
            planner_model: the LLM to be used for the planner agent.
            plan_reviewer_model: the LLM to be used for the plan reviewer agent.
            orchestration_model: the LLM to be used for the orchestration of the agents.
            formatter_model: the LLM to be used for formatting the responses of the agents.
        """

        # Get LLM instances
        idea_maker_model = llm_parser(idea_maker_model)
        idea_hater_model = llm_parser(idea_hater_model)
        planner_model = llm_parser(planner_model)
        plan_reviewer_model = llm_parser(plan_reviewer_model)
        orchestration_model = llm_parser(orchestration_model)
        formatter_model = llm_parser(formatter_model)
        
        if self.research.data_description == "":
            with open(os.path.join(self.project_dir, INPUT_FILES, DESCRIPTION_FILE), 'r') as f:
                self.research.data_description = f.read()

        idea = Idea(work_dir = self.project_dir,
                    idea_maker_model = idea_maker_model.name,
                    idea_hater_model = idea_hater_model.name,
                    planner_model = planner_model.name,
                    plan_reviewer_model = plan_reviewer_model.name,
                    keys=self.keys,
                    orchestration_model = orchestration_model.name,
                    formatter_model = formatter_model.name,
                    skills = self._resolve_skills(skills))
        
        idea = idea.develop_idea(self.research.data_description)
        self.research.idea = idea
        # Write idea to file
        idea_path = os.path.join(self.project_dir, INPUT_FILES, IDEA_FILE)
        with open(idea_path, 'w') as f:
            f.write(idea)

        self.idea = idea

    def get_idea_fast(self,
                      llm: LLM | str = models["deepseek/deepseek-v4-flash"],
                      iterations: int = 4,
                      verbose=False,
                      ) -> None:
        """
        Generate an idea using the idea maker - idea hater method.
        
        Args:
            llm: the LLM model to be used
            verbose: whether to stream the LLM response
        """

        # Start timer
        start_time = time.time()
        config = {"configurable": {"thread_id": "1"}, "recursion_limit":100}

        # Get LLM instance
        llm = llm_parser(llm)

        # Build graph
        graph = build_lg_graph(mermaid_diagram=False)

        # get name of data description file
        f_data_description = os.path.join(self.project_dir, INPUT_FILES, DESCRIPTION_FILE)

        # Initialize the state
        input_state = {
            "task": "idea_generation",
            "files":{"Folder": self.project_dir,
                     "data_description": f_data_description}, #name of project folder
            "llm": {"model": llm.name,                #name of the LLM model to use
                    "temperature": llm.temperature,
                    "max_output_tokens": llm.max_output_tokens,
                    "stream_verbose": verbose},
            "keys": self.keys,
            "idea": {"total_iterations": iterations},
        }
        
        # Run the graph
        graph.invoke(input_state, config) # type: ignore
        
        # End timer and report duration in minutes and seconds
        end_time = time.time()
        elapsed_time = end_time - start_time
        minutes = int(elapsed_time // 60)
        seconds = int(elapsed_time % 60)
        print(f"Idea generated in {minutes} min {seconds} sec.")

    def check_idea(self,
                   mode : str = 'semantic_scholar',
                   llm: LLM | str = models["deepseek/deepseek-v4-flash"],
                   max_iterations: int = 7,
                   verbose=False) -> str:
        """
        Use Futurehouse or Semantic Scholar to check the idea against previous literature

        Args:
            mode: either 'futurehouse' or 'semantic_scholar'
            llm: the LLM model to be used
            max_iterations: maximum number of iterations to search for literature
            verbose: whether to stream the LLM response
        """

        print(f"Checking idea in literature with {mode} mode")

        if mode == 'futurehouse':
            return self.check_idea_futurehouse()

        elif mode == 'semantic_scholar':

            return self.check_idea_semantic_scholar(llm=llm, max_iterations=max_iterations, verbose=verbose)
        
        else:
            raise ValueError("Mode must be either 'futurehouse' or 'semantic_scholar'")
    
    def check_idea_futurehouse(self) -> str:
        """
        Check with the literature if an idea is original or not.
        """

        from futurehouse_client import FutureHouseClient, JobNames
        from futurehouse_client.models import (
            TaskRequest,
        )
        import os
        fhkey = os.getenv("FUTURE_HOUSE_API_KEY")

        fh_client = FutureHouseClient(
            api_key=fhkey,
        )

        check_idea_prompt = rf"""
        Has anyone worked on or explored the following idea?

        {self.research.idea}
        
        <DESIRED_RESPONSE_FORMAT>
        Answer: <yes or no>

        Related previous work: <describe previous literature on the topic>
        </DESIRED_RESPONSE_FORMAT>
        """
        task_data = TaskRequest(name=JobNames.from_string("owl"),
                                query=check_idea_prompt)
        
        task_response = fh_client.run_tasks_until_done(task_data)

        answer = task_response[0].formatted_answer # type: ignore

        ## process the answer to remove everything above </DESIRED_RESPONSE_FORMAT> 
        answer = answer.split("</DESIRED_RESPONSE_FORMAT>")[1]

        # prepend " Has anyone worked on or explored the following idea?" to the answer
        answer = "Has anyone worked on or explored the following idea?\n" + answer

        ## save the response into {INPUT_FILES}/{LITERATURE_FILE}
        with open(os.path.join(self.project_dir, INPUT_FILES, LITERATURE_FILE), 'w') as f:
            f.write(answer)

        return answer

    def check_idea_semantic_scholar(self,
                        llm: LLM | str = models["gpt-5.4-nano"],
                        max_iterations: int = 7,
                        verbose=False,
                        ) -> str:
        """
        Check with the literature if an idea is original or not.

        Args:
           llm: the LLM model to be used
           max_iterations: maximum number of iterations to check the idea
           verbose: whether to stream the LLM response 
        """

        # Start timer
        start_time = time.time()
        config = {"configurable": {"thread_id": "1"}, "recursion_limit":100}

        # Get LLM instance
        llm = llm_parser(llm)

        # Build graph
        graph = build_lg_graph(mermaid_diagram=False)

        # get name of data description and idea files
        f_data_description = os.path.join(self.project_dir, INPUT_FILES, DESCRIPTION_FILE)
        f_idea             = os.path.join(self.project_dir, INPUT_FILES, IDEA_FILE)

        # Initialize the state
        input_state = {
            "task": "literature",
            "files":{"Folder": self.project_dir, #name of project folder
                     "data_description": f_data_description,
                     "idea": f_idea}, 
            "llm": {"model": llm.name,                #name of the LLM model to use
                    "temperature": llm.temperature,
                    "max_output_tokens": llm.max_output_tokens,
                    "stream_verbose": verbose},
            "keys": self.keys,
            "literature": {"max_iterations": max_iterations},
            "idea": {"total_iterations": 4},
        }
        
        # Run the graph
        try:
            graph.invoke(input_state, config) # type: ignore
            
            # End timer and report duration in minutes and seconds
            end_time = time.time()
            elapsed_time = end_time - start_time
            minutes = int(elapsed_time // 60)
            seconds = int(elapsed_time % 60)
            print(f"Literature checked in {minutes} min {seconds} sec.")
            
        except Exception as e:
            print('Denario failed to check literature')
            print(f'Error: {e}')
            return "Error occurred during literature check"

        # Read and return the generated literature content
        try:
            literature_file = os.path.join(self.project_dir, INPUT_FILES, LITERATURE_FILE)
            with open(literature_file, 'r') as f:
                return f.read()
        except FileNotFoundError:
            return "Literature file not found"
        
    def get_method(self,
                   mode = "fast",
                   llm: LLM | str = models["deepseek/deepseek-v4-flash"],
                   method_generator_model: LLM | str = models["deepseek/deepseek-v4-flash"],
                   planner_model: LLM | str = models["deepseek/deepseek-v4-flash"],
                   plan_reviewer_model: LLM | str = models["deepseek/deepseek-v4-flash"],
                   orchestration_model: LLM | str = models["deepseek/deepseek-v4-flash"],
                   formatter_model: LLM | str = models["deepseek/deepseek-v4-flash"],
                   verbose = False,
                   skills: list[str] | None = None,
                   ) -> None:
        """
        Generate the methods to be employed making use of the data and tools described in `data_description.md` and the idea in `idea.md`.
        
        Args:
            mode: either "fast" or "cmbagent". Fast mode uses langgraph backend and is faster but less reliable. Cmbagent mode uses cmbagent backend and is slower but more reliable.
            llm: the LLM to be used for the fast mode.
            method_generator_model: (researcher) the LLM model to be used for the researcher agent.
            planner_model: the LLM model to be used for the planner agent.
            plan_reviewer_model: the LLM model to be used for the plan reviewer agent.
            orchestration_model: the LLM to be used for the orchestration of the agents.
            formatter_model: the LLM to be used for formatting the responses of the agents.
        """

        print(f"Generating methodology with {mode} mode")

        if mode == "fast":
            self.get_method_fast(llm=llm, verbose=verbose)
        elif mode == "cmbagent":
            self.get_method_cmbagent(method_generator_model=method_generator_model,
                                     planner_model=planner_model,
                                     plan_reviewer_model=plan_reviewer_model,
                                     orchestration_model=orchestration_model,
                                     formatter_model=formatter_model,
                                     skills=skills)
        else:
            raise ValueError("Mode must be either 'fast' or 'cmbagent'")

    def get_method_cmbagent(self,
                            method_generator_model: LLM | str = models["gpt-5.4-nano"],
                            planner_model: LLM | str = models["gpt-5.4-nano"],
                            plan_reviewer_model: LLM | str = models["gpt-5.4-nano"],
                            orchestration_model: LLM | str = models["gpt-5.4-nano"],
                            formatter_model: LLM | str = models["gpt-5.4-nano"],
                            skills: list[str] | None = None,
                            ) -> None:
        """
        Generate the methods to be employed making use of the data and tools described in `data_description.md` and the idea in `idea.md`.
        
        Args:
            method_generator_model: (researcher) the LLM model to be used for the researcher agent.
            planner_model: the LLM model to be used for the planner agent.
            plan_reviewer_model: the LLM model to be used for the plan reviewer agent.
            orchestration_model: the LLM to be used for the orchestration of the agents.
            formatter_model: the LLM to be used for formatting the responses of the agents.
        """

        if self.research.data_description == "":
            with open(os.path.join(self.project_dir, INPUT_FILES, DESCRIPTION_FILE), 'r') as f:
                self.research.data_description = f.read()        

        if self.research.idea == "":
            with open(os.path.join(self.project_dir, INPUT_FILES, IDEA_FILE), 'r') as f:
                self.research.idea = f.read()

        method_generator_model = llm_parser(method_generator_model)
        planner_model = llm_parser(planner_model)
        plan_reviewer_model = llm_parser(plan_reviewer_model)
        orchestration_model = llm_parser(orchestration_model)
        formatter_model = llm_parser(formatter_model)

        method = Method(self.research.idea, keys=self.keys,  
                        work_dir = self.project_dir, 
                        researcher_model=method_generator_model.name, 
                        planner_model=planner_model.name, 
                        plan_reviewer_model=plan_reviewer_model.name,
                        orchestration_model = orchestration_model.name,
                        formatter_model = formatter_model.name,
                        skills = self._resolve_skills(skills))
        
        methododology = method.develop_method(self.research.data_description)
        self.research.methodology = methododology

        # Write idea to file
        method_path = os.path.join(self.project_dir, INPUT_FILES, METHOD_FILE)
        with open(method_path, 'w') as f:
            f.write(methododology)

    def get_method_fast(self,
                        llm: LLM | str = models["deepseek/deepseek-v4-flash"],
                        verbose=False,
                        ) -> None:
        """
        Generate the methods to be employed making use of the data and tools described in `data_description.md` and the idea in `idea.md`. Faster version get_method.
        
        Args:
           llm: the LLM model to be used
           verbose: whether to stream the LLM response
        """

        # Start timer
        start_time = time.time()
        config = {"configurable": {"thread_id": "1"}, "recursion_limit":100}

        # Get LLM instance
        llm = llm_parser(llm)

        # Build graph
        graph = build_lg_graph(mermaid_diagram=False)

        # get name of data description file and idea
        f_data_description = os.path.join(self.project_dir, INPUT_FILES, DESCRIPTION_FILE)
        f_idea = os.path.join(self.project_dir, INPUT_FILES, IDEA_FILE)
        
        # Initialize the state
        input_state = {
            "task": "methods_generation",
            "files":{"Folder": self.project_dir,              #name of project folder
                     "data_description": f_data_description,
                     "idea": f_idea}, 
            "llm": {"model": llm.name,                #name of the LLM model to use
                    "temperature": llm.temperature,
                    "max_output_tokens": llm.max_output_tokens,
                    "stream_verbose": verbose},
            "keys": self.keys,
            "idea": {"total_iterations": 4},
        }
        
        # Run the graph
        graph.invoke(input_state, config) # type: ignore
        
        # End timer and report duration in minutes and seconds
        end_time = time.time()
        elapsed_time = end_time - start_time
        minutes = int(elapsed_time // 60)
        seconds = int(elapsed_time % 60)
        print(f"Methods generated in {minutes} min {seconds} sec.")  

    def get_results(self,
                    involved_agents: List[str] = ['engineer', 'researcher'],
                    engineer_model: LLM | str = models["gpt-5.4-nano"],
                    researcher_model: LLM | str = models["gpt-5.4-nano"],
                    restart_at_step: int = -1,
                    hardware_constraints: str | None = None,
                    planner_model: LLM | str = models["gpt-5.4-nano"],
                    plan_reviewer_model: LLM | str = models["gpt-5.4-nano"],
                    max_n_attempts: int = 10,
                    max_n_steps: int = 6,   
                    orchestration_model: LLM | str = models["gpt-5.4-nano"],
                    formatter_model: LLM | str = models["gpt-5.4-nano"],
                    plot_reviewer_model: LLM | str | None = None,
                    skills: list[str] | None = None,
                    ) -> None:
        """
        Compute the results making use of the methods, idea and data description.

        Args:
            involved_agents: List of agents employed to compute the results.
            engineer_model: the LLM model to be used for the engineer agent.
            researcher_model: the LLM model to be used for the researcher agent.
            restart_at_step: the step to restart the experiment.
            hardware_constraints: the hardware constraints to be used for the experiment.
            planner_model: the LLM model to be used for the planner agent.
            plan_reviewer_model: the LLM model to be used for the plan reviewer agent.
            orchestration_model: the LLM model to be used for the orchestration of the agents.
            formatter_model: the LLM model to be used for the formatting of the responses of the agents.
            max_n_attempts: the maximum number of attempts to execute code within one step if the code execution fails.
            max_n_steps: the maximum number of steps in the workflow.
            plot_reviewer_model: optional vision-capable LLM used to visually
                review every generated figure for publication rendering quality.
                When a figure is judged not acceptable (e.g. empty axes, missing
                bars, unreadable labels, wrong scale), the step is retried like a
                code-execution error and the engineer fixes the plotting code.
                When ``None`` (default), the figure-quality gate is disabled.
            skills: names of skills to activate for this run (e.g. ``["best_plots"]``).
                Defaults to the skills set on the Denario instance. See
                ``Denario.available_skills()``.
        """

        # Get LLM instances
        engineer_model = llm_parser(engineer_model)
        researcher_model = llm_parser(researcher_model)
        planner_model = llm_parser(planner_model)
        plan_reviewer_model = llm_parser(plan_reviewer_model)
        orchestration_model = llm_parser(orchestration_model)
        formatter_model = llm_parser(formatter_model)
        plot_reviewer_model = (
            llm_parser(plot_reviewer_model) if plot_reviewer_model is not None else None
        )

        def _ensure_research_field(field_name: str, filename: str, label: str) -> None:
            current_value = getattr(self.research, field_name, "")
            file_path = os.path.join(self.project_dir, INPUT_FILES, filename)
            if isinstance(current_value, str) and current_value.strip():
                # Keep workflows robust when text is already in memory but the
                # backing markdown file was removed by an intermediate step.
                if not os.path.exists(file_path):
                    os.makedirs(os.path.dirname(file_path), exist_ok=True)
                    with open(file_path, 'w') as f:
                        f.write(current_value)
                return

            try:
                with open(file_path, 'r') as f:
                    setattr(self.research, field_name, f.read())
            except FileNotFoundError as exc:
                raise FileNotFoundError(
                    f"Missing required {label}: expected at '{file_path}'. "
                    "Set it via the corresponding setter before calling get_results()."
                ) from exc

        _ensure_research_field("data_description", DESCRIPTION_FILE, "data description")
        _ensure_research_field("idea", IDEA_FILE, "idea")
        _ensure_research_field("methodology", METHOD_FILE, "methodology")

        experiment = Experiment(research_idea=self.research.idea,
                                methodology=self.research.methodology,
                                involved_agents=involved_agents,
                                engineer_model=engineer_model.name,
                                researcher_model=researcher_model.name,
                                planner_model=planner_model.name,
                                plan_reviewer_model=plan_reviewer_model.name,
                                work_dir = self.project_dir,
                                keys=self.keys,
                                restart_at_step = restart_at_step,
                                hardware_constraints = hardware_constraints,
                                max_n_attempts=max_n_attempts,
                                max_n_steps=max_n_steps,
                                orchestration_model = orchestration_model.name,
                                formatter_model = formatter_model.name,
                                plot_reviewer_model = (
                                    plot_reviewer_model.name
                                    if plot_reviewer_model is not None else None
                                ),
                                skills = self._resolve_skills(skills))
        
        experiment.run_experiment(self.research.data_description)
        self.research.results = experiment.results
        self.research.plot_paths = experiment.plot_paths
        self.research.results_ok = bool(experiment.succeeded)
        self.research.results_failure_reason = str(experiment.failure_reason or "")

        # move plots to the plots folder in input_files/plots 
        ## Clearing the folder
        if os.path.exists(self.plots_folder):
            for file in os.listdir(self.plots_folder):
                file_path = os.path.join(self.plots_folder, file)
                if os.path.isfile(file_path):
                    os.remove(file_path)
                elif os.path.isdir(file_path):
                    shutil.rmtree(file_path)
        for plot_path in self.research.plot_paths:
            shutil.move(plot_path, self.plots_folder)

        # Write results to file (including Partial Results diagnostics)
        results_path = os.path.join(self.project_dir, INPUT_FILES, RESULTS_FILE)
        with open(results_path, 'w') as f:
            f.write(self.research.results)

        if not self.research.results_ok:
            reason = self.research.results_failure_reason or "Experiment did not produce a usable results report."
            try:
                from cmbagent.utils.error_log import log_run_event

                log_run_event(
                    "get_results",
                    reason,
                    level="error",
                    work_dir=self.project_dir,
                    marker="results_ok=False",
                )
            except Exception:
                print(f"[error] stage=get_results msg={reason}", flush=True)
            raise RuntimeError(
                f"get_results failed: {reason} "
                f"Partial/diagnostic results were written to '{results_path}'. "
                "get_paper() is blocked until a successful experiment run."
            )
    
    def get_keywords(self, input_text: str, n_keywords: int = 5, kw_type: str = 'unesco') -> None:
        """
        Get keywords from input text using cmbagent.

        Args:
            input_text (str): Text to extract keywords from
            n_keywords (int, optional): Number of keywords to extract. Defaults to 5.
            kw_type (str, optional): Type of keywords to extract. Defaults to 'unesco'.

        Returns:
            dict: Dictionary mapping keywords to their URLs
        """
        
        keywords = cmbagent.get_keywords(input_text, n_keywords = n_keywords, kw_type = kw_type, api_keys = self.keys)
        self.research.keywords = keywords # type: ignore
        print('keywords: ', self.research.keywords)

    def get_paper(self,
                  journal: Journal = Journal.NONE,
                  llm: LLM | str = models["gpt-5.4-nano"],
                  writer: str = 'scientist',
                  cmbagent_keywords: bool = False,
                  add_citations=True,
                  citation_source: str | None = None,
                  ) -> None:
        """
        Generate a full paper based on the files in input_files:

            - idea.md
            - methods.md
            - results.md
            - plots

        Different journals considered

            - NONE = None : No journal, use standard latex presets with unsrt for bibliography style.
            - AAS  = "AAS" : American Astronomical Society journals, including the Astrophysical Journal.
            - APS = "APS" : Physical Review Journals from the American Physical Society, including Physical Review Letters, PRA, etc.
            - ICML = "ICML" : ICML - International Conference on Machine Learning.
            - JHEP = "JHEP" : Journal of High Energy Physics, including JHEP, JCAP, etc.
            - NeurIPS = "NeurIPS" : NeurIPS - Conference on Neural Information Processing Systems.
            - PASJ = "PASJ" : Publications of the Astronomical Society of Japan.

        Args:
            journal: Journal style. The paper generation will use the presets of the journal considered for the latex writing. Default is no journal (no specific presets).
            llm: The LLM model to be used to write the paper.
            writer: set the style and tone to write. E.g. astrophysicist, biologist, chemist
            cmbagent_keywords: whether to use CMBAgent to select the keywords
            add_citations: whether to add citations to the paper or not
            citation_source: ``"perplexity"`` (retroactive arXiv search) or
                ``"coscientist"`` (use bibliography seeded at idea generation).
                Defaults to ``self.research.citation_source``, then auto-detects
                ``input_files/coscientist/bibliography.bib``.
        """
        
        # Never write a paper from a failed / partial experiment.
        results_text = (getattr(self.research, "results", None) or "").strip()
        if not results_text:
            results_path = os.path.join(self.project_dir, INPUT_FILES, RESULTS_FILE)
            if os.path.isfile(results_path):
                with open(results_path, "r", encoding="utf-8") as f:
                    results_text = f.read().strip()
                    self.research.results = results_text

        results_ok = getattr(self.research, "results_ok", False)
        if results_text and not results_ok:
            # Resume / set_all may load results without setting results_ok.
            low = results_text.lower()
            if (
                "# partial results" in low
                or "was not produced before termination" in low
                or "researcher-formatted report was not produced" in low
            ):
                results_ok = False
            elif results_text:
                # Loaded results that look like a real report (not Partial Results).
                results_ok = True
                self.research.results_ok = True

        if not results_text or not results_ok:
            reason = (
                getattr(self.research, "results_failure_reason", "")
                or "No successful get_results() report is available."
            )
            try:
                from cmbagent.utils.error_log import log_run_event

                log_run_event(
                    "get_paper",
                    reason,
                    level="error",
                    work_dir=self.project_dir,
                    marker="paper_blocked",
                )
            except Exception:
                print(f"[error] stage=get_paper msg={reason}", flush=True)
            raise RuntimeError(
                f"get_paper blocked: experiment/results are not usable. {reason} "
                "Re-run get_results() successfully before generating a paper."
            )

        # Start timer
        start_time = time.time()
        config = {"configurable": {"thread_id": "1"}, "recursion_limit":100}

        # Get LLM instance
        llm = llm_parser(llm)

        # Build graph
        graph = build_graph(mermaid_diagram=False)

        if citation_source is None:
            citation_source = getattr(self.research, "citation_source", None) or "perplexity"
        # Auto-promote when open-coscientist artifacts are present.
        if citation_source != "coscientist":
            from .idea_open_coscientist import has_coscientist_bibliography
            if has_coscientist_bibliography(self.project_dir):
                citation_source = "coscientist"

        # Initialize the state
        input_state = {
            "files":{"Folder": self.project_dir}, #name of project folder
            "llm": {"model": llm.name,  #name of the LLM model to use
                    "temperature": llm.temperature,
                    "max_output_tokens": llm.max_output_tokens},
            "paper":{"journal": journal, "add_citations": add_citations,
                     "cmbagent_keywords": cmbagent_keywords,
                     "citation_source": citation_source},
            "keys": self.keys,
            "writer": writer,
        }

        # Run the graph
        asyncio.run(graph.ainvoke(input_state, config)) # type: ignore
        
        # End timer and report duration in minutes and seconds
        end_time = time.time()
        elapsed_time = end_time - start_time
        minutes = int(elapsed_time // 60)
        seconds = int(elapsed_time % 60)
        print(f"Paper written in {minutes} min {seconds} sec.")    

    def referee(self,
                llm: LLM | str = models["deepseek/deepseek-v4-flash"],
                verbose=False) -> None:
        """
        Review a paper, producing a report providing feedback on the quality of the articled and aspects to be improved.

        Args:
           llm: the LLM model to be used
           verbose: whether to stream the LLM response 
        """

        # Start timer
        start_time = time.time()
        config = {"configurable": {"thread_id": "1"}, "recursion_limit":100}

        # Get LLM instance
        llm = llm_parser(llm)

        # Build graph
        graph = build_lg_graph(mermaid_diagram=False)

        # get name of data description file and referee
        f_data_description = os.path.join(self.project_dir, INPUT_FILES, DESCRIPTION_FILE)

        # Initialize the state
        input_state = {
            "task": "referee",
            "files":{"Folder": self.project_dir,  #name of project folder
                     "data_description": f_data_description}, 
            "llm": {"model": llm.name,                #name of the LLM model to use
                    "temperature": llm.temperature,
                    "max_output_tokens": llm.max_output_tokens,
                    "stream_verbose": verbose},
            "keys": self.keys,
            "referee": {"paper_version": 2},
        }
        
        # Run the graph
        try:
            graph.invoke(input_state, config) # type: ignore
            
            # End timer and report duration in minutes and seconds
            end_time = time.time()
            elapsed_time = end_time - start_time
            minutes = int(elapsed_time // 60)
            seconds = int(elapsed_time % 60)
            print(f"Paper reviewed in {minutes} min {seconds} sec.")
            
        except FileNotFoundError as e:
            print('Denario failed to provide a review for the paper. Ensure that a paper in the `paper` folder ex')
            print(f'Error: {e}')
        
    def research_pilot(self, data_description: str | None = None) -> None:
        """Full run of Denario. It calls the following methods sequentially:
        ```
        set_data_description(data_description)
        get_idea()
        get_method()
        get_results()
        get_paper()
        ```
        """

        self.set_data_description(data_description)
        self.get_idea()
        self.get_method()
        self.get_results()
        self.get_paper()
