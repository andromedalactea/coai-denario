from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


class CatalogError(Exception):
    """Base catalog error."""


class UnknownFrameworkError(CatalogError):
    """Unknown framework key."""


class FrameworkNotConfiguredError(CatalogError):
    """Framework declared but docs not configured yet."""


class DocumentNotFoundError(CatalogError):
    """Requested document was not found."""


@dataclass(frozen=True)
class FrameworkConfig:
    key: str
    docs_dir: Path
    enabled: bool = True
    description: str = ""
    summary_document_ids: tuple[str, ...] = ()


_BASE_DIR = Path(__file__).resolve().parent
DOCS_ROOT = _BASE_DIR / "docs"

FRAMEWORKS: dict[str, FrameworkConfig] = {
    "poseidon": FrameworkConfig(
        key="poseidon",
        docs_dir=DOCS_ROOT / "poseidon",
        enabled=True,
        description="Exoplanet atmosphere modeling and retrieval framework.",
        summary_document_ids=(
            "POSEIDON_FORWARD_TUTORIALS_SUMMARIES.md",
            "poseidon_coai_runtime.md",
        ),
    ),
    "pandexo": FrameworkConfig(
        key="pandexo",
        docs_dir=DOCS_ROOT / "pandexo",
        enabled=True,
        description="JWST/HST observational simulation workflows and noise modeling.",
        summary_document_ids=(
            "PANDEXO_TUTORIALS_SUMMARIES.md",
            "pandexo_coai_runtime.md",
        ),
    ),
    "vulcan": FrameworkConfig(
        key="vulcan",
        docs_dir=DOCS_ROOT / "vulcan",
        enabled=True,
        description="Photochemistry and atmospheric kinetics simulation framework.",
        summary_document_ids=("VULCAN_TUTORIALS_SUMMARIES.md",),
    ),
    "photochem": FrameworkConfig(
        key="photochem",
        docs_dir=DOCS_ROOT / "photochem",
        enabled=True,
        description=(
            "1-D photochemistry and climate library "
            "(EvoAtmosphere, AdiabatClimate) for planetary atmospheres."
        ),
        summary_document_ids=("PHOTOCHEM_TUTORIALS_SUMMARIES.md",),
    ),
}


def framework_keys() -> list[str]:
    return sorted(FRAMEWORKS.keys())


def get_framework(framework: str) -> FrameworkConfig:
    key = framework.lower().strip()
    cfg = FRAMEWORKS.get(key)
    if cfg is None:
        raise UnknownFrameworkError(
            f"Unknown framework '{framework}'. Allowed: {', '.join(framework_keys())}"
        )
    if not cfg.enabled:
        raise FrameworkNotConfiguredError(
            f"Framework '{framework}' is declared but not configured yet."
        )
    return cfg


def list_document_ids(framework: str) -> list[str]:
    cfg = get_framework(framework)
    if not cfg.docs_dir.exists():
        return []
    return sorted(path.name for path in cfg.docs_dir.glob("*.md"))


def list_document_metadata(framework: str) -> dict:
    """Return lightweight framework metadata for discovery-first workflows."""
    cfg = get_framework(framework)
    return {
        "key": cfg.key,
        "configured": cfg.enabled and cfg.docs_dir.exists(),
        "description": cfg.description,
        "summary_document_ids": list(cfg.summary_document_ids),
        "document_ids": list_document_ids(framework),
    }


def framework_manifest() -> dict[str, dict]:
    """Return metadata for all configured frameworks."""
    manifest: dict[str, dict] = {}
    for key in framework_keys():
        try:
            manifest[key] = list_document_metadata(key)
        except CatalogError:
            manifest[key] = {
                "key": key,
                "configured": False,
                "description": "",
                "summary_document_ids": [],
                "document_ids": [],
            }
    return manifest


def _normalize_document_id(document_id: str) -> str:
    """Return a concrete ``*.md`` filename on disk.

    Accepts ids with or without the ``.md`` suffix; extension matching is
    case-insensitive. The resolved filename always uses a lowercase ``.md``
    suffix so lookups work on case-sensitive filesystems.
    """
    doc_id = document_id.strip()
    if not doc_id:
        raise DocumentNotFoundError("document_id must be a non-empty string.")
    if "/" in doc_id or "\\" in doc_id:
        raise DocumentNotFoundError(
            "document_id must be a filename only (no directory separators)."
        )
    path_obj = Path(doc_id)
    if path_obj.suffix.lower() == ".md":
        return f"{path_obj.stem}.md"
    return f"{doc_id}.md"


def resolve_document_path(framework: str, document_id: str) -> Path:
    cfg = get_framework(framework)
    doc_id = _normalize_document_id(document_id)
    candidate = (cfg.docs_dir / doc_id).resolve()
    docs_dir_resolved = cfg.docs_dir.resolve()
    if not str(candidate).startswith(str(docs_dir_resolved)):
        raise DocumentNotFoundError("Refusing to resolve path outside docs directory.")
    if not candidate.exists() or not candidate.is_file():
        raise DocumentNotFoundError(
            f"Document '{doc_id}' not found for framework '{framework}'."
        )
    return candidate


def read_document(framework: str, document_id: str) -> tuple[str, Path]:
    path = resolve_document_path(framework, document_id)
    return path.read_text(encoding="utf-8"), path

