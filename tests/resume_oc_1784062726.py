#!/usr/bin/env python3
"""Resume oc_1784062726 get_results from Step 2, then get_paper if successful.

Partial Results must already be moved aside so get_results is not skipped.
"""
from __future__ import annotations

import os
import sys
from contextlib import contextmanager
from pathlib import Path

from dotenv import load_dotenv

DENARIO_ROOT = Path("/home/andromedalactea/universityDevelops/thesis/coai/coai-denario")
load_dotenv(override=True, dotenv_path=str(DENARIO_ROOT / ".env"))

from denario import Denario, Journal  # noqa: E402

PROJECT_DIR = Path(
    "/home/andromedalactea/universityDevelops/thesis/coai/coai-denario/"
    "develop-eggs/runs/oc_1784062726"
)
DEFAULT_LLM = "deepseek/deepseek-v4-flash"
VISION_LLM = os.getenv("VISION_LLM", "gemini-3-flash-preview")
RESTART_AT_STEP = 5
MAX_N_ATTEMPTS = 12


class TeeStream:
    def __init__(self, *streams):
        self.streams = streams

    def write(self, data):
        for stream in self.streams:
            stream.write(data)
            stream.flush()
        return len(data)

    def flush(self):
        for stream in self.streams:
            stream.flush()


@contextmanager
def tee_console_to_file(path: Path, mode: str = "a"):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, mode, encoding="utf-8") as log_f:
        old_out, old_err = sys.stdout, sys.stderr
        sys.stdout = TeeStream(old_out, log_f)
        sys.stderr = TeeStream(old_err, log_f)
        try:
            yield
        finally:
            sys.stdout = old_out
            sys.stderr = old_err


def main() -> int:
    results_path = PROJECT_DIR / "input_files" / "results.md"
    if results_path.is_file() and results_path.stat().st_size > 0:
        head = results_path.read_text(encoding="utf-8", errors="replace")[:80]
        if "Partial Results" in head:
            print(
                f"[abort] Partial Results still at {results_path}; "
                "move it aside before resuming."
            )
            return 1

    log_file = PROJECT_DIR / "run_console.log"
    with tee_console_to_file(log_file):
        print("=" * 72)
        print(
            f"[resume] get_results restart_at_step={RESTART_AT_STEP} "
            f"max_n_attempts={MAX_N_ATTEMPTS} llm={DEFAULT_LLM}"
        )
        print(f"[resume] project_dir={PROJECT_DIR}")
        print("=" * 72)

        den = Denario(project_dir=str(PROJECT_DIR), clear_project_dir=False)
        den.set_all()

        try:
            den.get_results(
                engineer_model=DEFAULT_LLM,
                researcher_model=DEFAULT_LLM,
                planner_model=DEFAULT_LLM,
                plan_reviewer_model=DEFAULT_LLM,
                orchestration_model=DEFAULT_LLM,
                formatter_model=DEFAULT_LLM,
                restart_at_step=RESTART_AT_STEP,
                max_n_attempts=MAX_N_ATTEMPTS,
            )
        except RuntimeError as exc:
            print(f"[abort] get_results failed: {exc}")
            return 2

        den.show_results()
        try:
            print(f"[resume] get_paper llm={VISION_LLM}")
            den.get_paper(
                journal=Journal.AAS,
                llm=VISION_LLM,
                add_citations=True,
                citation_source="coscientist",
            )
        except RuntimeError as exc:
            print(f"[abort] get_paper blocked: {exc}")
            return 3

        print("[done] Resume pipeline finished successfully.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
