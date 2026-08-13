#!/usr/bin/env python3
"""Smoke tests that Photochem works inside the shared COAI Python venv (no conda).

Run:
  source /home/andromedalactea/universityDevelops/thesis/coai/scripts/activate_coai.sh
  python /path/to/test_photochem.py

Exit code 0 means Photochem is usable by COAI agents in this environment.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path


def _section(title: str) -> None:
    print(f"\n=== {title} ===")


def test_imports() -> None:
    _section("imports")
    import photochem
    import photochem_clima_data
    from photochem_clima_data import DATA_DIR
    from photochem import EvoAtmosphere
    from photochem.clima import AdiabatClimate
    from photochem.equilibrate import ChemEquiAnalysis

    print(f"photochem version: {photochem.__version__}")
    print(f"DATA_DIR: {DATA_DIR}")
    assert os.path.isdir(DATA_DIR), "photochem_clima_data DATA_DIR missing"
    assert os.path.isfile(photochem.zahnle_earth), "zahnle_earth.yaml missing"
    assert EvoAtmosphere is not None
    assert AdiabatClimate is not None
    assert ChemEquiAnalysis is not None
    print("OK")


def test_evo_atmosphere_modern_earth() -> None:
    _section("EvoAtmosphere ModernEarth init")
    import photochem
    from photochem import EvoAtmosphere

    # Prefer local clone examples; fall back to any known layout.
    candidates = [
        Path(__file__).resolve().parent / "photochem" / "examples" / "ModernEarth",
        Path("/home/andromedalactea/universityDevelops/thesis/coai-open-coscientist/develop-eggs/test_denario_research/external/photochem/examples/ModernEarth"),
        Path("/home/andromedalactea/universityDevelops/thesis/coai/photochem-src/examples/ModernEarth"),
    ]
    example_dir = next((p for p in candidates if p.is_dir()), None)
    assert example_dir is not None, "ModernEarth example directory not found"

    settings = example_dir / "settings.yaml"
    sun = example_dir / "Sun_now.txt"
    atmosphere = example_dir / "atmosphere.txt"
    for path in (settings, sun, atmosphere):
        assert path.is_file(), f"missing example file: {path}"

    pc = EvoAtmosphere(
        photochem.zahnle_earth,
        str(settings),
        str(sun),
        str(atmosphere),
    )
    print(f"nq={pc.dat.nq} nz={pc.var.nz} species0={pc.dat.species_names[0]}")
    assert pc.dat.nq > 0
    assert pc.var.nz > 0

    # Light API exercise (no full steady-state solve — that can take minutes).
    pc.prep_atmosphere(pc.wrk.usol)
    fluxes = pc.gas_fluxes()
    print(f"gas_fluxes keys/type: {type(fluxes)}")
    print("OK")


def test_adiabat_climate() -> None:
    _section("AdiabatClimate surface temperature")
    import numpy as np
    from astropy import constants
    from photochem.utils import stars
    from photochem.utils import species_file_for_climate, settings_file_for_climate
    from photochem.clima import AdiabatClimate

    with tempfile.TemporaryDirectory(prefix="photochem_climate_") as tmp:
        tmp_path = Path(tmp)
        species = tmp_path / "species.yaml"
        settings = tmp_path / "settings.yaml"
        star = tmp_path / "star.txt"

        species_file_for_climate(
            filename=str(species),
            species=["H2O", "N2", "CO2"],
            condensates=["H2O", "CO2"],
        )
        settings_file_for_climate(
            filename=str(settings),
            planet_mass=float(constants.M_earth.cgs.value),
            planet_radius=float(constants.R_earth.cgs.value),
            surface_albedo=0.2,
        )
        wv = np.logspace(np.log10(0.1), np.log10(100), 1000) * 1e3
        flux = stars.blackbody(5700.0, wv) * np.pi
        stars.save_photochem_spectrum(
            wv=wv,
            F=flux,
            outputfile=str(star),
            stellar_flux=1360.0,
            scale_to_planet=True,
        )

        climate = AdiabatClimate(
            species_file=str(species),
            settings_file=str(settings),
            flux_file=str(star),
        )
        p_i = np.ones(len(climate.species_names)) * 1.0e-15
        p_i[climate.species_names.index("N2")] = 1.0
        p_i[climate.species_names.index("H2O")] = 270.0
        p_i[climate.species_names.index("CO2")] = 400.0e-6
        p_i *= 1e6
        climate.T_trop = 200
        climate.solve_for_T_trop = True
        t_surf = climate.surface_temperature(p_i, T_guess=290.0)
        print(f"Surface Temperature = {t_surf:.0f} K")
        assert np.isfinite(t_surf)
        assert 150.0 < t_surf < 500.0
    print("OK")


def test_matplotlib_available() -> None:
    _section("matplotlib (agent plotting)")
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    fig, ax = plt.subplots()
    ax.plot(np.linspace(0, 1, 10), np.linspace(0, 1, 10))
    out = Path(tempfile.gettempdir()) / "photochem_matplotlib_smoke.png"
    fig.savefig(out)
    plt.close(fig)
    assert out.is_file() and out.stat().st_size > 0
    print(f"wrote {out}")
    print("OK")


def main() -> int:
    print("Photochem COAI venv smoke test")
    print(f"python: {sys.executable}")
    print(f"LD_LIBRARY_PATH: {os.environ.get('LD_LIBRARY_PATH', '<unset>')}")

    try:
        test_imports()
        test_evo_atmosphere_modern_earth()
        test_adiabat_climate()
        test_matplotlib_available()
    except Exception as exc:  # noqa: BLE001 - report clearly for AI installers
        print(f"\nFAILED: {exc}", file=sys.stderr)
        return 1

    _section("RESULT")
    print("ALL PHOTOCHEM TESTS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
