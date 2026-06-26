from .denario import Denario, Research, Journal, LLM, models, KeyManager
from .config import REPO_DIR


def available_skills() -> list[dict]:
    """List skills that can be attached to the agents (see ``Denario.available_skills``)."""
    return Denario.available_skills()


__all__ = ['Denario', 'Research', 'Journal', 'REPO_DIR', 'LLM', "models", "KeyManager", "available_skills"]

from importlib.metadata import version, PackageNotFoundError

try:
    __version__ = version("denario")
except PackageNotFoundError:
    # fallback for editable installs, local runs, etc.
    __version__ = "0.0.0"
