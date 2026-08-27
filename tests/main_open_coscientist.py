"""Smoke test: Denario idea mode = open_coscientist → full Denario pipeline.

By default this always starts a **clean run from scratch** (new project dir +
full open-coscientist idea generation). Resume only when you explicitly pass
``--resume``.

Prerequisites:
  - Academic MCP running on ACADEMIC_MCP_SERVER_URL (default :8889)
    (only needed for a fresh idea run; not needed when ``--resume`` is used)
  - venv activated with denario + open-coscientist + cmbagent installed
  - denario/.env (preferred) or parent workspace .env

Usage:
  source scripts/activate_coai.sh --check-mcp

  # Fresh full pipeline (default)
  python tests/main_open_coscientist.py

  # Resume an existing project (skip open-coscientist if idea.md exists)
  python tests/main_open_coscientist.py --resume /path/to/oc_1783641246

  # Idea only (stop after open-coscientist)
  python tests/main_open_coscientist.py --idea-only

  # Docker (from this repo root):
  #   docker compose --profile oc run --rm denario \\
  #     python tests/main_open_coscientist.py --idea-only

Env (this repo's .env) still controls OC hyperparameters, TOP_N, etc.
``RESUME_PROJECT_DIR`` in .env is ignored unless you pass ``--resume``
(optionally with no path to use that env value).
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from denario import Denario, Journal
from denario.config import INPUT_FILES, IDEA_FILE, METHOD_FILE, RESULTS_FILE
from denario.idea_open_coscientist import has_coscientist_bibliography, load_coscientist_meta
from denario.iau404_context import load_iau404_research_goal, write_chunk_meta
from dotenv import load_dotenv

DENARIO_ROOT = Path(__file__).resolve().parents[1]
PARENT = DENARIO_ROOT.parent
load_dotenv(override=False, dotenv_path=str(DENARIO_ROOT / ".env"))
load_dotenv(override=False, dotenv_path=str(PARENT / ".env"))

# OpenRouter model for method/results (slash → OPENROUTER_API_KEY).
DEFAULT_LLM = os.getenv("DENARIO_LLM", "deepseek/deepseek-v4-flash")
# get_paper only: official OpenAI gpt-5.6-luna with high reasoning effort.
VISION_LLM = os.getenv("VISION_LLM", "gpt-5.6-luna")
TOP_N = int(os.getenv("DENARIO_OC_TOP_N", "1"))
DENARIO_VERBOSE = os.getenv("DENARIO_VERBOSE", "1").lower() in {"1", "true", "yes"}

PROMPTS_DIR = DENARIO_ROOT / "develop-eggs" / "prompts"
PROMPT_FILE = Path(os.getenv("IAU404_PROMPT_FILE") or (PROMPTS_DIR / "astrobiology.md"))
CONTEXT_FILE = Path(
    os.getenv("IAU404_CONTEXT_FILE") or (PROMPTS_DIR / "00_COMBINED_PLAYLIST.md")
)
# How many transcripts get spliced into the prompt for this run.
NUM_VIDEOS = int(os.getenv("IAU404_NUM_VIDEOS", "2"))
USE_CONTEXT = os.getenv("IAU404_ENABLE", "1").lower() in {"1", "true", "yes"}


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


def _stage(msg: str) -> None:
    print("\n" + "=" * 72)
    print(f"[denario] {msg}")
    print("=" * 72 + "\n", flush=True)


def _build_research_goal(project_dir: Path) -> str:
    """Prompt instructions + a random sample of IAU404 talk transcripts."""
    if not USE_CONTEXT:
        print(f"[iau404] context disabled — prompt only ({PROMPT_FILE.name})")
        return PROMPT_FILE.read_text(encoding="utf-8")

    loaded = load_iau404_research_goal(
        prompt_file=PROMPT_FILE,
        context_file=CONTEXT_FILE,
        max_videos=NUM_VIDEOS,
    )
    meta_path = write_chunk_meta(project_dir, loaded)
    chunk = loaded.chunk
    print(
        f"[iau404] {PROMPT_FILE.name} + {len(chunk.video_indices)} random talk(s) "
        f"of {chunk.num_chunks} ({chunk.char_count} chars, "
        f"~{chunk.char_count // 4} tokens) → {meta_path}"
    )
    for title in chunk.titles:
        print(f"[iau404]   - {title}")
    return loaded.research_goal


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run Denario with open-coscientist idea generation. "
            "Default: clean execution from scratch."
        )
    )
    parser.add_argument(
        "--resume",
        nargs="?",
        const="__ENV__",
        default=None,
        metavar="PROJECT_DIR",
        help=(
            "Resume an existing project instead of starting fresh. "
            "Pass a path, or pass --resume alone to use RESUME_PROJECT_DIR from .env."
        ),
    )
    parser.add_argument(
        "--idea-only",
        action="store_true",
        default=None,
        help="Stop after open-coscientist (overrides IDEA_ONLY=0 in .env).",
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="Force full pipeline even if IDEA_ONLY=1 in .env.",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()

    # Default: fresh run. Resume only when --resume is explicitly passed.
    resume_project_dir = ""
    if args.resume is not None:
        if args.resume == "__ENV__":
            resume_project_dir = (os.getenv("RESUME_PROJECT_DIR") or "").strip()
            if not resume_project_dir:
                raise SystemExit(
                    "--resume was passed without a path, and RESUME_PROJECT_DIR "
                    "is not set in coai-denario/.env"
                )
        else:
            resume_project_dir = args.resume.strip()

    # IDEA_ONLY: CLI flags win over .env; default from .env is 0 (full pipeline).
    idea_only_env = os.getenv("IDEA_ONLY", "0").lower() in {"1", "true", "yes"}
    if args.full:
        idea_only = False
    elif args.idea_only:
        idea_only = True
    else:
        idea_only = idea_only_env

    if resume_project_dir:
        project_dir = resume_project_dir
        os.makedirs(project_dir, exist_ok=True)
    else:
        project_dir = str(DENARIO_ROOT / "develop-eggs" / "runs" / f"oc_{int(time.time())}")
        os.makedirs(project_dir, exist_ok=True)

    run_log_file = os.path.join(project_dir, "run_console.log")

    with tee_console_to_file(run_log_file):
        print(f"[log] Streaming console output to: {run_log_file}")
        print(
            f"[config] TOP_N={TOP_N} IDEA_ONLY={idea_only} "
            f"DENARIO_VERBOSE={DENARIO_VERBOSE} LLM={DEFAULT_LLM}"
        )
        print(f"[config] project_dir={project_dir}")
        if resume_project_dir:
            print("[config] mode=RESUME (explicit --resume)")
        else:
            print("[config] mode=FRESH (clean run from scratch)")

        from denario.pandexo_runtime import install_site_pth, preflight

        install_site_pth()
        try:
            preflight(full_run=os.environ.get("PANDEXO_FULL_SMOKE", "").strip() in {"1", "true", "yes"})
            print("[log] PandExo preflight passed (shared venv + mounted data).")
        except Exception as exc:
            print(f"[error] PandExo preflight failed: {exc}")
            raise SystemExit(1) from exc

        den = Denario(project_dir=project_dir)

        prompt = _build_research_goal(Path(project_dir))

        den.set_data_description(data_description=prompt)
        den.show_data_description()

        idea_path = Path(project_dir) / INPUT_FILES / IDEA_FILE
        resume_idea = (
            bool(resume_project_dir)
            and idea_path.is_file()
            and idea_path.stat().st_size > 0
        )

        if resume_idea:
            _stage("Resuming from existing open-coscientist idea (skipping OC regeneration)")
            den.set_all()
            if has_coscientist_bibliography(project_dir):
                den.research.citation_source = "coscientist"
                meta = load_coscientist_meta(project_dir) or {}
                den.research.coscientist_run_dir = str(meta.get("run_dir") or "")
                print(
                    f"[resume] citation_source=coscientist "
                    f"run_dir={den.research.coscientist_run_dir}"
                )
            else:
                print(
                    "[resume] WARNING: no coscientist bibliography found; "
                    "paper may fall back to Perplexity"
                )
            threads = [den]
            den.show_idea()
        else:
            if resume_project_dir:
                print(
                    "[resume] No idea.md found in project — running open-coscientist fresh "
                    f"into {project_dir}"
                )
            _stage("Open Coscientist idea generation (live Rich logs)")
            # Skips den.check_idea() — literature is already part of the OC run.
            threads = den.get_idea(mode="open_coscientist", top_n=TOP_N)
            for t in threads:
                t.show_idea()

        if idea_only:
            print("[done] IDEA_ONLY — stopping after open-coscientist.")
            raise SystemExit(0)

        for i, thread in enumerate(threads, start=1):
            _stage(
                f"Downstream Denario pipeline — thread {i}/{len(threads)} "
                f"({thread.project_dir})"
            )

            methods_path = Path(thread.project_dir) / INPUT_FILES / METHOD_FILE
            results_path = Path(thread.project_dir) / INPUT_FILES / RESULTS_FILE
            skip_existing = bool(resume_project_dir)

            if skip_existing and methods_path.is_file() and methods_path.stat().st_size > 0:
                print(f"[resume] Skipping get_method_fast — found {methods_path}")
                thread.set_all()
                thread.show_method()
            else:
                _stage("get_method_fast")
                thread.get_method_fast(llm=DEFAULT_LLM, verbose=DENARIO_VERBOSE)
                thread.show_method()

            if skip_existing and results_path.is_file() and results_path.stat().st_size > 0:
                print(f"[resume] Skipping get_results — found {results_path}")
                thread.set_all()
                thread.show_results()
            else:
                _stage("get_results")
                thread.get_results(
                    engineer_model=DEFAULT_LLM,
                    researcher_model=DEFAULT_LLM,
                    planner_model=DEFAULT_LLM,
                    plan_reviewer_model=DEFAULT_LLM,
                    orchestration_model=DEFAULT_LLM,
                    formatter_model=DEFAULT_LLM,
                )
                thread.show_results()

            _stage("get_paper (citation_source=coscientist)")
            print(
                f"[config] get_paper llm={VISION_LLM} "
                f"(official OpenAI API via OPENAI_API_KEY, high reasoning effort)"
            )
            thread.get_paper(
                journal=Journal.AAS,
                llm=VISION_LLM,
                add_citations=True,
                citation_source="coscientist",
            )

            _stage(f"Thread {i}/{len(threads)} complete")

        print(f"\n[done] Full pipeline finished. Logs: {run_log_file}")


if __name__ == "__main__":
    main()
