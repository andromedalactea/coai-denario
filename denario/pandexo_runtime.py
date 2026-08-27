"""Shared-venv PandExo helpers for COAI agents.

PandExo 3.0.0 (pysynphot + pandeia.engine 3.0) is installed in the single
COAI ``.venv``. Official GitHub PandExo is now calendar-versioned 2026.7 and
needs matching Pandeia 2026.7 reference data plus a 4 GiB PSF tree. This app
keeps the 3.0 stack because the bind-mounted data is ``pandeia_data-3.0rc3``.
Do not pip-install a second ``pandexo-env``.

``load_exo_dict()`` ships with documentation strings as values (star type
``"user, phoenix"``, ``ref_wave="1.25 for J..."``, ``exopath="filename_planet"``).
Agents that forget to overwrite those placeholders fail even when data files
are mounted. The import hook sanitizes those placeholders on every
``load_exo_dict`` / ``run_pandexo`` call.
"""

from __future__ import annotations

import copy
import os
from pathlib import Path
from typing import Any

_HOOK_INSTALLED = False
_ASCII_PATCHED = False

_PLACEHOLDER_MARKERS = (
    "filename_",
    " for j",
    " for h",
    " for k",
    "in days",
    "full well",
    "user, phoenix",
    "phoenix or user",
    "angstroms,um",
    "rp^2/r*^2 or",
)


def _patch_astropy_ascii_reader() -> None:
    """Pandeia 3.0 still passes ``Reader=`` to ``astropy.io.ascii.read``.

    Astropy 7 removed that kwarg (use ``format=``). Keep one shared venv by
    translating the old argument instead of pinning a second environment.
    """
    global _ASCII_PATCHED
    if _ASCII_PATCHED:
        return
    try:
        from astropy.io import ascii as astropy_ascii
    except Exception:
        return
    if getattr(astropy_ascii, "_coai_reader_patch", False):
        _ASCII_PATCHED = True
        return
    orig_read = astropy_ascii.read

    def _format_from_reader(reader):  # noqa: ANN001
        if isinstance(reader, str):
            return reader
        name = getattr(reader, "__name__", "") or reader.__class__.__name__
        mapping = {
            "FixedWidth": "fixed_width",
            "FixedWidthNoHeader": "fixed_width_no_header",
            "FixedWidthTwoLine": "fixed_width_two_line",
            "NoHeader": "no_header",
            "Basic": "basic",
            "Csv": "csv",
            "CommentedHeader": "commented_header",
            "Tab": "tab",
            "Rdb": "rdb",
            "Cds": "cds",
            "Daophot": "daophot",
            "SExtractor": "sextractor",
            "Ipac": "ipac",
            "Latex": "latex",
            "AASTex": "aastex",
            "HTML": "html",
            "Ecsv": "ecsv",
            "QDP": "qdp",
            "Mrt": "mrt",
        }
        if name in mapping:
            return mapping[name]
        return name

    def read(table, guess=None, **kwargs):  # noqa: ANN001
        if "Reader" in kwargs and "format" not in kwargs:
            kwargs["format"] = _format_from_reader(kwargs.pop("Reader"))
        else:
            kwargs.pop("Reader", None)
        return orig_read(table, guess=guess, **kwargs)

    astropy_ascii.read = read  # type: ignore[method-assign]
    astropy_ascii._coai_reader_patch = True
    _ASCII_PATCHED = True


def prepare_pandexo_env() -> str:
    """Point ``PYSYN_CDBS`` at the PandExo TRDS tree for this process."""
    _patch_astropy_ascii_reader()
    root = (os.environ.get("PANDEXO_PYSYN_CDBS") or "").strip()
    if not root:
        raise RuntimeError(
            "PANDEXO_PYSYN_CDBS is not set. It must point at the synphot TRDS "
            "tree (grid/, comp/, mtab/) used by PandExo."
        )
    os.environ["PYSYN_CDBS"] = root
    return root


def _is_placeholder(value: Any) -> bool:
    if value is None:
        return True
    if not isinstance(value, str):
        return False
    lowered = value.strip().lower()
    if not lowered:
        return True
    if lowered in {"null", "none", "nan"}:
        return True
    return any(marker in lowered for marker in _PLACEHOLDER_MARKERS)


def _as_float(value: Any, default: float) -> float:
    if isinstance(value, bool):
        return default
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return default
    return default


def check_pandexo_data_files() -> list[str]:
    """Return human-readable errors if agent-visible data paths are incomplete."""
    errors: list[str] = []
    ref = (os.environ.get("pandeia_refdata") or "").strip()
    if not ref:
        errors.append("pandeia_refdata is not set")
    else:
        ref_path = Path(ref)
        if not ref_path.is_dir():
            errors.append(f"pandeia_refdata is not a directory: {ref}")
        elif not (ref_path / "VERSION_PSF").is_file():
            errors.append(f"missing VERSION_PSF under {ref_path}")

    trds = (os.environ.get("PANDEXO_PYSYN_CDBS") or "").strip()
    if not trds:
        errors.append("PANDEXO_PYSYN_CDBS is not set")
    else:
        trds_path = Path(trds)
        if not trds_path.is_dir():
            errors.append(f"PANDEXO_PYSYN_CDBS is not a directory: {trds}")
        else:
            for sub in ("grid", "comp", "mtab"):
                if not (trds_path / sub).is_dir():
                    errors.append(f"missing PandExo TRDS subdir: {trds_path / sub}")
            catalog = trds_path / "grid" / "phoenix" / "catalog.fits"
            if not catalog.is_file():
                errors.append(f"missing PHOENIX catalog: {catalog}")
    return errors


def sanitize_exo_dict(exo: dict[str, Any]) -> dict[str, Any]:
    """Replace PandExo template placeholders with a runnable 3.0 configuration.

    Mutates ``exo`` in place and returns it. Safe to call more than once.
    """
    star = exo.setdefault("star", {})
    planet = exo.setdefault("planet", {})
    observation = exo.setdefault("observation", {})

    star_type = str(star.get("type") or "").strip().lower()
    star_path = star.get("starpath")
    has_star_file = isinstance(star_path, str) and Path(star_path).is_file()
    if star_type == "user" and has_star_file:
        star["type"] = "user"
    elif star_type in {"phoenix", "phx", "phoenix"}:
        star["type"] = "phoenix"
    else:
        star["type"] = "phoenix"

    if star["type"] == "phoenix":
        star["temp"] = _as_float(star.get("temp"), 5500.0)
        star["logg"] = _as_float(star.get("logg"), 4.0)
        star["metal"] = _as_float(star.get("metal"), 0.0)
        star["mag"] = _as_float(star.get("mag"), 8.0)
        star["ref_wave"] = _as_float(star.get("ref_wave"), 1.25)
        if star["logg"] > 5.5:
            print(
                f"[pandexo] warning: PHOENIX grid logg={star['logg']} is out of range; "
                "clamping to 5.0 (use type='user' plus a WD spectrum for logg~8)"
            )
            star["logg"] = 5.0
        if star["logg"] < 0.0:
            star["logg"] = 0.0
        if star["metal"] > 0.5:
            star["metal"] = 0.5
        if star["metal"] < -4.0:
            star["metal"] = -4.0
        if star["temp"] < 2000.0:
            star["temp"] = 2000.0
        if star["temp"] > 12000.0:
            star["temp"] = 12000.0

    if _is_placeholder(star.get("radius")) or star.get("radius") in (None, 0, 0.0):
        star["radius"] = 1.0
    else:
        star["radius"] = _as_float(star.get("radius"), 1.0)
    if _is_placeholder(star.get("r_unit")):
        star["r_unit"] = "R_sun"

    planet_type = str(planet.get("type") or "").strip().lower()
    exo_path = planet.get("exopath")
    has_planet_file = isinstance(exo_path, str) and Path(exo_path).is_file()
    if planet_type == "user" and has_planet_file:
        planet["type"] = "user"
    elif planet_type in {"constant", "const", "flat"}:
        planet["type"] = "constant"
    elif planet_type == "grid":
        planet["type"] = "grid"
    else:
        planet["type"] = "constant"

    if planet["type"] == "constant":
        if _is_placeholder(planet.get("radius")) or planet.get("radius") in (None, 0, 0.0):
            planet["radius"] = 1.0
        else:
            planet["radius"] = _as_float(planet.get("radius"), 1.0)
        if _is_placeholder(planet.get("r_unit")):
            planet["r_unit"] = "R_jup"
        flux_unit = str(planet.get("f_unit") or "")
        if _is_placeholder(flux_unit) or "rp^2" in flux_unit or "rp2" in flux_unit.replace(" ", "").replace("^", ""):
            planet["f_unit"] = "rp^2/r*^2"

    duration = planet.get("transit_duration")
    if _is_placeholder(duration):
        planet["transit_duration"] = 2.0 * 60.0 * 60.0
    else:
        planet["transit_duration"] = _as_float(duration, 2.0 * 60.0 * 60.0)
    if _is_placeholder(planet.get("td_unit")):
        planet["td_unit"] = "s"

    if _is_placeholder(observation.get("sat_level")):
        observation["sat_level"] = 80.0
    else:
        observation["sat_level"] = _as_float(observation.get("sat_level"), 80.0)
    if _is_placeholder(observation.get("sat_unit")):
        observation["sat_unit"] = "%"
    if observation.get("noccultations") in (None, 0, "0") or _is_placeholder(
        observation.get("noccultations")
    ):
        observation["noccultations"] = 1
    if _is_placeholder(observation.get("baseline")):
        observation["baseline"] = 1.0
    else:
        observation["baseline"] = _as_float(observation.get("baseline"), 1.0)
    baseline_unit = str(observation.get("baseline_unit") or "").strip().lower()
    if _is_placeholder(observation.get("baseline_unit")) or baseline_unit not in {
        "frac",
        "total",
        "total_hrs",
    }:
        observation["baseline_unit"] = "frac"
    if _is_placeholder(observation.get("noise_floor")):
        observation["noise_floor"] = 0.0
    return exo


def ready_exo_dict(**overrides: Any) -> dict[str, Any]:
    """Return a dict that the installed PandExo 3.0 ``run_pandexo`` can execute."""
    prepare_pandexo_env()
    import pandexo.engine.justdoit as jdi

    exo = copy.deepcopy(jdi.load_exo_dict())
    # Bypass the hook's already-sanitized result if present; still fill official keys.
    sanitize_exo_dict(exo)
    star_over = overrides.pop("star", None)
    planet_over = overrides.pop("planet", None)
    obs_over = overrides.pop("observation", None)
    if isinstance(star_over, dict):
        exo["star"].update(star_over)
    if isinstance(planet_over, dict):
        exo["planet"].update(planet_over)
    if isinstance(obs_over, dict):
        exo["observation"].update(obs_over)
    for key, value in overrides.items():
        if key in exo and isinstance(exo[key], dict) and isinstance(value, dict):
            exo[key].update(value)
        else:
            exo[key] = value
    return sanitize_exo_dict(exo)


def smoke_pandexo_spectrum() -> dict[str, Any]:
    """Build a stellar+planet scene without running the slow Pandeia ETC."""
    prepare_pandexo_env()
    from pandexo.engine import create_input as create

    exo = ready_exo_dict()
    star_spec = create.outTrans(exo["star"])
    both = create.bothTrans(star_spec, exo["planet"], star=exo["star"])
    wave = both.get("wave")
    if wave is None or len(wave) < 10:
        raise RuntimeError("PandExo bothTrans returned an empty wavelength grid")
    return both


def smoke_pandexo_run(instrument: str = "MIRI LRS") -> dict[str, Any]:
    """Full ``run_pandexo`` using the shared venv and mounted reference data."""
    prepare_pandexo_env()
    import pandexo.engine.justdoit as jdi

    exo = ready_exo_dict()
    result = jdi.run_pandexo(exo, [instrument], save_file=False, verbose=True)
    if not isinstance(result, dict):
        raise RuntimeError(f"run_pandexo returned {type(result)!r}, expected dict")
    return result


def preflight(*, full_run: bool | None = None) -> None:
    """Raise ``RuntimeError`` if PandExo cannot run in this process."""
    errors = check_pandexo_data_files()
    if errors:
        raise RuntimeError("PandExo data preflight failed:\n- " + "\n- ".join(errors))
    prepare_pandexo_env()
    try:
        import pandexo.engine.justdoit as jdi
        import pandeia.engine  # noqa: F401
        import pysynphot  # noqa: F401
    except Exception as exc:
        raise RuntimeError(f"PandExo import preflight failed: {exc}") from exc
    try:
        mode = jdi.load_mode_dict("MIRI LRS")
        assert mode["configuration"]["instrument"]["instrument"].lower() == "miri"
    except Exception as exc:
        raise RuntimeError(f"PandExo load_mode_dict('MIRI LRS') failed: {exc}") from exc
    try:
        smoke_pandexo_spectrum()
    except Exception as exc:
        raise RuntimeError(f"PandExo stellar/planet scene preflight failed: {exc}") from exc
    if full_run is None:
        full_run = os.environ.get("PANDEXO_FULL_SMOKE", "").strip() in {"1", "true", "yes"}
    if full_run:
        try:
            smoke_pandexo_run()
        except Exception as exc:
            raise RuntimeError(f"PandExo run_pandexo smoke failed: {exc}") from exc


def install_import_hook() -> None:
    """Wrap ``load_exo_dict`` / ``run_pandexo`` after the real module is imported."""
    global _HOOK_INSTALLED
    if _HOOK_INSTALLED:
        return
    import sys
    from importlib.machinery import PathFinder

    class _PandexoJustdoitHook:
        def find_spec(self, fullname, path, target=None):  # noqa: ANN001
            if fullname != "pandexo.engine.justdoit":
                return None
            spec = PathFinder.find_spec(fullname, path, target)
            if spec is None or spec.loader is None:
                return spec
            orig_exec = spec.loader.exec_module

            def exec_module(module):  # noqa: ANN001
                orig_exec(module)
                _patch_justdoit(module)

            spec.loader.exec_module = exec_module  # type: ignore[method-assign]
            return spec

    # If already imported (tests, interactive), patch immediately.
    existing = sys.modules.get("pandexo.engine.justdoit")
    if existing is not None:
        _patch_justdoit(existing)
    else:
        sys.meta_path.insert(0, _PandexoJustdoitHook())
    try:
        from denario.cobrapy_runtime import install_import_hook as _install_cobra_hook

        _install_cobra_hook()
    except Exception:
        pass
    _HOOK_INSTALLED = True


def _patch_justdoit(module: Any) -> None:
    _patch_astropy_ascii_reader()
    if getattr(module, "_coai_sanitizer", False):
        return
    orig_load = module.load_exo_dict
    orig_run = module.run_pandexo

    def load_exo_dict(*args: Any, **kwargs: Any) -> dict[str, Any]:
        return sanitize_exo_dict(orig_load(*args, **kwargs))

    def run_pandexo(exo, inst, *args: Any, **kwargs: Any):  # noqa: ANN001
        old = os.environ.get("PYSYN_CDBS")
        trds = (os.environ.get("PANDEXO_PYSYN_CDBS") or "").strip()
        if trds:
            os.environ["PYSYN_CDBS"] = trds
        try:
            if isinstance(exo, dict):
                exo = sanitize_exo_dict(exo)
            return orig_run(exo, inst, *args, **kwargs)
        finally:
            if old is None:
                if "PYSYN_CDBS" in os.environ and os.environ.get("PYSYN_CDBS") == trds:
                    # Keep the PandExo tree; POSEIDON agents reset this themselves.
                    pass
            else:
                os.environ["PYSYN_CDBS"] = old

    module.load_exo_dict = load_exo_dict
    module.run_pandexo = run_pandexo
    module._coai_sanitizer = True


_SITEHOOK_SOURCE = '''"""Lightweight framework hooks. Do not import denario at interpreter start."""
import sys
from importlib.machinery import PathFinder

class _CoaiFrameworkFinder:
    def find_spec(self, fullname, path, target=None):
        if fullname not in ("pandexo.engine.justdoit", "cobra"):
            return None
        spec = PathFinder.find_spec(fullname, path, target)
        if spec is None or spec.loader is None:
            return spec
        orig_exec = spec.loader.exec_module

        def exec_module(module, _name=fullname):
            orig_exec(module)
            try:
                if _name == "pandexo.engine.justdoit":
                    from denario.pandexo_runtime import _patch_justdoit
                    _patch_justdoit(module)
                elif _name == "cobra":
                    from denario.cobrapy_runtime import install_cobra_test_compat
                    install_cobra_test_compat(module)
            except Exception:
                pass

        spec.loader.exec_module = exec_module
        return spec

sys.meta_path.insert(0, _CoaiFrameworkFinder())
'''


def install_site_pth() -> Path | None:
    """Install a site-packages hook that does not import denario until PandExo is imported."""
    try:
        import sysconfig

        site = Path(sysconfig.get_path("purelib"))
        hook_py = site / "_coai_pandexo_hook.py"
        hook_pth = site / "_coai_pandexo_hook.pth"
        if not hook_py.exists() or hook_py.read_text(encoding="utf-8") != _SITEHOOK_SOURCE:
            hook_py.write_text(_SITEHOOK_SOURCE, encoding="utf-8")
        pth_text = "import _coai_pandexo_hook\n"
        if not hook_pth.exists() or hook_pth.read_text(encoding="utf-8") != pth_text:
            hook_pth.write_text(pth_text, encoding="utf-8")
        return hook_pth
    except Exception:
        return None



def describe_install() -> dict[str, Any]:
    info: dict[str, Any] = {
        "pandeia_refdata": os.environ.get("pandeia_refdata"),
        "PANDEXO_PYSYN_CDBS": os.environ.get("PANDEXO_PYSYN_CDBS"),
        "PYSYN_CDBS": os.environ.get("PYSYN_CDBS"),
        "data_errors": check_pandexo_data_files(),
    }
    try:
        import importlib.metadata as metadata

        info["pandexo.engine"] = metadata.version("pandexo.engine")
    except Exception as exc:
        info["pandexo.engine"] = f"unavailable ({exc})"
    try:
        import importlib.metadata as metadata

        info["pandeia.engine"] = metadata.version("pandeia.engine")
    except Exception as exc:
        info["pandeia.engine"] = f"unavailable ({exc})"
    try:
        import pandexo.engine.justdoit as jdi

        info["load_exo_dict"] = hasattr(jdi, "load_exo_dict")
        info["run_pandexo"] = hasattr(jdi, "run_pandexo")
        info["hooked"] = bool(getattr(jdi, "_coai_sanitizer", False))
    except Exception as exc:
        info["import_error"] = str(exc)
    return info


def main(argv: list[str] | None = None) -> int:
    import argparse
    import json

    parser = argparse.ArgumentParser(description="Check PandExo in the shared COAI venv")
    parser.add_argument("--full", action="store_true", help="Also run_pandexo(['MIRI LRS'])")
    args = parser.parse_args(argv)
    install_import_hook()
    print(json.dumps(describe_install(), indent=2, default=str))
    try:
        preflight(full_run=args.full)
    except Exception as exc:
        print(f"PREFLIGHT FAILED: {exc}")
        return 1
    print("PREFLIGHT OK")
    if args.full:
        print("FULL run_pandexo SMOKE OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
