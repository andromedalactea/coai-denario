# JWST_Running_Pandexo_w_ExoMAST.ipynb (converted to markdown)

Source notebook:
<https://raw.githubusercontent.com/natashabatalha/PandExo/master/notebooks/JWST_Running_Pandexo_w_ExoMAST.ipynb>

## Notebook intent

JWST run workflow that starts with target-aware dictionary initialization using
ExoMAST-style name resolution.

## Key difference vs baseline JWST notebook

Instead of `jdi.load_exo_dict()`, this notebook begins with:

```python
exo_dict = jdi.load_exo_dict('HD 189733 b')
```

This pre-populates parts of star/planet metadata tied to the named target, then
the user adjusts observation and model settings before running PandExo.

## Workflow outline

- Set observation controls (`sat_level`, `noccultations`, baseline, noise floor)
- choose planet mode (`user`, `constant`, or `grid`)
- run default or custom instrument dictionaries
- execute `jdi.run_pandexo(...)` in single/multi/parameter-sweep modes

## Good use case

Use this route when you want a target-name bootstrap rather than manually
entering all stellar/planetary fields from scratch.
