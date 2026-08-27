"""Unit tests for PandExo placeholder sanitizing (no Pandeia run required)."""

from denario.pandexo_runtime import sanitize_exo_dict


def test_default_template_becomes_phoenix_constant():
    exo = {
        "star": {
            "type": "user, phoenix",
            "starpath": "filename_star",
            "ref_wave": "1.25 for J, 1.60 for H, 2.22 for K",
            "temp": "Kelvin",
            "metal": "log[Fe/H]",
            "logg": "log g cgs",
            "mag": "stellar magnitude (hst only allows H mag inputs)",
            "radius": None,
            "r_unit": None,
        },
        "planet": {
            "type": "user",
            "exopath": "filename_planet",
            "f_unit": "rp^2/r*^2 or fp/r*",
            "transit_duration": "in days",
            "td_unit": None,
            "radius": None,
            "r_unit": None,
        },
        "observation": {
            "sat_level": None,
            "sat_unit": "% full well or e",
            "noccultations": 1,
            "R": None,
            "baseline": 1,
            "baseline_unit": "frac",
            "noise_floor": 0.0,
        },
    }
    out = sanitize_exo_dict(exo)
    assert out["star"]["type"] == "phoenix"
    assert out["star"]["ref_wave"] == 1.25
    assert out["star"]["temp"] == 5500.0
    assert out["planet"]["type"] == "constant"
    assert out["planet"]["f_unit"] == "rp^2/r*^2"
    assert out["planet"]["td_unit"] == "s"
    assert out["planet"]["transit_duration"] == 7200.0
    assert out["observation"]["sat_unit"] == "%"
    assert out["observation"]["baseline_unit"] == "frac"


def test_user_file_types_are_kept(tmp_path):
    star = tmp_path / "star.txt"
    planet = tmp_path / "planet.txt"
    star.write_text("1 1\n")
    planet.write_text("1 0.01\n")
    exo = {
        "star": {"type": "user", "starpath": str(star), "temp": 5000, "logg": 4.5, "metal": 0, "mag": 8, "ref_wave": 2.22, "radius": 1, "r_unit": "R_sun"},
        "planet": {"type": "user", "exopath": str(planet), "transit_duration": 3600, "td_unit": "s", "f_unit": "rp^2/r*^2"},
        "observation": {"sat_level": 80, "sat_unit": "%", "noccultations": 1, "baseline": 1, "baseline_unit": "frac", "noise_floor": 0},
    }
    out = sanitize_exo_dict(exo)
    assert out["star"]["type"] == "user"
    assert out["planet"]["type"] == "user"


def test_white_dwarf_logg_is_clamped_for_phoenix():
    exo = {
        "star": {"type": "phoenix", "temp": 5000, "logg": 8.0, "metal": 0.0, "mag": 20, "ref_wave": 2.22, "radius": 0.01, "r_unit": "R_sun"},
        "planet": {"type": "constant", "radius": 1, "r_unit": "R_earth", "f_unit": "rp^2/r*^2", "transit_duration": 5400, "td_unit": "s"},
        "observation": {"sat_level": 80, "sat_unit": "%", "noccultations": 1, "baseline": 1, "baseline_unit": "frac", "noise_floor": 0},
    }
    out = sanitize_exo_dict(exo)
    assert out["star"]["type"] == "phoenix"
    assert out["star"]["logg"] == 5.0
