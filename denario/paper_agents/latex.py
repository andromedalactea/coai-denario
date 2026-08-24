import subprocess
import os
import re
from pathlib import Path

from .parameters import GraphState
from .prompts import fix_latex_bug_prompt
from .tools import LLM_call, extract_latex_block, temp_file
from .journal import LatexPresets
from .latex_presets import journal_dict
from ..config import INPUT_FILES, PLOTS_FOLDER


def _unescape_latex_filename(name: str) -> str:
    """Undo common LaTeX escapes the LLM wrongly applies inside filenames.

    Underscores in real plot filenames must stay literal ``_``. After refine /
    fix_latex the model often turns ``Fig1_COBRApy.png`` into
    ``Fig1\\_COBRApy.png``, which then fails both disk lookup and XeLaTeX.
    """
    if not name:
        return name
    # Order matters: turn \\_ into _ (and similarly for other file-safe chars).
    return (
        name.replace(r"\_", "_")
        .replace(r"\%", "%")
        .replace(r"\&", "&")
        .replace(r"\#", "#")
    )


def _figure_file_exists(graphics_path: str, plots_dir: Path) -> bool:
    """Return True if an \\includegraphics target resolves to a real file.

    The LLM sometimes invents figure filenames. We only trust paths whose
    basename actually exists in the project's ``input_files/plots`` folder.
    LaTeX allows omitting the extension, so we also match on stem.
    """
    raw_name = os.path.basename(graphics_path.strip().strip("{}").strip())
    name = _unescape_latex_filename(raw_name)
    if not name:
        return False
    candidate = plots_dir / name
    exists = candidate.is_file()
    stem_hit = (
        True
        if exists
        else any(p.stem == Path(name).stem for p in plots_dir.glob("*") if p.is_file())
    )
    raw_exists = (plots_dir / raw_name).is_file() if raw_name != name else exists
    # #region agent log
    try:
        import json as _json, time as _time
        with open("/home/andromedalactea/universityDevelops/thesis/coai/.cursor/debug-741c00.log", "a") as _f:
            _f.write(_json.dumps({"sessionId": "741c00", "hypothesisId": "A", "location": "latex.py:_figure_file_exists", "message": "figure path lookup", "data": {"raw": graphics_path, "raw_basename": raw_name, "unescaped": name, "raw_exists_without_unescape": raw_exists, "exists_after_unescape": exists or stem_hit, "plots_dir": str(plots_dir)}, "timestamp": int(_time.time() * 1000)}) + "\n")
    except Exception:
        pass
    # #endregion
    if exists:
        return True
    stem = Path(name).stem
    return any(p.stem == stem for p in plots_dir.glob("*") if p.is_file())


_INCLUDEGRAPHICS_RE = re.compile(
    r"\\includegraphics(?:\[(?P<opts>[^\]]*)\])?\{(?P<path>[^}]*)\}"
)


def normalize_includegraphics_paths(
    latex_text: str,
    plots_dir: Path,
    plots_rel: str = f"../{INPUT_FILES}/{PLOTS_FOLDER}",
) -> str:
    """Rewrite bare/broken ``\\includegraphics`` targets to the plots folder.

    After refine/fix_latex the model often shortens paths to bare filenames,
    escapes underscores (``\\_``), and/or adds ``draft`` / ``height=3cm``
    workarounds. Restore ``../input_files/plots/<real_basename>`` when the
    file exists and drop draft/height hacks.
    """
    if not latex_text or "\\includegraphics" not in latex_text:
        return latex_text

    def _clean_opts(opts: str | None) -> str:
        if not opts:
            return ""
        parts = [p.strip() for p in opts.split(",") if p.strip()]
        cleaned = []
        for part in parts:
            key = part.split("=", 1)[0].strip().lower()
            # Drop draft and the height workaround fix_latex often invents with it.
            if key == "draft" or key == "height":
                continue
            cleaned.append(part)
        return ",".join(cleaned)

    def _replace(match: "re.Match[str]") -> str:
        opts = match.group("opts")
        raw_path = (match.group("path") or "").strip()
        basename = _unescape_latex_filename(
            os.path.basename(raw_path.strip("{}").strip())
        )
        if not basename or not _figure_file_exists(basename, plots_dir):
            # #region agent log
            try:
                import json as _json, time as _time
                with open("/home/andromedalactea/universityDevelops/thesis/coai/.cursor/debug-741c00.log", "a") as _f:
                    _f.write(_json.dumps({"sessionId": "741c00", "hypothesisId": "B", "location": "latex.py:normalize_includegraphics_paths", "message": "skip normalize; file not found", "data": {"raw_path": raw_path, "basename": basename}, "timestamp": int(_time.time() * 1000)}) + "\n")
            except Exception:
                pass
            # #endregion
            return match.group(0)

        # Prefer the real filename on disk when the LLM omitted the extension.
        resolved = plots_dir / basename
        if not resolved.is_file():
            stem = Path(basename).stem
            matches = [p for p in plots_dir.glob("*") if p.is_file() and p.stem == stem]
            if matches:
                basename = matches[0].name

        new_path = f"{plots_rel.rstrip('/')}/{basename}"
        new_opts = _clean_opts(opts)
        opts_changed = (opts or "") != new_opts
        path_changed = raw_path != new_path

        if path_changed or opts_changed:
            print(
                f"[figures] normalized '{raw_path}'"
                + (f" opts=[{opts}]" if opts_changed else "")
                + f" -> '{new_path}'"
                + (f" opts=[{new_opts}]" if opts_changed else ""),
                flush=True,
            )
            # #region agent log
            try:
                import json as _json, time as _time
                with open("/home/andromedalactea/universityDevelops/thesis/coai/.cursor/debug-741c00.log", "a") as _f:
                    _f.write(_json.dumps({"sessionId": "741c00", "hypothesisId": "C", "location": "latex.py:normalize_includegraphics_paths", "message": "normalized includegraphics", "data": {"raw_path": raw_path, "new_path": new_path, "opts_before": opts, "opts_after": new_opts}, "timestamp": int(_time.time() * 1000)}) + "\n")
            except Exception:
                pass
            # #endregion

        if new_opts:
            return f"\\includegraphics[{new_opts}]{{{new_path}}}"
        return f"\\includegraphics{{{new_path}}}"

    return _INCLUDEGRAPHICS_RE.sub(_replace, latex_text)


def strip_missing_figures(
    latex_text: str,
    plots_dir: Path,
    paper_folder: Path | None = None,
) -> str:
    """Remove ``figure`` environments whose included image does not exist.

    This guards the compiled paper against hallucinated ``\\includegraphics``
    references (missing files would either break compilation or render as
    nothing), while keeping every figure that points to a real plot file.
    """
    if not latex_text or "\\begin{figure}" not in latex_text:
        return latex_text

    figure_pattern = re.compile(r"\\begin\{figure\*?\}.*?\\end\{figure\*?\}", re.DOTALL)
    graphics_pattern = re.compile(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]*)\}")

    def _replace(match: "re.Match[str]") -> str:
        block = match.group(0)
        targets = graphics_pattern.findall(block)
        if not targets:
            return block  # nothing to verify; leave as-is
        exists_flags = [_figure_file_exists(t, plots_dir) for t in targets]
        if all(exists_flags):
            # Basename exists in plots/, but LaTeX may still fail if the path
            # does not resolve from the paper folder (e.g. bare filename).
            if paper_folder is not None:
                for t in targets:
                    candidate = (paper_folder / t.strip()).resolve()
                    if not candidate.is_file():
                        print(
                            f"[warn] Figure basename exists in plots/ but path "
                            f"does not resolve from paper folder: '{t}' "
                            f"(looked for {candidate})",
                            flush=True,
                        )
                        # #region agent log
                        try:
                            import json as _json, time as _time
                            with open("/home/andromedalactea/universityDevelops/thesis/coai/.cursor/debug-741c00.log", "a") as _f:
                                _f.write(_json.dumps({"sessionId": "741c00", "hypothesisId": "D", "location": "latex.py:strip_missing_figures", "message": "basename ok but path unresolved from paper/", "data": {"target": t, "candidate": str(candidate)}, "timestamp": int(_time.time() * 1000)}) + "\n")
                        except Exception:
                            pass
                        # #endregion
            return block
        print(f"[warn] Dropping figure block with missing image(s): {targets}")
        # #region agent log
        try:
            import json as _json, time as _time
            with open("/home/andromedalactea/universityDevelops/thesis/coai/.cursor/debug-741c00.log", "a") as _f:
                _f.write(_json.dumps({"sessionId": "741c00", "hypothesisId": "A", "location": "latex.py:strip_missing_figures", "message": "dropping figure block", "data": {"targets": targets, "exists_flags": exists_flags}, "timestamp": int(_time.time() * 1000)}) + "\n")
        except Exception:
            pass
        # #endregion
        return ""

    return figure_pattern.sub(_replace, latex_text)


# Characters that should be escaped in BibTeX (outside math mode)
special_chars = {
    "_": r"\_",
    "&": r"\&",
    "%": r"\%",
    "#": r"\#",
    "$": r"\$",
    "{": r"\{",
    "}": r"\}",
    "~": r"\~{}",
    "^": r"\^{}",
}


def extract_latex_errors(state):
    """
    This function takes a LaTeX compilation file and extracts the compilation errors.
    """

    with open(state['files']['LaTeX_log'], 'r') as f:
        lines = f.readlines()

    errors = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()

        if line.startswith("! "):  # Start of error
            error_block = [line]
            i += 1

            # Keep capturing lines until a new section or file is loaded
            while i < len(lines):
                next_line = lines[i].strip()

                if (
                    next_line.startswith("! ") or
                    next_line.startswith("(/") or
                    next_line.startswith(")") or
                    next_line.startswith("Package ") or
                    next_line.startswith("Document Class") or
                    next_line.startswith("(/usr") or
                    re.match(r'^\([^\)]+\.sty', next_line) or
                    re.match(r'^\(/', next_line) or
                    re.match(r'^.*\.tex$', next_line)  # new .tex file
                ):
                    break

                # Always include potentially helpful lines
                error_block.append(next_line)
                i += 1

            errors.append("\n".join(error_block))
        else:
            i += 1

    # Write the errors to the output file
    with open(state['files']['LaTeX_err'], 'w') as f:
        if errors:
            f.write("LaTeX Compilation Errors Found:\n\n")
            for error in errors:
                f.write(error + "\n\n")
        else:
            f.write("✅ No LaTeX errors found.\n")


def clean_files(doc_name, doc_folder):

    file_path = Path(doc_name)
    doc_stem = file_path.stem
    for suffix in ['aux', 'log', 'pdf', 'out']:
        if os.path.exists(f'{doc_folder}/{doc_stem}.{suffix}'):
            os.system(f'rm {doc_folder}/{doc_stem}.{suffix}')


def compile_tex_document(state: dict, doc_name: str, doc_folder: str) -> None:

    file_path = Path(doc_name)
    doc_name = file_path.name
    doc_stem = file_path.stem
    bib_path = os.path.join(state['files']['Temp'], "bibliography.bib")

    def run_xelatex(pass_num=None):
        result = subprocess.run(
            ["xelatex", "-interaction=nonstopmode", "-file-line-error", doc_name],
            cwd=doc_folder,
            input="\n",
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            print("❌", end="", flush=True)
            clean_files(doc_name, doc_folder)
            log_output(result)
            extract_latex_errors(state)
            return False
            #raise RuntimeError(f"XeLaTeX failed (pass {pass_num}):\n{result.stderr}")
        return True

    def run_bibtex():
        result = subprocess.run(["bibtex", doc_stem], cwd=doc_folder,
                                capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"BibTeX failed:\n{result.stderr}")

    def log_output(result):
        with open(state['files']['LaTeX_log'], 'a') as f:
            f.write("---- STDOUT ----\n")
            f.write(result.stdout)
            f.write("---- STDERR ----\n")
            f.write(result.stderr)

    # Pass 1
    if not(run_xelatex(pass_num=1)):
        return False

    # Bibliography step if needed
    if os.path.exists(bib_path):
        run_bibtex()
        total_passes = 3
    else:
        total_passes = 2

    # Additional passes
    for i in range(2, total_passes + 1):
        run_xelatex(pass_num=i)

    print("✅", end="", flush=True)
    clean_files(doc_name, doc_folder)
    return True
    

def compile_latex(state: GraphState, paper_name: str) -> None:
    """Compile the generated latex file

    Args:
        state (GraphState): input state
        paper_name (str): name of the paper
    """

    # get the paper stem
    paper_stem = Path(paper_name).stem

    def run_xelatex():
        return subprocess.run(["xelatex", "-interaction=nonstopmode", "-file-line-error", paper_name],
                              cwd=state['files']['Paper_folder'],
                              input="\n", capture_output=True,
                              text=True, check=True)

    def run_bibtex():
        subprocess.run(["bibtex", paper_stem],
                       cwd=state['files']['Paper_folder'],
                       capture_output=True, text=True)

    def log_output(i, result_or_error, is_error=False):
        with open(state['files']['LaTeX_log'], 'a') as f:
            f.write(f"\n==== {'ERROR' if is_error else 'PASS'} on iteration {i} ====\n")
            f.write("---- STDOUT ----\n")
            f.write(result_or_error.stdout or "")
            f.write("---- STDERR ----\n")
            f.write(result_or_error.stderr or "")

    # Try to compile it the first time
    print(f'Compiling {paper_stem}'.ljust(33,'.'), end="", flush=True)
    try:
        run_xelatex()
        print("✅", end="", flush=True)
    except subprocess.CalledProcessError as e:
        log_output("Pass 1", e, is_error=True)
        print("❌", end="", flush=True)

    # if there is bibliography, compile it
    further_iterations = 1
    if os.path.exists(f"{state['files']['Paper_folder']}/bibliography.bib"):
        run_bibtex()
        further_iterations =2

    # Compile it two more times to put references and citations
    for i in range(further_iterations):        
        try:
            run_xelatex()
            print("✅", end="", flush=True)
        except subprocess.CalledProcessError as e:
            log_output(f"Final Pass {i+1}", e, is_error=True)
            print("❌", end="", flush=True)

    # remove auxiliary files
    for fin in [f'{paper_stem}.aux', f'{paper_stem}.log', f'{paper_stem}.out',
                f'{paper_stem}.bbl', f'{paper_stem}.blg', f'{paper_stem}.synctex.gz',
                f'{paper_stem}.synctex(busy)']:
        if os.path.exists(f"{state['files']['Paper_folder']}/{fin}"):
            os.remove(f"{state['files']['Paper_folder']}/{fin}")

    print("")



def save_paper(state: GraphState, paper_name: str):
    """
    This function just saves the current state of the paper

    Args:
       state: state of the graph
       name: name of the file to save the paper
    """

    journaldict: LatexPresets = journal_dict[state['paper']['journal']]

    author = "COAI"
    affiliation = ""

    # Restore includegraphics paths corrupted by refine/fix_latex, then drop
    # any figure environments that still reference non-existent image files.
    plots_dir = Path(f"{state['files']['Folder']}/{INPUT_FILES}/{PLOTS_FOLDER}")
    paper_folder = Path(state['files']['Paper_folder'])
    sections_with_figures = ("Introduction", "Methods", "Results", "Conclusions")
    for _section in sections_with_figures:
        if state['paper'].get(_section):
            state['paper'][_section] = normalize_includegraphics_paths(
                state['paper'][_section], plots_dir
            )
            state['paper'][_section] = strip_missing_figures(
                state['paper'][_section], plots_dir, paper_folder=paper_folder
            )

    paper = rf"""\documentclass[{journaldict.layout}]{{{journaldict.article}}}

\usepackage{{amsmath}}
\usepackage{{multirow}}
\usepackage{{natbib}}
\usepackage{{graphicx}} 
\usepackage{{tabularx}}
{journaldict.usepackage}


\begin{{document}}

{journaldict.title}{{{state['paper'].get('Title','')}}}

{journaldict.author(author)}
{journaldict.affiliation(affiliation)}

{journaldict.abstract(state['paper'].get('Abstract',''))}
{journaldict.keywords(state['paper']['Keywords'])}


\section{{Introduction}}
\label{{sec:intro}}
{state['paper'].get('Introduction','')}

\section{{Methods}}
\label{{sec:methods}}
{state['paper'].get('Methods','')}

\section{{Results}}
\label{{sec:results}}
{state['paper'].get('Results','')}

\section{{Conclusions}}
\label{{sec:conclusions}}
{state['paper'].get('Conclusions','')}

\bibliography{{bibliography}}{{}}
{journaldict.bibliographystyle}

\end{{document}}
"""
    
    # save paper to file
    f_in = f"{state['files']['Paper_folder']}/{paper_name}"
    with open(f_in, 'w', encoding='utf-8') as f:
        f.write(paper)


def save_bib(state: GraphState):
    with open(f"{state['files']['Paper_folder']}/bibliography_temp.bib", 'a', encoding='utf-8') as f:
        f.write(state['paper']['References'].strip() + "\n")    



def escape_special_chars(text):
    # Split into math and non-math parts
    parts = re.split(r'(\$.*?\$)', text)  # keep $...$ parts intact
    sanitized = []

    for part in parts:
        if part.startswith('$') and part.endswith('$'):
            # Don't touch math parts
            sanitized.append(part)
        else:
            # Escape special characters
            for char, escaped in special_chars.items():
                part = part.replace(char, escaped)
            sanitized.append(part)

    return ''.join(sanitized)


def process_bib_file(input_file, output_file):
    with open(input_file, 'r') as fin:
        lines = fin.readlines()

    processed_lines = []
    for line in lines:
        if line.strip().startswith('title') or line.strip().startswith('journal'):
            key, value = line.split('=', 1)
            # quote_char = '"' if '"' in value else '{'
            content = re.search(r'[{\"](.+)[}\"]', value).group(1)
            escaped_content = escape_special_chars(content)

            # Optional: preserve acronyms (wrap them in braces)
            escaped_content = re.sub(r'\b([A-Z]{2,})\b', r'{\1}', escaped_content)

            processed_lines.append(f'  {key.strip()} = {{{escaped_content}}},\n')
        else:
            processed_lines.append(line)

    with open(output_file, 'w') as fout:
        fout.writelines(processed_lines)

    print(f"Sanitized BibTeX saved to: {output_file}")

    
def fix_latex(state, f_temp):
    """
    This function is designed to attemp to fix LaTeX errors
    The function returns the state and whether it has fixed the problem or not
    """

    file_path = Path(f_temp)
    f_stem    = file_path.with_suffix('')
    suffix    = file_path.suffix
    plots_dir = Path(f"{state['files']['Folder']}/{INPUT_FILES}/{PLOTS_FOLDER}")
    
    # You have three attemps to fix the problem
    for i in range(3):

        # make a LLM call with the problematic text and the LaTeX errors
        # uses state['files']['LaTeX_err'] and state['latex']['sction'] for the prompt
        PROMPT = fix_latex_bug_prompt(state)  
        state, result = LLM_call(PROMPT, state)
        fixed_text = extract_latex_block(state, result, "Text")
        fixed_text = normalize_includegraphics_paths(fixed_text, plots_dir)
        state['paper'][state['latex']['section_to_fix']] = fixed_text

        # save text to file
        f_name = f"{f_stem}_v{i+1}{suffix}"
        temp_file(state, f_name, 'write', fixed_text)

        # compile again; if successful change file names and exit
        if compile_tex_document(state, f_name, state['files']['Temp']):
            os.system(f'mv {f_temp} {f_stem}_orig{suffix}')
            os.system(f"mv {f_name} {f_temp}")
            return state, True
    
    return state, False
        

def fix_percent(text):
    """
    This function replaces any % (that is not \\%) by \\%. This is useful as in the abstract many times percentiles are quoted and if not \\%, LaTeX will interpret it as a comment.
    """
    
    # Replace any % that is not preceded by a backslash
    return re.sub(r'(?<!\\)%', r'\\%', text)
