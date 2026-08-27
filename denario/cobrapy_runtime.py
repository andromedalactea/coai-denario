"""COBRApy helpers for the shared COAI venv.

COBRApy 0.29+ removed ``cobra.test.create_test_model``. Installed version is
0.32.1; the working call is ``cobra.io.load_model("textbook")``. Old tutorials
and agent plans still use ``cobra.test``, which made validation print
``cobrapy : FAILED`` even though the package is installed and FBA works.

This module restores a tiny ``cobra.test.create_test_model`` shim and exposes
``load_textbook_model()`` for new agent code.
"""

from __future__ import annotations

import sys
import types
from typing import Any

_HOOK_INSTALLED = False

_MODEL_ALIASES = {
    "textbook": "textbook",
    "ecoli": "textbook",
    "e_coli": "textbook",
    "e_coli_core": "e_coli_core",
    "salmonella": "textbook",
}


def load_textbook_model(name: str = "textbook"):
    """Load a BiGG test model through the current COBRApy API."""
    from cobra.io import load_model

    key = _MODEL_ALIASES.get(str(name or "textbook").strip().lower(), "textbook")
    return load_model(key)


def install_cobra_test_compat(cobra_module: Any | None = None) -> None:
    """Put ``cobra.test.create_test_model`` back for 0.32-era installs."""
    import cobra as cobra_mod

    module = cobra_module or cobra_mod
    existing = getattr(module, "test", None)
    if existing is not None and hasattr(existing, "create_test_model"):
        return

    def create_test_model(model_name: str = "textbook"):
        return load_textbook_model(model_name)

    test_mod = types.ModuleType("cobra.test")
    test_mod.create_test_model = create_test_model
    test_mod.__package__ = "cobra"
    module.test = test_mod
    sys.modules["cobra.test"] = test_mod


def install_import_hook() -> None:
    """Patch ``cobra`` after it is imported so ``cobra.test`` exists."""
    global _HOOK_INSTALLED
    if _HOOK_INSTALLED:
        return
    from importlib.machinery import PathFinder

    class _CobraHook:
        def find_spec(self, fullname, path, target=None):  # noqa: ANN001
            if fullname != "cobra":
                return None
            spec = PathFinder.find_spec(fullname, path, target)
            if spec is None or spec.loader is None:
                return spec
            orig_exec = spec.loader.exec_module

            def exec_module(module):  # noqa: ANN001
                orig_exec(module)
                install_cobra_test_compat(module)

            spec.loader.exec_module = exec_module  # type: ignore[method-assign]
            return spec

    existing = sys.modules.get("cobra")
    if existing is not None:
        install_cobra_test_compat(existing)
    else:
        sys.meta_path.insert(0, _CobraHook())
    _HOOK_INSTALLED = True


def smoke_cobrapy() -> float:
    """Import cobra, load textbook, run FBA. Returns the objective value."""
    install_import_hook()
    install_cobra_test_compat()
    import cobra

    model = cobra.test.create_test_model("textbook")
    solution = model.optimize()
    if solution.status != "optimal" or solution.objective_value is None:
        raise RuntimeError(f"COBRApy FBA did not solve optimally: {solution.status}")
    return float(solution.objective_value)
