"""Smoke test: Denario idea mode = open_coscientist → full Denario pipeline.

By default this always starts a **clean run from scratch** (new project dir +
full open-coscientist idea generation). Resume only when you explicitly pass
``--resume``.

Idea context: loads ``technosignatures_iaus404.md`` and embeds **1–2 random
consecutive talks** from ``00_COMBINED_PLAYLIST.md`` into ``data_description`` /
OC ``research_goal`` (compact symposium grounding, not a large playlist dump).
Literature retrieval stays inside open-coscientist.

Prerequisites:
  - Academic MCP running on ACADEMIC_MCP_SERVER_URL (default :8889)
    (only needed for a fresh idea run; not needed when ``--resume`` is used)
  - coai/.venv activated with both packages installed editable
  - coai-denario/.env merged with open-coscientist settings

Usage:
  source /home/andromedalactea/universityDevelops/thesis/coai/scripts/activate_coai.sh --check-mcp

  # Fresh full pipeline (default)
  python3 coai-denario/tests/main_open_coscientist.py

  # Resume an existing project (skip open-coscientist if idea.md exists)
  python3 coai-denario/tests/main_open_coscientist.py --resume /path/to/oc_1783641246

  # Idea only (stop after open-coscientist)
  python3 coai-denario/tests/main_open_coscientist.py --idea-only

Env (coai-denario/.env) still controls OC hyperparameters, TOP_N, etc.
``RESUME_PROJECT_DIR`` in .env is ignored unless you pass ``--resume``
(optionally with no path to use that env value).

IAU404 context env (optional):
  IAU404_MAX_VIDEOS            default 2 (hard-capped at 1–2 talks)
  IAU404_MAX_CHARS_PER_VIDEO   default 24000 (truncate outlier-long talks)
  IAU404_CHUNK_INDEX           pin a window (0-based) instead of random
  IAU404_CHUNK_SEED            reproducible random window
  IAU404_PROMPT_FILE / IAU404_CONTEXT_FILE  override paths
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
from denario.iau404_context import load_iau404_research_goal, write_chunk_meta
from denario.idea_open_coscientist import has_coscientist_bibliography, load_coscientist_meta
from denario.runtime_preflight import run_framework_preflight
from dotenv import load_dotenv

DENARIO_ROOT = Path("/home/andromedalactea/universityDevelops/thesis/coai/coai-denario")
COAI_ROOT = DENARIO_ROOT.parent
load_dotenv(override=True, dotenv_path=str(DENARIO_ROOT / ".env"))

DEFAULT_LLM = "deepseek/deepseek-v4-flash"
# Vision model for plot review inside get_paper (DeepSeek has no image endpoints).
# Denario Gemini keys (direct Google API via GEMINI_API_KEY), not OpenRouter.
VISION_LLM = os.getenv("VISION_LLM", "gemini-3-flash-preview")
TOP_N = int(os.getenv("DENARIO_OC_TOP_N", "1"))
DENARIO_VERBOSE = os.getenv("DENARIO_VERBOSE", "1").lower() in {"1", "true", "yes"}
# Print full data_description only when debugging (IAU404 chunks are huge).
SHOW_FULL_DATA_DESCRIPTION = os.getenv("SHOW_FULL_DATA_DESCRIPTION", "0").lower() in {
    "1",
    "true",
    "yes",
}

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


def _results_are_partial(results_path: Path) -> bool:
    """True when results.md is a Partial Results diagnostic, not a real report."""
    if not results_path.is_file() or results_path.stat().st_size <= 0:
        return True
    try:
        text = results_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return True
    low = text.lower()
    return (
        "# partial results" in low
        or "was not produced before termination" in low
        or "researcher-formatted report was not produced" in low
    )


def _log_error(stage: str, message: str, *, level: str = "error", **extra) -> None:
    try:
        from cmbagent.utils.error_log import log_run_event

        log_run_event(stage, message, level=level, extra=extra or None)
    except Exception:
        tag = "[error]" if level == "error" else f"[{level}]"
        print(f"{tag} stage={stage} msg={message}", flush=True)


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
    error_log_file = os.path.join(project_dir, "run_errors.jsonl")
    os.environ["COAI_ERROR_LOG"] = error_log_file
    try:
        from cmbagent.utils.error_log import set_error_log_path

        set_error_log_path(error_log_file)
    except Exception:
        pass

    with tee_console_to_file(run_log_file):
        print(f"[log] Streaming console output to: {run_log_file}")
        print(f"[log] Structured errors → {error_log_file}")
        print(
            f"[config] TOP_N={TOP_N} IDEA_ONLY={idea_only} "
            f"DENARIO_VERBOSE={DENARIO_VERBOSE} LLM={DEFAULT_LLM}"
        )
        print(f"[config] project_dir={project_dir}")
        if resume_project_dir:
            print("[config] mode=RESUME (explicit --resume)")
        else:
            print("[config] mode=FRESH (clean run from scratch)")

        _stage("POSEIDON / PandExo runtime preflight")
        run_framework_preflight(repo_root=COAI_ROOT, fail_hard_on_poseidon=True)

        den = Denario(project_dir=project_dir)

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

            _stage("Load IAU404 prompt + 1–2 random consecutive talks")
            loaded = load_iau404_research_goal()
            meta_path = write_chunk_meta(project_dir, loaded)
            chunk = loaded.chunk
            n_videos = chunk.video_end - chunk.video_start
            print(f"[iau404] prompt={loaded.prompt_file}")
            print(f"[iau404] context={loaded.context_file}")
            print(
                f"[iau404] selected window {chunk.index + 1}/{chunk.num_chunks} "
                f"(video_count={n_videos}, talks {chunk.video_start + 1}–{chunk.video_end}, "
                f"{chunk.char_count} chars ≈{chunk.char_count // 4} tokens, "
                f"seed={loaded.seed})"
            )
            if n_videos > 2:
                print(
                    f"[error] stage=iau404 msg=video_count={n_videos} exceeds hard cap of 2"
                )
            print(f"[iau404] chunk meta → {meta_path}")
            for title in chunk.titles:
                print(f"[iau404]   • {title}")
            print(
                f"[iau404] research_goal total chars={len(loaded.research_goal)} "
                "(prompt + compact transcript sample)"
            )

            den.set_data_description(data_description=loaded.research_goal)
            if SHOW_FULL_DATA_DESCRIPTION:
                den.show_data_description()
            else:
                print(
                    "[iau404] Skipping full data_description dump "
                    "(set SHOW_FULL_DATA_DESCRIPTION=1 to print)."
                )

            _stage("Open Coscientist idea generation (live Rich logs)")
            # Skips den.check_idea() — literature is already part of the OC run.
            # IAU404 chunk is symposium inspiration; OC literature node handles papers.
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
                print(f"[resume] Skipping get_method (cmbagent) — found {methods_path}")
                thread.set_all()
                thread.show_method()
            else:
                _stage("get_method (cmbagent)")
                thread.get_method(
                    mode="cmbagent",
                    method_generator_model=DEFAULT_LLM,
                    planner_model=DEFAULT_LLM,
                    plan_reviewer_model=DEFAULT_LLM,
                    orchestration_model=DEFAULT_LLM,
                    formatter_model=DEFAULT_LLM,
                )
                thread.show_method()

            if skip_existing and results_path.is_file() and results_path.stat().st_size > 0:
                if _results_are_partial(results_path):
                    print(
                        f"[resume] Found Partial Results at {results_path} — "
                        "re-running get_results (not skipping)."
                    )
                    _log_error(
                        "resume",
                        "Partial Results detected; forcing get_results retry",
                        level="warn",
                        path=str(results_path),
                    )
                    skip_results = False
                else:
                    print(f"[resume] Skipping get_results — found {results_path}")
                    thread.set_all()
                    thread.show_results()
                    skip_results = True
            else:
                skip_results = False

            if not skip_results:
                _stage("get_results")
                try:
                    thread.get_results(
                        engineer_model=DEFAULT_LLM,
                        researcher_model=DEFAULT_LLM,
                        planner_model=DEFAULT_LLM,
                        plan_reviewer_model=DEFAULT_LLM,
                        orchestration_model=DEFAULT_LLM,
                        formatter_model=DEFAULT_LLM,
                    )
                except RuntimeError as exc:
                    print(f"[abort] get_results failed — skipping get_paper: {exc}")
                    _log_error("get_results", str(exc), project_dir=str(thread.project_dir))
                    _stage(f"Thread {i}/{len(threads)} aborted (failed experiment)")
                    continue
                thread.show_results()

            try:
                _stage("get_paper (citation_source=coscientist)")
                print(f"[config] get_paper llm={VISION_LLM} (direct Gemini via GEMINI_API_KEY)")
                thread.get_paper(
                    journal=Journal.AAS,
                    llm=VISION_LLM,
                    add_citations=True,
                    citation_source="coscientist",
                )
            except RuntimeError as exc:
                print(f"[abort] get_paper blocked: {exc}")
                _log_error("get_paper", str(exc), project_dir=str(thread.project_dir))
                _stage(f"Thread {i}/{len(threads)} aborted (paper blocked)")
                continue

            _stage(f"Thread {i}/{len(threads)} complete")

        print(f"\n[done] Full pipeline finished. Logs: {run_log_file}")


if __name__ == "__main__":
    main()
