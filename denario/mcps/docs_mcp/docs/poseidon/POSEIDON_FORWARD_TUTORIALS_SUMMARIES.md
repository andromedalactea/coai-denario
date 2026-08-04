# POSEIDON forward tutorials — AI routing summaries

Use this file as **cheap context** to decide whether to open a full split tutorial (notebook-derived Markdown). Each section summarizes the introduction and the highest-signal technical context. Full files live in the same directory and include all input cells (`create_*`, `define_model`, `make_atmosphere`, `read_opacities`, `compute_spectrum`, etc.).

**Import (COAI):** package name is case-sensitive `POSEIDON` — use `from POSEIDON.core import ...`. Do not treat `No module named 'poseidon'` (lowercase) as missing install; see [poseidon_coai_runtime.md](poseidon_coai_runtime.md).

**Convention:** Open the linked `*.md` when your task touches that workflow, API surface, or physics regime.

**Index of split files:** [00_INDEX.md](00_INDEX.md)

## How to call the MCP tool

Use tool `read_framework_documentation` with either:

- **Single mode**

```json
{
  "framework": "poseidon",
  "document_id": "transmission_clouds.md"
}
```

- **Batch mode (one tool call, multiple docs and frameworks)**

```json
{
  "requests": [
    {"framework": "poseidon", "document_id": "transmission_basic.md"},
    {"framework": "poseidon", "document_id": "emission_basic.md"},
    {"framework": "pandexo", "document_id": "some_doc.md"}
  ]
}
```

For this POSEIDON summary file, the `document_id` is the markdown filename shown in each section heading link.

---

## 1. [Generating Transmission Spectra](transmission_basic.md)

**document_id:** `transmission_basic.md`

**What it covers:** End-to-end **baseline transmission** forward modelling: `create_star`, `create_planet`, `define_model` (bulk + trace species, isothermal cloud-free example), building a 1D atmosphere (`make_atmosphere`), `read_opacities`, and `compute_spectrum`. Uses HAT-P-26b-style parameters; explains preferring \(g_p\) or \(\log g\) over mass when possible.

**Read the full tutorial if you need:** Exact argument patterns for `define_model` / `make_atmosphere`, pressure-grid conventions, opacity loading options, or the full worked spectrum pipeline for a hot Jupiter.

**Key concepts:** Transmission geometry; model vs atmosphere objects; opacity database dependency.

---

## 2. [Clouds In Transmission Spectra](transmission_clouds.md)

**document_id:** `transmission_clouds.md`

**What it covers:** **Aerosols in transit**: why clouds matter (slant path, extinction vs absorption), parametric **deck + haze** prescription, and **Mie** aerosols (v1.2+). WASP-17b case study; wavelength grids with `wl_grid_constant_R`. Strong note on **updated aerosol HDF5 (Zenodo, v1.3.1+)** vs older v1.2 files.

**Read the full tutorial if you need:** Cloud model strings, Mie species setup, overlapping layers, optical depth parameterization, or long worked examples for cloudy transit spectra.

**Key concepts:** Extinction in transmission; deck/haze vs Mie; aerosol database version warnings.

---

## 3. [Chemical Equilibrium Transmission Spectra](transmission_equilibrium.md)

**document_id:** `transmission_equilibrium.md`

**What it covers:** **Gas-phase equilibrium chemistry** via `X_profile='chem_eq'` in `define_model`. Explains equilibrium vs disequilibrium; WASP-62b example; `param_species=['all']` vs a **subset** of species from the equilibrium grid; loading/using the chemistry grid.

**Read the full tutorial if you need:** Which species lists POSEIDON exposes for full vs subset equilibrium, grid loading calls, or comparing full vs reduced chemistry runs.

**Key concepts:** `chem_eq`; FastChem-related grid interaction with opacity-supported species.

---

## 4. [Transmission Spectra for Terrestrial Planets](transmission_terrestrial.md)

**document_id:** `transmission_terrestrial.md`

**What it covers:** **Rocky / Earth-like** transmission using **external P–T and composition files** (`PT_profile='file_read'`, `X_profile='file_read'`), TRAPPIST-1e **Modern Earth** vs **Archean** models (Lin et al. 2021), `R_E`/`M_E` units, bulk `N2` + trace gases. **v1.4 note:** surface pressure moved to `surface_params` in `make_atmosphere()`.

**Read the full tutorial if you need:** File formats, paths under `POSEIDON/reference_data/models/`, `surface=True` workflows, or terrestrial-specific `define_model` flags.

**Key concepts:** File-driven atmospheres; rocky planets vs giants.

---

## 5. [Multidimensional Transmission Spectra with TRIDENT](transmission_2D.md)

**document_id:** `transmission_2D.md`

**What it covers:** **2D transmission** with **TRIDENT**: day–night (`TwoD_type='D-N'`) vs evening–morning (`'E-M'`) terminators; `PT_dim`, `X_dim`, `species_DN_gradient`; WASP-121b ultra-hot Jupiter and warm Neptune-style examples. Parameter counting for 2D P–T and abundance gradients.

**Read the full tutorial if you need:** Exact `define_model` kwargs for 2D, how free parameters map to physics, or 2D atmosphere construction and spectrum calls.

**Key concepts:** Asymmetric terminators; 2D chemistry vs 2D thermal structure.

---

## 6. [Transmission Spectra Model Visuals](transmission_contributions.md)

**document_id:** `transmission_contributions.md`

**What it covers:** **Spectral decomposition** and **pressure contribution** diagnostics for **transmission** (HD 189733 b), including gases + enstatite aerosol example. Citation note for contribution functions (Mullens et al. 2024). Aerosol DB version warning (Zenodo).

**Read the full tutorial if you need:** Function names and call sequences for contribution / decomposition plots, species lists for the demo model, or interpretation recipes.

**Key concepts:** “Where features form” in (P, λ); multi-species + aerosol contribution visuals.

---

## 7. [Stellar Contamination in Transmission Spectra](transmission_stellar_contamination.md)

**document_id:** `transmission_stellar_contamination.md`

**What it covers:** **TLS / stellar contamination** \(\epsilon(\lambda)\) on transit depths; TRAPPIST-1f; **Part 1** bare rock vs **Part 2** Earth-like atmosphere. Stellar grids: `pysynphot` vs recommended **`pymsg`** (`interp_backend='pymsg'` in `create_star`), PHOENIX vs Castelli–Kurucz; `stellar_contamination` usage.

**Read the full tutorial if you need:** Heterogeneity parameters (`f_het`, `T_het`, etc.), spot/faculae prescriptions, or combining contamination with atmospheric models.

**Key concepts:** Wavelength-dependent \(\epsilon\); M-dwarf focus; interpolation backends.

---

## 8. [Generating Secondary Eclipse Emission Spectra](emission_basic.md)

**document_id:** `emission_basic.md`

**What it covers:** **Dayside / eclipse** emission \(F_p/F_\*\); stellar flux from **PHOENIX** (`create_star` with `wl`); WASP-121b; simple **P–T gradient** dayside model, opacities, and emission spectrum computation. Stellar spectrum plotting utilities.

**Read the full tutorial if you need:** Eclipse vs transit differences in object setup, emission-specific `define_model` / atmosphere options, or full wavelength/stellar grid choices.

**Key concepts:** Normalization to \(F_\*\); thermal emission geometry.

---

## 9. [Thermal Scattering](emission_scattering.md)

**document_id:** `emission_scattering.md`

**What it covers:** **Thermal multiple scattering** in eclipse/direct imaging geometry; Rayleigh vs **Mie** asymmetry and single-scattering albedo; multiple scattering intuition; **PICASO-derived** implementation in POSEIDON (citations Batalha et al. 2019, Mukherjee et al. 2023). HD 189733b isothermal + aerosol example. Aerosol DB version note.

**Read the full tutorial if you need:** Turning scattering on in emission, aerosol optical parameters in practice, or worked HD 189733b setups with scattering.

**Key concepts:** Thermal vs reflected light; scattering-induced spectral features without inversions.

---

## 10. [Reflection in Hot Jupiters](reflection.md)

**document_id:** `reflection.md`

**What it covers:** **Reflection / albedo** in POSEIDON v1.2+ (PICASO-derived); prerequisites (emission basic, clouds, thermal scattering). HD 189733b: clear vs reflection vs enstatite; **`a_p` in `create_planet`**, linear UV–VIS grid for tridiagonal solver cost; model flags `reflection`, `Na_K_fixed_ratio`, `reflection_up_to_5um`. Aerosol DB note.

**Read the full tutorial if you need:** Reflection + thermal eclipse combination, wavelength grid construction for reflection, or slab/patchy cloud reflection examples.

**Key concepts:** Bond albedo pathway; star–planet distance for irradiance.

---

## 11. [Advanced Aerosols in Eclipse Geometry](reflection_emission_advanced_aerosols.md)

**document_id:** `reflection_emission_advanced_aerosols.md`

**What it covers:** **v1.3.1+ beta features:** **overlapping** multiple Mie species in emission/reflection/thermal scattering; **patchy 2D** clouds (weighted multi-spectrum combination). Demonstrates **SiO₂ + MgSiO₃** overlapping on HD 189733b with emission + reflection. Includes **retrieval**-oriented imports in the notebook (`run_retrieval`, priors, corner plots).

**Read the full tutorial if you need:** Multi-aerosol overlap mathematics in-code, patchy weighting scheme, or retrieval setup blocks for advanced eclipse models.

**Key concepts:** Layer-effective \(\bar\omega\), \(\bar g\); 1D+1D+1D patchy combinations.

---

## 12. [Emission Spectra Model Visuals](emission_contributions.md)

**document_id:** `emission_contributions.md`

**What it covers:** Same **contribution** toolkit as transmission but for **emission** (brightness temperature framing); stresses pressure contributions are often **more diagnostic** in emission (thermal gradient requirement for features). HD 189733 b; simpler **CO₂ + H₂O** chemistry for demo. Mullens et al. (2024) citation.

**Read the full tutorial if you need:** Emission-specific contribution function APIs, plotting idioms, or comparison to the transmission contributions notebook.

**Key concepts:** Emission formation heights; inversion vs non-inversion sensitivity.

---

## 13. [Rocky Planets with Reflecting and Emitting Surfaces](reflection_emission_surfaces.md)

**document_id:** `reflection_emission_surfaces.md`

**What it covers:** **Combined reflection + thermal emission** for **terrestrial** worlds; TRAPPIST-1e and 55 Cnc e; **bare rock** vs **atmosphere + surface**; **`surface=True`**, `log_P_surf`, wavelength-dependent **surface albedo** database (**v1.4** `surface_reflectivities` under `inputs`). Extended HWO tutorial cross-reference. PICASO + surface papers citation notes.

**Read the full tutorial if you need:** Surface parameter lists, albedo database file layout, linking to terrestrial transmission tutorial data, or multi-scenario surface models.

**Key concepts:** Wavelength-dependent albedo vs gray surface; `inputs` folder layout v1.4.

---

## 14. [Simulating Habitable Worlds Observatory Reflection Spectra](reflection_hwo.md)

**document_id:** `reflection_hwo.md`

**What it covers:** **Earth / HWO-style** reflected-light models: “simple” uniform chemistry + isothermal PT, **noise simulation**, then **external** atmosphere + surface files; **finer pressure grids** for Earth-like clouds; models with **reflection only** (no thermal). Earth–Sun parameters; citations (e.g. Zelakiewicz et al. 2026). Same **surface_reflectivities** v1.4 setup notes.

**Read the full tutorial if you need:** HWO noise parameterization, custom PT/mixing file hooks, cloud pressure sampling guidance, or reflection-only model flags.

**Key concepts:** High-contrast reflected light; observatory-oriented synthetic data.

---

## 15. [Ground-Based High-Resolution Transmission Spectroscopy (Cross Correlation)](transmission_high_res_cross_correlate.md)

**document_id:** `transmission_high_res_cross_correlate.md`

**What it covers:** **High-res transit** data → SYSREM / preprocessing → **cross-correlation** with POSEIDON templates; reproduces **Gibson et al. 2022** Fe signature on **WASP-121b**; `POSEIDON.high_res` (`remove_outliers`, `blaze_correction`, `fit_uncertainties`, `prepare_high_res_data`, `read_hdf5`). Data array shapes (orders × exposures × pixels). **Vacuum wavelengths**; `airtovac` if needed. Preface to HR retrieval tutorial.

**Read the full tutorial if you need:** Exact preprocessing chains, HDF5 field names, SYSREM vs PCA, or forward-model matching for CCF.

**Key concepts:** Telluric dominance IR; orbital phase / transit weights; barycentric frame notes.

---

## 16. [Ground-Based High-Resolution Emission Spectroscopy (Cross Correlation)](emission_high_res_cross_correlate.md)

**document_id:** `emission_high_res_cross_correlate.md`

**What it covers:** **HR emission** CCF (Brogi & Line 2019 / WASP-77Ab H₂O + CO₂); **orbital phase** outside eclipse; Doppler separation of stellar vs planetary lines; **non-transiting** planets allowed. `POSEIDON.high_res` data prep; IGRINS-style layouts. Links conceptually to transmission HR tutorial.

**Read the full tutorial if you need:** Emission-specific data tensors (no transit weight), `V_bary`, `prepare_high_res_data` usage, or WASP-77Ab file paths.

**Key concepts:** Time-varying Doppler as lever; emission HR vs low-res eclipse photometry.

---

## 17. [Generating Brown Dwarf Emission Spectra](brown_dwarf.md)

**document_id:** `brown_dwarf.md`

**What it covers:** **Directly imaged** object flux \(F_p\) at Earth (**no star**); GJ 570 D–style **T dwarf**; `create_planet` with `d`, `log_g`, `object_type='directly_imaged'`; `define_model` with **`gravity_setting='free'`**, `PT_profile='slope'`; optional **Y dwarf** section with **scattering clouds** (later cells).

**Read the full tutorial if you need:** Distance as a parameter, brown-dwarf-specific model keys, clouded Y-dwarf setup, or opacity/spectrum calls without stellar normalization.

**Key concepts:** `star = None`; imaging geometry vs transit.

---

## 18. [Pressure-Temperature Profiles](PT_profiles.md)

**document_id:** `PT_profiles.md`

**What it covers:** Catalogue of **named P–T parameterizations** in POSEIDON: **Madhusudhan & Seager**, **Guillot** (terminator vs dayside **f**), **Line et al.**, **Pelletier** (knots + smoothness for retrievals), **Piette & Madhusudhan slope**; citations and when to cite. HD 189733b used to exercise `define_model` with each profile type.

**Read the full tutorial if you need:** Exact `PT_profile=` string values, free-parameter names per profile, or plotting / atmosphere generation for each analytic form.

**Key concepts:** Retrieval-friendly vs analytic profiles; hot Jupiter showcase.

---

## 19. [Making an Aerosol Database](aerosol_database.md)

**document_id:** `aerosol_database.md`

**What it covers:** **Precomputed Mie database** (`aerosol_database.hdf5`): **weighted integrals** for \(g_{\mathrm{eff}}\), \(\omega_{\mathrm{eff}}\)** (v1.3.1 overhaul), **miepython** integration, optional auxiliary databases (directional, SiO₂ log-width, diamond). Refractive-index sources (Wakeford & Sing, Kitzmann & Heng, optool, DOCCD, etc.). How to **add species** (jumbo_Mie files, regeneration workflow). Links to opacity docs.

**Read the full tutorial if you need:** Database file layout, custom refractive index pipeline, advanced optional HDF5s, or developer-level Mie assumptions.

**Key concepts:** Extinction vs scattering efficiency grids; particle size log-normal defaults.

---

## 20. [Advanced Aerosol Database: Crystalline Aerosol Directionality and Temperature Dependence](aerosol_advanced_directionality.md)

**document_id:** `aerosol_advanced_directionality.md`

**What it covers:** **Crystalline** aerosols: sharp features, **T-dependent** optics, **directional** scattering vs isotropic Mie; optional **`aerosol_directional_database.hdf5`** (Zenodo); `aerosol_directional_supported_species`; **uniaxial** (ordinary/extraordinary) indices and alignment statistics; `load_aerosol_grid` / `interpolate_sigma_Mie_grid` with `grid='aerosol_directional'`. Often **MIR-only** (e.g. 6.5–30 µm) lab coverage caveat.

**Read the full tutorial if you need:** Directional species names, orientation assumptions, temperature-dependent optical constants, or forward models with directional aerosols.

**Key concepts:** Anisotropic phase functions; alignment vs random orientation mix.

---

## 21. [Advanced: Shiny Gray Decks in Eclipse Geometry](reflection_emission_advanced_shiny_gray_decks.md)

**document_id:** `reflection_emission_advanced_shiny_gray_decks.md`

**What it covers:** **“Shiny” gray opaque decks**: deck top parameterized by **albedo** `albedo_deck` (non-zero albedo on an otherwise gray slab), parallel to **constant albedo surface** but for **giants / brown dwarfs**. Enumerates **`shiny_` prefix** on `cloud_type` strings (e.g. `shiny_deck`). HD 189733b eclipse-style workflow; notebook also shows **retrieval** scaffolding.

**Read the full tutorial if you need:** Exact `cloud_type` string catalog for shiny variants, retrieval integration, or comparison to standard deck models.

**Key concepts:** Reflective cloud tops in eclipse/reflection geometry.

---

## Quick “which file?” map

| Your question touches… | Start here |
|-------------------------|------------|
| First transmission pipeline | [transmission_basic.md](transmission_basic.md) |
| Clouds / hazes / Mie | [transmission_clouds.md](transmission_clouds.md) |
| Equilibrium chemistry | [transmission_equilibrium.md](transmission_equilibrium.md) |
| Rocky planet from files | [transmission_terrestrial.md](transmission_terrestrial.md) |
| 2D terminators | [transmission_2D.md](transmission_2D.md) |
| Contribution plots (trans) | [transmission_contributions.md](transmission_contributions.md) |
| Stellar spots / TLS | [transmission_stellar_contamination.md](transmission_stellar_contamination.md) |
| Eclipse emission intro | [emission_basic.md](emission_basic.md) |
| Thermal scattering | [emission_scattering.md](emission_scattering.md) |
| Reflection / albedo | [reflection.md](reflection.md) |
| Multi-aerosol + patchy eclipse | [reflection_emission_advanced_aerosols.md](reflection_emission_advanced_aerosols.md) |
| Contribution plots (emis) | [emission_contributions.md](emission_contributions.md) |
| Rocky surface + refl + emis | [reflection_emission_surfaces.md](reflection_emission_surfaces.md) |
| Earth / HWO reflection | [reflection_hwo.md](reflection_hwo.md) |
| HR transit CCF | [transmission_high_res_cross_correlate.md](transmission_high_res_cross_correlate.md) |
| HR emission CCF | [emission_high_res_cross_correlate.md](emission_high_res_cross_correlate.md) |
| Brown dwarfs / free log g | [brown_dwarf.md](brown_dwarf.md) |
| P–T profile names | [PT_profiles.md](PT_profiles.md) |
| Build / extend aerosol DB | [aerosol_database.md](aerosol_database.md) |
| Directional crystalline aerosols | [aerosol_advanced_directionality.md](aerosol_advanced_directionality.md) |
| Shiny gray decks | [reflection_emission_advanced_shiny_gray_decks.md](reflection_emission_advanced_shiny_gray_decks.md) |
| COAI import / runtime contract | [poseidon_coai_runtime.md](poseidon_coai_runtime.md) |

---

## COAI runtime note

## [poseidon_coai_runtime.md](poseidon_coai_runtime.md)

- **document_id:** `poseidon_coai_runtime`
- **What it covers:** case-sensitive `POSEIDON` import, lowercase alias, `POSEIDON_input_data` opacity checks, `FRAMEWORK_OK: poseidon`, when fallback is (and is not) allowed.
- **Read this when:** `No module named 'poseidon'` / import-probe failures, or writing engineer step success criteria.

---

*Summaries written for repository use; regenerate split tutorials from Read the Docs with `develop-eggs/scripts/generate_poseidon_forward_model_tutorials_md.py` if content drifts.*
