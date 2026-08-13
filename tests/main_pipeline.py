import os
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from denario import Denario, Journal
from dotenv import load_dotenv, dotenv_values

# This file lives at <denario>/tests/main_pipeline.py
DENARIO_ROOT = Path(__file__).resolve().parents[1]
BASE_DIR = DENARIO_ROOT
PARENT = DENARIO_ROOT.parent


def _resolve_poseidon_root() -> Path:
    """Resolve POSEIDON in clone-denario (.deps) or sibling-workspace layouts."""
    candidates = (
        DENARIO_ROOT / ".deps" / "POSEIDON",
        PARENT / "POSEIDON",
        DENARIO_ROOT / "POSEIDON",
    )
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


POSEIDON_ROOT = _resolve_poseidon_root()

# Cap each code-execution block so a hung framework call (e.g. POSEIDON
# read_opacities stalling/OOM) raises a TimeoutError the engineer can react to,
# instead of freezing the whole run for the cmbagent default of 2 hours. Raise
# this if you run long POSEIDON/MultiNest retrievals.
os.environ.setdefault("CMBAGENT_EXECUTOR_TIMEOUT", "3600")
RUNS_ROOT = DENARIO_ROOT / "develop-eggs" / "runs"
DEFAULT_PROMPT_FILE = DENARIO_ROOT / "develop-eggs" / "prompts" / "technosignatures_iaus404.md"
DEFAULT_CONTEXT_FILE = DENARIO_ROOT / "develop-eggs" / "prompts" / "00_COMBINED_PLAYLIST.md"

# Prefer this repo .env; parent workspace .env is a fallback.
load_dotenv(override=False, dotenv_path=str(DENARIO_ROOT / ".env"))
load_dotenv(override=False, dotenv_path=str(PARENT / ".env"))

# Cheap default text LLM for Denario + cmbagent steps (OpenRouter). Override with
# DEFAULT_LLM / VISION_LLM env vars. Plot review needs a vision-capable model.
DEFAULT_LLM = os.getenv("DEFAULT_LLM", "deepseek/deepseek-v4-flash")
VISION_LLM = os.getenv("VISION_LLM", "gemini-3-flash-preview")


def _prepend_env_path(var_name: str, value: str) -> None:
    """Prepend value to an env path list if missing."""
    current = os.environ.get(var_name, "")
    parts = [p for p in current.split(":") if p]
    if value in parts:
        return
    os.environ[var_name] = value if not current else value + ":" + current


def _configure_poseidon_runtime() -> dict[str, dict[str, str]]:
    """Ensure POSEIDON/Photochem runtime libs are exported for child processes."""
    # Photochem's transplanted libcurl needs OpenSSL >= 3.2 from .venv/lib.
    # System libssl 3.0 lacks OPENSSL_3.2.0; .venv/lib must be first on the path
    # so child agent python processes load the venv OpenSSL before anything else.
    venv_lib = DENARIO_ROOT / ".venv" / "lib"
    multinest_lib = DENARIO_ROOT / ".local" / "MultiNest" / "lib"
    resolved = {}
    if multinest_lib.exists():
        _prepend_env_path("LD_LIBRARY_PATH", str(multinest_lib))
    if venv_lib.is_dir():
        # Force .venv/lib to the front even if it was already present later.
        current = os.environ.get("LD_LIBRARY_PATH", "")
        parts = [p for p in current.split(":") if p and p != str(venv_lib)]
        os.environ["LD_LIBRARY_PATH"] = ":".join([str(venv_lib), *parts])
    resolved["LD_LIBRARY_PATH"] = {
        "value": os.environ.get("LD_LIBRARY_PATH", ""),
        "source": "runtime_prepend",
    }

    # Layered fallback: process env → denario .env → parent workspace .env → POSEIDON/.env
    root_env = DENARIO_ROOT / ".env"
    parent_env = PARENT / ".env"
    parent_env_values = dotenv_values(str(parent_env)) if parent_env.exists() else {}
    root_env_values = dotenv_values(str(root_env)) if root_env.exists() else {}
    poseidon_env = POSEIDON_ROOT / ".env"
    poseidon_env_values = dotenv_values(str(poseidon_env)) if poseidon_env.exists() else {}
    runtime_keys = (
        "POSEIDON_input_data",
        "PYSYN_CDBS",
        "pandeia_refdata",
        "PANDEXO_PYSYN_CDBS",
    )
    for key in runtime_keys:
        existing_value = (os.environ.get(key) or "").strip()
        root_value = str(root_env_values.get(key) or "").strip()
        parent_value = str(parent_env_values.get(key) or "").strip()
        env_file_value = str(poseidon_env_values.get(key) or "").strip()
        if existing_value:
            resolved[key] = {
                "value": existing_value,
                "source": "shell_or_process_env",
            }
        elif root_value:
            os.environ[key] = root_value
            resolved[key] = {
                "value": root_value,
                "source": str(root_env),
            }
        elif parent_value:
            os.environ[key] = parent_value
            resolved[key] = {
                "value": parent_value,
                "source": str(parent_env),
            }
        elif env_file_value:
            os.environ[key] = env_file_value
            resolved[key] = {
                "value": env_file_value,
                "source": f"{poseidon_env}",
            }
        else:
            resolved[key] = {"value": "", "source": "unset"}
    return resolved


def _validate_poseidon_runtime() -> list[str]:
    """Validate required POSEIDON runtime variables and input files."""
    errors: list[str] = []
    poseidon_input_data = (os.environ.get("POSEIDON_input_data") or "").strip()
    pysyn_cdbs = (os.environ.get("PYSYN_CDBS") or "").strip()

    if not poseidon_input_data:
        errors.append("POSEIDON_input_data is not set.")
    else:
        opacity_dir = Path(poseidon_input_data) / "opacity"
        opacity_v13 = opacity_dir / "Opacity_database_v1.3.hdf5"
        opacity_cia = opacity_dir / "Opacity_database_cia.hdf5"
        if not opacity_v13.is_file():
            errors.append(f"Missing required opacity file: {opacity_v13}")
        if not opacity_cia.is_file():
            errors.append(f"Missing required opacity file: {opacity_cia}")

    if not pysyn_cdbs:
        errors.append("PYSYN_CDBS is not set.")
    elif not Path(pysyn_cdbs).is_dir():
        errors.append(f"PYSYN_CDBS is not a valid directory: {pysyn_cdbs}")

    return errors


def _validate_pandexo_runtime() -> list[str]:
    """Validate PandExo/Pandeia runtime variables and input directories."""
    errors: list[str] = []
    pandeia_refdata = (os.environ.get("pandeia_refdata") or "").strip()
    pandexo_pysyn = (os.environ.get("PANDEXO_PYSYN_CDBS") or "").strip()

    if not pandeia_refdata:
        errors.append("pandeia_refdata is not set.")
    else:
        refdata_dir = Path(pandeia_refdata)
        if not refdata_dir.is_dir():
            errors.append(f"pandeia_refdata is not a valid directory: {pandeia_refdata}")
        elif not (refdata_dir / "VERSION_PSF").is_file():
            errors.append(f"Missing VERSION_PSF under pandeia_refdata: {refdata_dir / 'VERSION_PSF'}")

    if not pandexo_pysyn:
        errors.append("PANDEXO_PYSYN_CDBS is not set.")
    elif not Path(pandexo_pysyn).is_dir():
        errors.append(f"PANDEXO_PYSYN_CDBS is not a valid directory: {pandexo_pysyn}")
    else:
        trds = Path(pandexo_pysyn)
        for subdir in ("grid", "comp", "mtab"):
            if not (trds / subdir).is_dir():
                errors.append(f"Missing PandExo synphot subdir: {trds / subdir}")

    return errors


def _configure_photochem_examples_dir() -> str:
    """Locate ModernEarth Photochem example inputs for agent templates."""
    candidates = [
        PARENT / "coai-open-coscientist" / "develop-eggs" / "test_denario_research" / "external" / "photochem" / "examples" / "ModernEarth",
        DENARIO_ROOT / ".deps" / "coai-open-coscientist" / "develop-eggs" / "test_denario_research" / "external" / "photochem" / "examples" / "ModernEarth",
        DENARIO_ROOT / "scripts" / "photochem" / "examples" / "ModernEarth",
    ]
    existing = (os.environ.get("PHOTOCHEM_EXAMPLES_DIR") or "").strip()
    if existing and Path(existing).is_dir():
        return existing
    for candidate in candidates:
        if candidate.is_dir() and (candidate / "settings.yaml").is_file():
            os.environ["PHOTOCHEM_EXAMPLES_DIR"] = str(candidate)
            return str(candidate)
    return existing


def _validate_photochem_runtime() -> list[str]:
    """Validate Photochem import under the configured LD_LIBRARY_PATH.

    Import from a temporary cwd so a local ``photochem/`` or ``photochem-src/``
    tree cannot shadow the venv package.
    """
    errors: list[str] = []
    venv_lib = DENARIO_ROOT / ".venv" / "lib"
    ld_path = os.environ.get("LD_LIBRARY_PATH", "")
    if venv_lib.is_dir() and str(venv_lib) not in ld_path.split(":"):
        errors.append(
            f".venv/lib is not on LD_LIBRARY_PATH (needed for Photochem OpenSSL). "
            f"Expected prefix containing {venv_lib}."
        )

    examples_dir = _configure_photochem_examples_dir()
    if examples_dir:
        print(f"[log] PHOTOCHEM_EXAMPLES_DIR={examples_dir}")
    else:
        print(
            "[warn] PHOTOCHEM_EXAMPLES_DIR not found; agents can still use "
            "photochem.zahnle_earth and climate file helpers."
        )

    import tempfile

    try:
        with tempfile.TemporaryDirectory() as tmp:
            old_cwd = os.getcwd()
            try:
                os.chdir(tmp)
                import photochem  # noqa: PLC0415
                from photochem import EvoAtmosphere  # noqa: F401,PLC0415

                version = getattr(photochem, "__version__", "?")
                os.environ["PHOTOCHEM_VERSION"] = str(version)
            finally:
                os.chdir(old_cwd)
    except Exception as exc:  # noqa: BLE001
        errors.append(
            f"Photochem import failed: {exc}. "
            "Ensure coai/.venv/lib is prepended to LD_LIBRARY_PATH "
            "(activate_coai.sh / main.py) so transplanted libssl satisfies "
            "OPENSSL_3.2.0 required by the conda-transplanted libcurl."
        )
    return errors


def _validate_llm_credentials(model_name: str) -> list[str]:
    """Preflight the API key for the chosen LLM backend before a long run."""
    errors: list[str] = []
    model = (model_name or "").strip().lower()

    if "gemini" in model:
        key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
        if not key:
            errors.append(
                "GEMINI_API_KEY (or GOOGLE_API_KEY) is not set but "
                f"DEFAULT_LLM={model_name!r} requires Gemini."
            )
            return errors
        try:
            from google import genai

            client = genai.Client(api_key=key)
            client.models.generate_content(model=model_name, contents="Reply with OK.")
        except Exception as exc:
            errors.append(
                f"Gemini auth/model preflight failed for {model_name!r}: {exc}"
            )
        return errors

    if "/" in model_name:
        key = (os.getenv("OPENROUTER_API_KEY") or "").strip()
        if not key:
            errors.append(
                "OPENROUTER_API_KEY is not set but "
                f"DEFAULT_LLM={model_name!r} is an OpenRouter model."
            )
            return errors
        try:
            import urllib.request

            req = urllib.request.Request(
                "https://openrouter.ai/api/v1/auth/key",
                headers={"Authorization": f"Bearer {key}"},
            )
            with urllib.request.urlopen(req, timeout=15):
                pass
        except Exception as exc:
            errors.append(
                "OpenRouter API key rejected (401/Unauthorized). "
                f"Update OPENROUTER_API_KEY in {DENARIO_ROOT / '.env'} or switch "
                f"DEFAULT_LLM to a Gemini model (e.g. gemini-3-flash-preview). "
                f"Detail: {exc}"
            )
        return errors

    if any(token in model for token in ("gpt", "o3")):
        if not (os.getenv("OPENAI_API_KEY") or "").strip():
            errors.append(
                "OPENAI_API_KEY is not set but "
                f"DEFAULT_LLM={model_name!r} requires OpenAI."
            )
    return errors


def _load_prompt(
    prompt_file: Path,
    context_file: Path | None,
    *,
    project_dir: Path,
) -> str:
    """Load root prompt and embed a random large IAU404 transcript chunk.

    Uses :func:`denario.iau404_context.load_iau404_research_goal` so the LLM
    receives actual transcript text (not a path it cannot open).
    """
    if context_file is None:
        with open(prompt_file, "r", encoding="utf-8") as file:
            return file.read()

    from denario.iau404_context import load_iau404_research_goal, write_chunk_meta

    loaded = load_iau404_research_goal(
        prompt_file=prompt_file,
        context_file=context_file,
    )
    meta_path = write_chunk_meta(project_dir, loaded)
    chunk = loaded.chunk
    print(
        f"[iau404] Embedded chunk {chunk.index + 1}/{chunk.num_chunks} "
        f"({chunk.video_end - chunk.video_start} talks, {chunk.char_count} chars) "
        f"→ {meta_path}"
    )
    return loaded.research_goal


class TeeStream:
    def __init__(self, *streams):
        self.streams = streams
        self.primary = streams[0] if streams else None

    def write(self, data):
        for stream in self.streams:
            stream.write(data)
            stream.flush()
        return len(data)

    def writelines(self, lines):
        for line in lines:
            self.write(line)

    def flush(self):
        for stream in self.streams:
            stream.flush()

    def fileno(self):
        if self.primary is None:
            raise OSError("No underlying stream available")
        return self.primary.fileno()

    def isatty(self):
        return bool(self.primary and self.primary.isatty())

    def writable(self):
        return True

    @property
    def encoding(self):
        return getattr(self.primary, "encoding", "utf-8")

    def __getattr__(self, name):
        if self.primary is None:
            raise AttributeError(name)
        return getattr(self.primary, name)


@contextmanager
def tee_console_to_file(log_path: str):
    original_stdout = sys.stdout
    original_stderr = sys.stderr
    with open(log_path, "a", buffering=1, encoding="utf-8") as log_file:
        sys.stdout = TeeStream(original_stdout, log_file)
        sys.stderr = TeeStream(original_stderr, log_file)
        try:
            yield
        finally:
            sys.stdout = original_stdout
            sys.stderr = original_stderr


def main() -> None:
    # project_dir = "/home/andromedalactea/universityDevelops/thesis/coai/coai-denario/develop-eggs/runs/1779756958"
    project_dir = Path(os.getenv("PROJECT_DIR", str(DENARIO_ROOT / "develop-eggs" / "runs" / str(int(time.time())))))
    project_dir.mkdir(parents=True, exist_ok=True)
    restart_at_step = int(os.getenv("RESTART_AT_STEP", "-1"))
    run_log_file = project_dir / "run_console.log"
    # run_log_file = "/home/andromedalactea/universityDevelops/thesis/coai/coai-denario/develop-eggs/runs/1779756958/run_console.log"
    with tee_console_to_file(str(run_log_file)):
        print(f"[log] Streaming console output to: {run_log_file}")
        print(f"[log] Using Denario root: {DENARIO_ROOT}")
        print(f"[log] Restart at step: {restart_at_step}")
        resolved_runtime = _configure_poseidon_runtime()
        print("[log] POSEIDON runtime configured:")
        print(
            f"[log]  LD_LIBRARY_PATH={resolved_runtime['LD_LIBRARY_PATH']['value']} "
            f"(source={resolved_runtime['LD_LIBRARY_PATH']['source']})"
        )
        print(
            f"[log]  POSEIDON_input_data={resolved_runtime['POSEIDON_input_data']['value']} "
            f"(source={resolved_runtime['POSEIDON_input_data']['source']})"
        )
        print(
            f"[log]  PYSYN_CDBS={resolved_runtime['PYSYN_CDBS']['value']} "
            f"(source={resolved_runtime['PYSYN_CDBS']['source']})"
        )
        print(
            f"[log]  pandeia_refdata={resolved_runtime['pandeia_refdata']['value']} "
            f"(source={resolved_runtime['pandeia_refdata']['source']})"
        )
        print(
            f"[log]  PANDEXO_PYSYN_CDBS={resolved_runtime['PANDEXO_PYSYN_CDBS']['value']} "
            f"(source={resolved_runtime['PANDEXO_PYSYN_CDBS']['source']})"
        )
        poseidon_preflight_errors = _validate_poseidon_runtime()
        if poseidon_preflight_errors:
            print("[error] POSEIDON runtime preflight failed:")
            for error in poseidon_preflight_errors:
                print(f"[error]  - {error}")
            raise SystemExit(1)
        print("[log] POSEIDON runtime preflight passed.")

        pandexo_preflight_errors = _validate_pandexo_runtime()
        if pandexo_preflight_errors:
            print("[warn] PandExo runtime preflight failed (POSEIDON runs can still proceed):")
            for error in pandexo_preflight_errors:
                print(f"[warn]  - {error}")
        else:
            print("[log] PandExo runtime preflight passed.")

        photochem_preflight_errors = _validate_photochem_runtime()
        if photochem_preflight_errors:
            print("[error] Photochem runtime preflight failed:")
            for error in photochem_preflight_errors:
                print(f"[error]  - {error}")
            raise SystemExit(1)
        print(
            "[log] Photochem runtime preflight passed "
            f"(version={os.environ.get('PHOTOCHEM_VERSION', '?')})."
        )

        llm_preflight_errors = _validate_llm_credentials(DEFAULT_LLM)
        llm_preflight_errors.extend(_validate_llm_credentials(VISION_LLM))
        if llm_preflight_errors:
            print("[error] LLM credential preflight failed:")
            for error in llm_preflight_errors:
                print(f"[error]  - {error}")
            raise SystemExit(1)
        print(f"[log] LLM credential preflight passed for {DEFAULT_LLM!r} (text) and {VISION_LLM!r} (vision).")

        den = Denario(project_dir=str(project_dir))

        prompt_file = Path(os.getenv("PROMPT_FILE", str(DEFAULT_PROMPT_FILE))).expanduser()
        context_file_env = os.getenv("CONTEXT_FILE")
        if context_file_env is not None:
            context_file = Path(context_file_env).expanduser() if context_file_env.strip() else None
        else:
            context_file = DEFAULT_CONTEXT_FILE

        if prompt_file.exists():
            prompt = _load_prompt(prompt_file, context_file, project_dir=project_dir)
            print(f"[log] Loaded prompt from: {prompt_file}")
        else:
            print(
                "[warn] Prompt file not found. "
                f"Expected at: {prompt_file}. Using built-in fallback prompt."
            )
            prompt = (
                "Project: Astrobiology pilot study.\n\n"
                "Data and tools:\n"
                "- Public astrobiology literature and open datasets.\n"
                "- Python for analysis and plotting.\n\n"
                "Goal:\n"
                "Propose a feasible research idea, methodology, and expected results."
            )

        den.set_data_description(data_description=prompt)
        # den.show_data_description()

        input_files_dir = Path(project_dir) / "input_files"
        idea_file = input_files_dir / "idea.md"
        method_file = input_files_dir / "methods.md"

        paper_only = os.getenv("PAPER_ONLY", "").strip().lower() in ("1", "true", "yes")
        if paper_only:
            print("[log] PAPER_ONLY=1: skipping idea/methods/results; resuming paper generation.")
            print("[log] Existing paper/temp/*.tex sections will be reused; plots_node resumes next.")
        else:
            if not idea_file.exists():
                print(f"[log] Missing {idea_file.name}; generating idea.")
                den.get_idea_fast(llm=DEFAULT_LLM, verbose=True)
            else:
                print(f"[log] Found {idea_file.name}; reusing existing idea.")

            if not method_file.exists():
                print(f"[log] Missing {method_file.name}; generating methods.")
                den.get_method_fast(llm=DEFAULT_LLM, verbose=False)
            else:
                print(f"[log] Found {method_file.name}; reusing existing methods.")

            # Getting frameworks docs context
            den.add_framework_docs_context(frameworks=["poseidon", "pandexo", "photochem"], max_documents_per_framework=8)

            # Skills give the agents extra, reusable capabilities. "best_plots" enforces
            # publication-quality, accessible, scientifically honest figures. List all
            # available skills with denario.available_skills().
            try:
                den.get_results(engineer_model=DEFAULT_LLM,
                                researcher_model=DEFAULT_LLM,
                                planner_model=DEFAULT_LLM,
                                plan_reviewer_model=DEFAULT_LLM,
                                orchestration_model=DEFAULT_LLM,
                                formatter_model=DEFAULT_LLM,
                                # Vision model that *looks* at every generated figure and
                                # sends the engineer back to fix the plotting code when a
                                # plot is not at publication rendering quality (empty axes,
                                # missing bars, unreadable labels, wrong scale, ...).
                                # DeepSeek V4 Flash is text-only; keep a vision model here.
                                plot_reviewer_model=VISION_LLM,
                                restart_at_step=restart_at_step,
                                skills=["best_plots"],
                                )
            except RuntimeError as exc:
                raise SystemExit(f"[abort] get_results failed — not generating paper: {exc}") from exc
            den.show_results()

        # plots_node / refine_results send figure images to the LLM. DeepSeek V4 Flash
        # is text-only and returns 404 "No endpoints found that support image input".
        # Always use the vision model for paper generation (written sections are
        # skipped automatically when paper/temp/*.tex already exist).
        # get_paper() itself refuses Partial Results / failed experiments.
        try:
            den.get_paper(journal=Journal.AAS, llm=VISION_LLM, add_citations=False)
        except RuntimeError as exc:
            raise SystemExit(f"[abort] {exc}") from exc


if __name__ == "__main__":
    main()
