import os
import sys
import time
from contextlib import contextmanager

from denario import Denario, Journal
from dotenv import load_dotenv

load_dotenv(override=True, dotenv_path="/home/andromedalactea/universityDevelops/thesis/coai-denario/.env")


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
        # Delegate other file-like methods/attrs to primary stream.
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


project_dir = f"/home/andromedalactea/universityDevelops/thesis/coai-denario/develop-eggs/runs/{int(time.time())}"
os.makedirs(project_dir, exist_ok=True)
run_log_file = os.path.join(project_dir, "run_console.log")

with tee_console_to_file(run_log_file):
    print(f"[log] Streaming console output to: {run_log_file}")

    den = Denario(project_dir=project_dir)

    with open("/home/andromedalactea/universityDevelops/thesis/coai-denario/develop-eggs/prompts/astrobiology.md", "r", encoding="utf-8") as file:
        prompt = file.read()

    den.set_data_description(data_description=prompt)
    den.show_data_description()

    den.get_idea_fast(llm="deepseek/deepseek-v4-flash", verbose=True)
    den.show_idea()

    den.check_idea(llm="deepseek/deepseek-v4-flash",  verbose=True)

    # den.add_framework_docs_context(frameworks=["poseidon"], max_documents_per_framework=8)

    den.get_method_fast(llm="deepseek/deepseek-v4-flash", verbose=False)
    den.show_method()

    den.get_results(engineer_model="deepseek/deepseek-v4-flash",
                    researcher_model="deepseek/deepseek-v4-flash",
                    planner_model="deepseek/deepseek-v4-flash",
                    plan_reviewer_model="deepseek/deepseek-v4-flash",
                    orchestration_model="deepseek/deepseek-v4-flash",
                    formatter_model="deepseek/deepseek-v4-flash",
                    )
    den.show_results()

    den.get_paper(journal=Journal.AAS, llm="deepseek/deepseek-v4-flash", add_citations=True)
