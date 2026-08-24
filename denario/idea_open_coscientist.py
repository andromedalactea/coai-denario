"""Open-coscientist idea backend for Denario.

Orchestrates ``HypothesisGenerator``, ranks hypotheses by Elo, writes
``idea.md`` plus literature artifacts under ``input_files/coscientist/``, and
converts references into a BibTeX bibliography for the paper pipeline.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .config import INPUT_FILES, IDEA_FILE, DESCRIPTION_FILE, REPO_DIR

COSCIENTIST_DIR = "coscientist"
COSCIENTIST_BIB = "bibliography.bib"
COSCIENTIST_META = "meta.json"
COSCIENTIST_SUMMARY = "summary.json"
COSCIENTIST_REFS = "references.json"
COSCIENTIST_HYP = "selected_hypothesis.json"

_ACADEMIC_TOOLS_REL = (
    Path("src")
    / "open_coscientist"
    / "config"
    / "examples"
    / "academic_semantic_scholar.yaml"
)


def _candidate_oc_roots() -> list[Path]:
    """Locate the open-coscientist checkout (sibling, Docker bind-mount, or env)."""
    roots: list[Path] = []
    for env_name in ("COSCIENTIST_ROOT", "HOST_OPEN_COSCIENTIST"):
        raw = (os.getenv(env_name) or "").strip()
        if raw:
            roots.append(Path(raw))
    roots.extend(
        [
            REPO_DIR / ".deps" / "coai-open-coscientist",
            REPO_DIR.parent / "coai-open-coscientist",
        ]
    )
    seen: set[str] = set()
    out: list[Path] = []
    for root in roots:
        key = str(root)
        if key in seen:
            continue
        seen.add(key)
        out.append(root)
    return out


def _default_academic_tools_config() -> Path:
    for root in _candidate_oc_roots():
        path = root / _ACADEMIC_TOOLS_REL
        if path.is_file():
            return path
    return _candidate_oc_roots()[-1] / _ACADEMIC_TOOLS_REL


@dataclass
class OpenCoscientistResult:
    """Structured result from a single open-coscientist run."""

    hypotheses: list[dict[str, Any]]
    selected: list[dict[str, Any]]
    references: list[dict[str, Any]]
    bibliography_bib: str
    run_dir: str | None
    summary: dict[str, Any] = field(default_factory=dict)


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return int(raw)


def check_academic_mcp(url: str | None = None, timeout: float = 3.0) -> None:
    """Raise RuntimeError if the academic MCP endpoint is unreachable."""
    mcp_url = url or os.getenv("ACADEMIC_MCP_SERVER_URL", "http://localhost:8889/mcp")
    origin = mcp_url.rstrip("/").removesuffix("/mcp") or mcp_url
    candidates = [mcp_url, origin, f"{origin}/"]
    last_err: Exception | None = None
    for candidate in candidates:
        try:
            req = urllib.request.Request(candidate, method="GET")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                # Any HTTP response (including 4xx from MCP) means the server is up.
                _ = resp.status
                return
        except urllib.error.HTTPError:
            # Server answered — good enough for a health probe.
            return
        except Exception as exc:  # noqa: BLE001
            last_err = exc
    raise RuntimeError(
        f"Academic MCP is not reachable at {mcp_url}. "
        "Start the external MCP server (port 8889) before using "
        "get_idea(mode='open_coscientist'). "
        f"Last error: {last_err}"
    )


def _sanitize_bib_key(key: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_:\-]", "", key)
    if not cleaned:
        cleaned = "ref"
    if cleaned[0].isdigit():
        cleaned = f"ref{cleaned}"
    return cleaned[:80]


def _authors_to_bib(authors: Any) -> str:
    if not authors:
        return "Unknown"
    names: list[str] = []
    if isinstance(authors, list):
        for a in authors:
            if isinstance(a, str):
                names.append(a)
            elif isinstance(a, dict):
                names.append(a.get("name") or a.get("author") or str(a))
            else:
                names.append(str(a))
    else:
        names.append(str(authors))
    # BibTeX uses " and " between authors.
    return " and ".join(n for n in names if n) or "Unknown"


def _escape_bib_field(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("{", "\\{")
        .replace("}", "\\}")
        .replace("\n", " ")
        .strip()
    )


def reference_to_bibtex_entry(ref: dict[str, Any], bib_key: str) -> str:
    """Convert one open-coscientist reference dict into a BibTeX entry."""
    title = _escape_bib_field(str(ref.get("title") or "Untitled"))
    authors = _escape_bib_field(_authors_to_bib(ref.get("authors")))
    year = ref.get("year") or "n.d."
    venue = _escape_bib_field(str(ref.get("venue") or ""))
    url = str(ref.get("url") or "")
    abstract = _escape_bib_field(str(ref.get("abstract") or ""))
    source_id = str(ref.get("id") or "")

    # Prefer a real URL when the url field is a Semantic Scholar paper id.
    if url and not url.startswith("http"):
        if re.fullmatch(r"[0-9a-f]{40}", url) or re.fullmatch(r"[0-9a-f]{40}", source_id):
            ss_id = url if re.fullmatch(r"[0-9a-f]{40}", url) else source_id
            url = f"https://www.semanticscholar.org/paper/{ss_id}"
        elif source_id and re.fullmatch(r"[0-9a-f]{40}", source_id):
            url = f"https://www.semanticscholar.org/paper/{source_id}"

    fields = [
        f"  title = {{{title}}}",
        f"  author = {{{authors}}}",
        f"  year = {{{year}}}",
    ]
    if venue:
        fields.append(f"  journal = {{{venue}}}")
    if url:
        fields.append(f"  url = {{{_escape_bib_field(url)}}}")
    if abstract:
        fields.append(f"  abstract = {{{abstract}}}")
    if source_id:
        fields.append(f"  note = {{semantic_scholar_id: {_escape_bib_field(source_id)}}}")

    return f"@article{{{bib_key},\n" + ",\n".join(fields) + "\n}"


def build_bibliography(
    references: list[dict[str, Any]],
    citation_map: dict[str, Any] | None = None,
) -> tuple[str, dict[str, str]]:
    """Build BibTeX string and a map from citation labels (C1, ...) to bib keys.

    Returns:
        (bibtex_string, label_to_bibkey)
    """
    label_to_key: dict[str, str] = {}
    entries: list[str] = []
    used_keys: set[str] = set()

    # Prefer citation_map labels when available (C1, C2, ...).
    if citation_map:
        for label, meta in citation_map.items():
            if not isinstance(meta, dict):
                continue
            title = str(meta.get("title") or label)
            year = meta.get("year") or "n.d."
            first_author = "Unknown"
            authors = meta.get("authors") or []
            if isinstance(authors, list) and authors:
                first = authors[0]
                first_author = first if isinstance(first, str) else str(first)
            elif isinstance(authors, str):
                first_author = authors
            surname = re.split(r"[\s,]+", first_author.strip())[-1] or "Unknown"
            bib_key = _sanitize_bib_key(f"{surname}{year}")
            base = bib_key
            n = 1
            while bib_key in used_keys:
                n += 1
                bib_key = f"{base}_{n}"
            used_keys.add(bib_key)
            label_to_key[str(label)] = bib_key

            # Enrich from references.json when titles match.
            matched = None
            for ref in references:
                if str(ref.get("title") or "").strip().lower() == title.strip().lower():
                    matched = ref
                    break
            entry_src = matched or {
                "title": title,
                "authors": authors,
                "year": year,
                "url": meta.get("url"),
                "id": meta.get("url"),
                "venue": meta.get("venue"),
                "abstract": meta.get("abstract"),
            }
            entries.append(reference_to_bibtex_entry(entry_src, bib_key))

    # Add remaining references not covered by citation_map.
    covered_titles = {
        str((citation_map or {}).get(lab, {}).get("title") or "").strip().lower()
        for lab in label_to_key
    }
    for i, ref in enumerate(references, start=1):
        title = str(ref.get("title") or "").strip().lower()
        if title and title in covered_titles:
            continue
        keys = ref.get("citation_keys") or []
        label = None
        if isinstance(keys, list):
            for k in keys:
                if k and k not in label_to_key:
                    label = str(k)
                    break
        if label is None:
            label = f"R{i}"
        year = ref.get("year") or "n.d."
        authors = ref.get("authors") or []
        first_author = "Unknown"
        if isinstance(authors, list) and authors:
            first = authors[0]
            first_author = first if isinstance(first, str) else str(first)
        surname = re.split(r"[\s,]+", str(first_author).strip())[-1] or "Unknown"
        bib_key = _sanitize_bib_key(f"{surname}{year}")
        base = bib_key
        n = 1
        while bib_key in used_keys:
            n += 1
            bib_key = f"{base}_{n}"
        used_keys.add(bib_key)
        label_to_key[label] = bib_key
        entries.append(reference_to_bibtex_entry(ref, bib_key))

    return "\n\n".join(entries).strip() + ("\n" if entries else ""), label_to_key


def hypothesis_to_idea_markdown(hyp: dict[str, Any]) -> str:
    """Map an open-coscientist hypothesis dict to Denario ``idea.md`` markdown."""
    text = (hyp.get("text") or "").strip()
    explanation = (hyp.get("explanation") or "").strip()
    experiment = (hyp.get("experiment") or "").strip()
    grounding = (hyp.get("literature_grounding") or "").strip()
    score = hyp.get("score")
    elo = hyp.get("elo_rating")
    method = hyp.get("generation_method") or ""

    parts = ["# Hypothesis", text, ""]
    if explanation:
        parts.extend(["## Explanation", explanation, ""])
    if experiment:
        parts.extend(["## Proposed experiment", experiment, ""])
    if grounding:
        parts.extend(["## Literature grounding", grounding, ""])
    meta_bits = []
    if score is not None:
        meta_bits.append(f"score={score}")
    if elo is not None:
        meta_bits.append(f"elo={elo}")
    if method:
        meta_bits.append(f"generation_method={method}")
    if meta_bits:
        parts.extend(["## Metadata", ", ".join(meta_bits), ""])
    return "\n".join(parts).rstrip() + "\n"


def coscientist_dir(project_dir: str | Path) -> Path:
    return Path(project_dir) / INPUT_FILES / COSCIENTIST_DIR


def write_coscientist_artifacts(
    project_dir: str | Path,
    *,
    hypothesis: dict[str, Any],
    references: list[dict[str, Any]],
    bibliography_bib: str,
    label_to_key: dict[str, str],
    summary: dict[str, Any] | None = None,
    run_dir: str | None = None,
    rank: int = 1,
) -> Path:
    """Persist idea.md + coscientist literature payload for one Denario thread."""
    project_dir = Path(project_dir)
    idea_path = project_dir / INPUT_FILES / IDEA_FILE
    idea_path.parent.mkdir(parents=True, exist_ok=True)
    idea_md = hypothesis_to_idea_markdown(hypothesis)
    idea_path.write_text(idea_md, encoding="utf-8")

    out = coscientist_dir(project_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / COSCIENTIST_BIB).write_text(bibliography_bib, encoding="utf-8")
    (out / COSCIENTIST_REFS).write_text(
        json.dumps(references, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (out / COSCIENTIST_HYP).write_text(
        json.dumps(hypothesis, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    if summary is not None:
        (out / COSCIENTIST_SUMMARY).write_text(
            json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    meta = {
        "citation_source": "coscientist",
        "rank": rank,
        "run_dir": run_dir,
        "label_to_bibkey": label_to_key,
        "elo_rating": hypothesis.get("elo_rating"),
        "score": hypothesis.get("score"),
    }
    (out / COSCIENTIST_META).write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Convenience copy of the idea markdown inside the coscientist folder.
    (out / "idea.md").write_text(idea_md, encoding="utf-8")
    return out


def load_coscientist_meta(project_dir: str | Path) -> dict[str, Any] | None:
    meta_path = coscientist_dir(project_dir) / COSCIENTIST_META
    if not meta_path.is_file():
        return None
    return json.loads(meta_path.read_text(encoding="utf-8"))


def has_coscientist_bibliography(project_dir: str | Path) -> bool:
    bib = coscientist_dir(project_dir) / COSCIENTIST_BIB
    return bib.is_file() and bib.stat().st_size > 0


def resolve_tools_config(tools_config: str | Path | None = None) -> str:
    if tools_config is not None:
        path = Path(tools_config).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f"tools_config not found: {path}")
        return str(path)
    env_path = os.getenv("COSCIENTIST_TOOLS_CONFIG")
    if env_path:
        path = Path(env_path).expanduser().resolve()
        if path.is_file():
            return str(path)
    default_path = _default_academic_tools_config()
    if default_path.is_file():
        return str(default_path.resolve())
    raise FileNotFoundError(
        "Could not locate academic_semantic_scholar.yaml "
        f"(looked at {default_path}). "
        "Pass tools_config=..., set COSCIENTIST_TOOLS_CONFIG, or bind-mount "
        "open-coscientist at /workspace/.deps/coai-open-coscientist."
    )


def _normalize_streamed_result(
    last_state: dict[str, Any] | None,
    *,
    research_goal: str,
    start_time: float,
) -> dict[str, Any]:
    """Turn ConsoleReporter's final streamed state into the non-streaming result shape."""
    if not last_state:
        return {
            "hypotheses": [],
            "meta_review": {},
            "research_plan": {},
            "tournament_matchups": [],
            "evolution_details": [],
            "debate_transcripts": None,
            "execution_time": time.time() - start_time,
            "metrics": {},
            "run_id": None,
            "articles": [],
            "articles_with_reasoning": None,
            "research_goal": research_goal,
        }

    hypotheses = list(last_state.get("hypotheses") or [])
    execution_time = float(last_state.get("execution_time") or (time.time() - start_time))
    metrics = last_state.get("metrics") or {}
    return {
        "hypotheses": hypotheses,
        "meta_review": last_state.get("meta_review") or {},
        "research_plan": last_state.get("research_plan") or {},
        "tournament_matchups": last_state.get("tournament_matchups") or [],
        "evolution_details": last_state.get("evolution_details") or [],
        "debate_transcripts": last_state.get("debate_transcripts"),
        "execution_time": execution_time,
        "metrics": {
            "total_time": execution_time,
            "hypothesis_count": metrics.get("hypothesis_count", len(hypotheses)),
            "reviews_count": metrics.get("reviews_count", 0),
            "tournaments_count": metrics.get("tournaments_count", 0),
            "evolutions_count": metrics.get("evolutions_count", 0),
            "llm_calls": metrics.get("llm_calls", 0),
            **({k: v for k, v in metrics.items() if k not in {
                "hypothesis_count", "reviews_count", "tournaments_count",
                "evolutions_count", "llm_calls",
            }}),
        },
        "run_id": last_state.get("run_id"),
        "articles": list(last_state.get("articles") or []),
        "articles_with_reasoning": last_state.get("articles_with_reasoning"),
        "research_goal": research_goal,
        "run_dir": last_state.get("run_dir"),
    }


async def _generate_async(
    research_goal: str,
    *,
    model_name: str,
    max_iterations: int,
    initial_hypotheses_count: int,
    evolution_max_count: int,
    tools_config: str,
    enable_literature_review: bool,
    enable_tool_calling: bool,
    runs_dir: str | Path | None,
    verbose: bool = True,
) -> tuple[dict[str, Any], str | None]:
    """Run open-coscientist.

    When ``verbose=True`` (default), uses the same streaming ConsoleReporter
    path as ``examples/run.py`` so Denario shows live node-by-node progress.
    """
    from open_coscientist import HypothesisGenerator
    from open_coscientist.console import ConsoleReporter, default_progress_callback
    from rich.console import Console
    from rich.panel import Panel

    if runs_dir is not None:
        os.environ["COSCIENTIST_RUNS_DIR"] = str(Path(runs_dir).resolve())

    generator = HypothesisGenerator(
        model_name=model_name,
        max_iterations=max_iterations,
        initial_hypotheses_count=initial_hypotheses_count,
        evolution_max_count=evolution_max_count,
        tools_config=tools_config,
    )
    opts = {
        "enable_literature_review_node": enable_literature_review,
        "enable_tool_calling_generation": enable_tool_calling,
    }

    if not verbose:
        result = await generator.generate_hypotheses(
            research_goal=research_goal,
            stream=False,
            opts=opts,
        )
        run_dir = None
        if generator.current_run_folder is not None:
            run_dir = str(generator.current_run_folder.run_dir)
        return result, run_dir

    # Live rich progress — same UX as standalone open-coscientist.
    console = Console()
    tools_count = max(1, initial_hypotheses_count // 2) if enable_tool_calling else 0
    debate_count = (
        initial_hypotheses_count - tools_count
        if enable_tool_calling
        else initial_hypotheses_count
    )
    if enable_tool_calling and debate_count == 0:
        tools_count = initial_hypotheses_count
        debate_count = 0

    console.print()
    console.print(
        Panel(
            f"Pipeline model (all nodes): [bold]{model_name}[/bold]\n"
            f"Academic MCP: [bold]{os.getenv('ACADEMIC_MCP_SERVER_URL', 'http://localhost:8889/mcp')}[/bold]\n"
            f"Runs dir: [bold]{os.getenv('COSCIENTIST_RUNS_DIR', './coscientist_runs')}[/bold]\n"
            f"Hypotheses: [bold]{initial_hypotheses_count}[/bold] "
            f"({tools_count} tool-based + {debate_count} debate) | "
            f"evolve top [bold]{evolution_max_count}[/bold] × [bold]{max_iterations}[/bold] iter\n"
            f"Features: lit_review=[bold]{enable_literature_review}[/bold]  "
            f"tool_gen=[bold]{enable_tool_calling}[/bold]  "
            f"dev_mode=[bold]{os.getenv('COSCIENTIST_DEV_MODE', 'false')}[/bold]  "
            f"reasoning=[bold]{os.getenv('DEEPSEEK_REASONING_EFFORT', '(default)')}[/bold]",
            title="[cyan]Open Coscientist (via Denario)[/cyan]",
            border_style="cyan",
        )
    )
    console.file.flush()

    start_time = time.time()
    reporter = ConsoleReporter(console=console)
    # Do not pass run_folder here: current_run_folder is only set once streaming
    # begins (_prepare_generation). ConsoleReporter auto-detects from state["run_dir"].
    last_state = await reporter.run(
        event_stream=generator.generate_hypotheses(
            research_goal=research_goal,
            progress_callback=default_progress_callback,
            opts=opts,
            stream=True,
        ),
        research_goal=research_goal,
    )

    result = _normalize_streamed_result(
        last_state,
        research_goal=research_goal,
        start_time=start_time,
    )
    run_dir = None
    if generator.current_run_folder is not None:
        run_dir = str(generator.current_run_folder.run_dir)
    elif result.get("run_dir"):
        run_dir = str(result["run_dir"])
    return result, run_dir


def run_open_coscientist(
    research_goal: str,
    *,
    project_dir: str | Path,
    top_n: int = 1,
    model_name: str | None = None,
    max_iterations: int | None = None,
    initial_hypotheses_count: int | None = None,
    evolution_max_count: int | None = None,
    tools_config: str | Path | None = None,
    enable_literature_review: bool | None = None,
    enable_tool_calling: bool | None = None,
    check_mcp: bool = True,
    verbose: bool = True,
) -> OpenCoscientistResult:
    """Run open-coscientist and return ranked hypotheses + bibliography.

    When ``verbose=True`` (default), streams the same Rich console progress
    used by standalone ``examples/run.py``.

    Does not write Denario project files; callers use
    :func:`write_coscientist_artifacts` (and fan-out) for that.
    """
    if top_n < 1:
        raise ValueError("top_n must be >= 1")

    if check_mcp:
        check_academic_mcp()

    model = model_name or os.getenv("MODEL_NAME", "openrouter/deepseek/deepseek-v4-flash")
    max_iter = (
        max_iterations
        if max_iterations is not None
        else _env_int("MAX_ITERATIONS", 1)
    )
    init_count = (
        initial_hypotheses_count
        if initial_hypotheses_count is not None
        else _env_int("INITIAL_HYPOTHESES_COUNT", 4)
    )
    evo_count = (
        evolution_max_count
        if evolution_max_count is not None
        else _env_int("EVOLUTION_MAX_COUNT", 2)
    )
    lit = (
        enable_literature_review
        if enable_literature_review is not None
        else _env_bool("ENABLE_LITERATURE_REVIEW_NODE", True)
    )
    tools = (
        enable_tool_calling
        if enable_tool_calling is not None
        else _env_bool("ENABLE_TOOL_CALLING_GENERATION", True)
    )
    tools_cfg = resolve_tools_config(tools_config)

    runs_dir = Path(project_dir) / "coscientist_runs"
    runs_dir.mkdir(parents=True, exist_ok=True)

    result, run_dir = asyncio.run(
        _generate_async(
            research_goal,
            model_name=model,
            max_iterations=max_iter,
            initial_hypotheses_count=init_count,
            evolution_max_count=evo_count,
            tools_config=tools_cfg,
            enable_literature_review=lit,
            enable_tool_calling=tools,
            runs_dir=runs_dir,
            verbose=verbose,
        )
    )

    hypotheses = list(result.get("hypotheses") or [])
    hypotheses.sort(key=lambda h: (h.get("elo_rating") is not None, h.get("elo_rating") or 0), reverse=True)
    selected = hypotheses[:top_n]
    if not selected:
        raise RuntimeError("open-coscientist returned no hypotheses")

    references = list(result.get("articles") or [])
    # Prefer on-disk references.json when available (richer metadata).
    if run_dir:
        refs_path = Path(run_dir) / "literature" / "references.json"
        if refs_path.is_file():
            try:
                references = json.loads(refs_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                pass
        # Also copy summary into memory if present.
        summary_path = Path(run_dir) / "results" / "summary.json"
        if summary_path.is_file():
            try:
                disk_summary = json.loads(summary_path.read_text(encoding="utf-8"))
                result = {**disk_summary, **result}
            except json.JSONDecodeError:
                pass

    # Build a union bibliography from the top hypothesis citation maps + all refs.
    union_cmap: dict[str, Any] = {}
    for hyp in selected:
        cmap = hyp.get("citation_map") or {}
        if isinstance(cmap, dict):
            union_cmap.update(cmap)

    bibtex, _label_to_key = build_bibliography(references, union_cmap)

    return OpenCoscientistResult(
        hypotheses=hypotheses,
        selected=selected,
        references=references,
        bibliography_bib=bibtex,
        run_dir=run_dir,
        summary=result,
    )


def materialize_thread_artifacts(
    project_dir: str | Path,
    oc_result: OpenCoscientistResult,
    *,
    hypothesis_index: int = 0,
) -> dict[str, str]:
    """Write idea + literature for one selected hypothesis into ``project_dir``."""
    hyp = oc_result.selected[hypothesis_index]
    cmap = hyp.get("citation_map") if isinstance(hyp.get("citation_map"), dict) else {}
    bibtex, label_to_key = build_bibliography(oc_result.references, cmap)
    # Fall back to the union bib if this hypothesis has no citation_map.
    if not bibtex.strip():
        bibtex = oc_result.bibliography_bib
        _, label_to_key = build_bibliography(oc_result.references, None)

    out = write_coscientist_artifacts(
        project_dir,
        hypothesis=hyp,
        references=oc_result.references,
        bibliography_bib=bibtex,
        label_to_key=label_to_key,
        summary=oc_result.summary,
        run_dir=oc_result.run_dir,
        rank=hypothesis_index + 1,
    )
    return {
        "idea_path": str(Path(project_dir) / INPUT_FILES / IDEA_FILE),
        "coscientist_dir": str(out),
        "bibliography": str(out / COSCIENTIST_BIB),
    }


def copy_data_description(src_project: str | Path, dst_project: str | Path) -> None:
    src = Path(src_project) / INPUT_FILES / DESCRIPTION_FILE
    dst_dir = Path(dst_project) / INPUT_FILES
    dst_dir.mkdir(parents=True, exist_ok=True)
    if src.is_file():
        shutil.copy2(src, dst_dir / DESCRIPTION_FILE)
