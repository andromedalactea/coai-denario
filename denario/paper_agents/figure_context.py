"""Figure dossiers and paper-side figure brief helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..config import FIGURE_DOSSIERS_FILE, INPUT_FILES, MAX_PAPER_FIGURES, PLOTS_FOLDER

try:
    from cmbagent.functions.figure_review import (
        curate_paper_figures,
        load_figure_dossiers,
        parse_review,
    )
except ImportError:  # pragma: no cover
    from cmbagent.cmbagent.functions.figure_review import (  # type: ignore
        curate_paper_figures,
        load_figure_dossiers,
        parse_review,
    )


_PLOT_EXTS = {".png", ".jpg", ".jpeg", ".pdf", ".svg", ".gif"}


def list_plot_files(plots_dir: Path) -> list[Path]:
    if not plots_dir.is_dir():
        return []
    return sorted(
        p for p in plots_dir.iterdir()
        if p.is_file()
        and p.suffix.lower() in _PLOT_EXTS
        and p.name != FIGURE_DOSSIERS_FILE
    )


def plots_dir_from_state(state) -> Path:
    return Path(
        f"{state['files']['Folder']}/{INPUT_FILES}/{state['files'].get('Plots', PLOTS_FOLDER)}"
    )


def load_project_dossiers(state) -> list[dict[str, Any]]:
    plots_dir = plots_dir_from_state(state)
    disk = load_figure_dossiers(plots_dir / FIGURE_DOSSIERS_FILE)
    existing = (state.get("figures") or {}).get("dossiers") or []
    if isinstance(existing, list) and existing:
        by_name = {item.get("filename"): item for item in existing if isinstance(item, dict)}
        for item in disk:
            name = item.get("filename")
            if name and name not in by_name:
                by_name[name] = item
        return list(by_name.values()) or disk
    return disk


def dossier_is_thin(dossier: dict[str, Any]) -> bool:
    description = str(dossier.get("visual_description") or "").strip()
    caption = str(dossier.get("recommended_caption") or dossier.get("caption") or "").strip()
    takeaways = dossier.get("quantitative_takeaways") or []
    return len(description) < 80 or len(caption) < 40 or not takeaways


def format_figure_brief(dossiers: list[dict[str, Any]] | None) -> str:
    if not dossiers:
        return (
            "No preprint-quality figures were selected for this paper. "
            "Do not invent plots. Write from the numerical results only, "
            "and say honestly if a key graphic is missing."
        )
    lines = [
        "Selected figures for this paper (argue from these; do not invent extra plots):"
    ]
    for index, item in enumerate(dossiers, 1):
        name = item.get("filename") or f"figure_{index}"
        takeaways = item.get("quantitative_takeaways") or []
        if isinstance(takeaways, list):
            takeaway_text = "; ".join(str(t) for t in takeaways if str(t).strip())
        else:
            takeaway_text = str(takeaways)
        lines.extend([
            f"",
            f"### Figure {index}: `{name}` (label fig:{Path(name).stem})",
            f"- Purpose: {item.get('scientific_purpose') or ''}",
            f"- What is visible: {item.get('visual_description') or ''}",
            f"- Quantitative takeaways: {takeaway_text}",
            f"- Recommended caption: {item.get('recommended_caption') or item.get('caption') or ''}",
            f"- Limitations: {item.get('limitations') or ''}",
            f"- Include path: ../input_files/plots/{name}",
        ])
    return "\n".join(lines)


def figure_brief_block(state) -> str:
    brief = str((state.get("figures") or {}).get("brief") or "").strip()
    if not brief:
        return ""
    return (
        "\n\nFigure brief (ground relevant claims in these plots; "
        "do not invent figures that are not listed):\n"
        f"{brief}\n"
    )


def latex_figure_block(filename: str, caption: str, width: str = "0.48") -> str:
    stem = Path(filename).stem
    caption = (caption or "").replace("\n", " ").strip()
    return (
        "\\begin{figure}[htb]\n"
        "\\centering\n"
        f"\\includegraphics[width={width}\\textwidth]{{../input_files/plots/{filename}}}\n"
        f"\\caption{{{caption}}}\n"
        f"\\label{{fig:{stem}}}\n"
        "\\end{figure}\n"
    )


def curate_state_figures(
    state,
    extra: list[dict[str, Any]] | None = None,
    max_figures: int = MAX_PAPER_FIGURES,
) -> list[dict[str, Any]]:
    dossiers = list(load_project_dossiers(state))
    if extra:
        by_name = {item.get("filename"): item for item in dossiers if item.get("filename")}
        for item in extra:
            name = item.get("filename")
            if name:
                by_name[name] = {**by_name.get(name, {}), **item}
        dossiers = list(by_name.values())
    plots_dir = plots_dir_from_state(state)
    files = {p.name: p for p in list_plot_files(plots_dir)}
    curated = [
        item for item in curate_paper_figures(dossiers, max_figures=max_figures)
        if item.get("filename") in files
    ]
    if curated:
        return curated
    fallback = []
    for name in list(files)[:max_figures]:
        match = next((item for item in dossiers if item.get("filename") == name), None)
        fallback.append(match or {
            "filename": name,
            "path": str(files[name]),
            "verdict": "ACCEPTABLE",
            "preprint_ready": True,
            "scientific_priority": 2,
        })
    return fallback


def apply_paper_review(
    filename: str,
    parsed: dict[str, Any] | str,
    previous: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Normalize a paper-time vision JSON into a dossier row."""
    text = json.dumps(parsed) if isinstance(parsed, dict) else str(parsed)
    review = parse_review(text)
    base = dict(previous or {})
    base.update(review)
    base["filename"] = filename
    if review.get("verdict") != "ACCEPTABLE":
        base["preprint_ready"] = False
    return base


def empty_figures_state() -> dict[str, Any]:
    return {"brief": "", "dossiers": []}
