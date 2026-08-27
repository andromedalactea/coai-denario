"""Tests for curated plot collection and figure-first paper writing."""

from __future__ import annotations

from pathlib import Path

from denario.paper_agents.agents_graph import build_graph
from denario.paper_agents.figure_context import figure_brief_block, format_figure_brief
from denario.paper_agents.prompts import (
    abstract_prompt,
    conclusions_prompt,
    refine_results_prompt,
    results_prompt,
)


def _write_png(path: Path) -> None:
    # Minimal valid 1x1 PNG (will not pass the visual critic; collection tests
    # only need a real file on disk).
    path.write_bytes(
        bytes.fromhex(
            "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
            "0000000a49444154789c63000100000500010d0a2db40000000049454e44ae426082"
        )
    )


def test_collect_plot_paths_uses_dossiers_and_caps(tmp_path: Path):
    from denario.experiment import Experiment

    exp_dir = tmp_path / "experiment"
    data_dir = exp_dir / "control" / "data"
    data_dir.mkdir(parents=True)
    good = data_dir / "core.png"
    extra = data_dir / "junk.png"
    other = data_dir / "noise.png"
    for path in (good, extra, other):
        _write_png(path)

    exp = Experiment.__new__(Experiment)
    exp.experiment_dir = str(exp_dir)
    exp.results = ""
    dossiers = [
        {
            "filename": "core.png",
            "path": str(good),
            "verdict": "ACCEPTABLE",
            "preprint_ready": True,
            "scientific_priority": 1,
            "scientific_purpose": "main comparison",
        },
        {
            "filename": "junk.png",
            "path": str(extra),
            "verdict": "DROP",
            "preprint_ready": False,
            "scientific_priority": 1,
        },
        {
            "filename": "noise.png",
            "path": str(other),
            "verdict": "ACCEPTABLE",
            "preprint_ready": True,
            "scientific_priority": 2,
        },
    ]
    paths = exp._collect_plot_paths(
        [str(good), str(extra), str(other)],
        {"figure_dossiers": dossiers},
    )
    names = [Path(p).name for p in paths]
    assert "figure_dossiers.json" in names
    image_names = [n for n in names if n.endswith(".png")]
    assert image_names == ["core.png", "noise.png"]
    assert "junk.png" not in image_names


def test_collect_does_not_vacuum_experiment_tree(tmp_path: Path):
    from denario.experiment import Experiment

    exp_dir = tmp_path / "experiment"
    data_dir = exp_dir / "control" / "data"
    data_dir.mkdir(parents=True)
    stray = exp_dir / "planning" / "diagram.png"
    stray.parent.mkdir(parents=True)
    _write_png(stray)
    kept = data_dir / "spectrum.png"
    _write_png(kept)

    exp = Experiment.__new__(Experiment)
    exp.experiment_dir = str(exp_dir)
    exp.results = "FIGURE_SAVED: spectrum.png | purpose=the result\n"
    paths = exp._collect_plot_paths(
        [],
        {
            "figure_dossiers": [{
                "filename": "spectrum.png",
                "path": str(kept),
                "verdict": "ACCEPTABLE",
                "preprint_ready": True,
                "scientific_priority": 1,
            }]
        },
    )
    names = [Path(p).name for p in paths]
    assert "spectrum.png" in names
    assert "diagram.png" not in names


def test_paper_graph_analyzes_figures_before_writing():
    graph = build_graph()
    compiled = graph.get_graph()
    node_ids = set(compiled.nodes)
    assert "figure_analysis_node" in node_ids
    assert "plots_node" not in node_ids
    edges = {(edge.source, edge.target) for edge in compiled.edges}
    assert ("preprocess_node", "figure_analysis_node") in edges
    assert ("figure_analysis_node", "keywords_node") in edges
    assert ("methods_node", "results_node") in edges
    assert ("results_node", "conclusions_node") in edges
    assert ("conclusions_node", "refine_results") in edges


def _paper_state():
    return {
        "writer": "astrophysicist",
        "paper": {
            "Title": "T",
            "Abstract": "A",
            "Introduction": "I",
            "Methods": "M",
            "Results": "R",
        },
        "idea": {
            "Idea": "idea",
            "Methods": "methods",
            "Results": "results",
        },
        "figures": {
            "brief": format_figure_brief([{
                "filename": "spectrum_comparison.png",
                "scientific_purpose": "Model vs baseline transmission",
                "visual_description": "Blue model curve lies above the gray baseline near 4.5 um.",
                "quantitative_takeaways": ["feature depth 200 ppm"],
                "recommended_caption": "Transmission spectra for the three hypotheses.",
                "limitations": "No JWST noise floor shown.",
            }]),
            "dossiers": [{"filename": "spectrum_comparison.png"}],
        },
    }


def test_section_prompts_include_figure_brief():
    state = _paper_state()
    assert "spectrum_comparison.png" in figure_brief_block(state)
    abstract = str(abstract_prompt(state, 0)[1].content)
    results = str(results_prompt(state)[1].content)
    conclusions = str(conclusions_prompt(state)[1].content)
    refine = str(refine_results_prompt(state)[1].content)
    assert "spectrum_comparison.png" in abstract
    assert "spectrum_comparison.png" in results
    assert "Insert each selected figure" in results
    assert "do not add plots" not in results.lower()
    assert "spectrum_comparison.png" in conclusions
    assert "MAY drop a figure" in refine
    assert "All figures must remain" not in refine
