# HST_WFC3_w_ExoMAST.ipynb (converted to markdown)

Source notebook:
<https://raw.githubusercontent.com/natashabatalha/PandExo/master/notebooks/HST_WFC3_w_ExoMAST.ipynb>

## Notebook intent

HST/WFC3 workflow similar to `hst_wfc3.md`, but initialized from a named target
to auto-populate core system fields.

## Key difference vs baseline HST notebook

It starts with:

```python
exo_dict = jdi.load_exo_dict('WASP-43b')
```

which provides initial star/planet entries before manual refinements.

## Main steps

- adjust planet model section (often user-provided spectrum)
- configure WFC3 detector and observing strategy
- run PandExo and inspect `wfc3_TExoNS` summary fields
- evaluate spectrum and timing outputs

## Recommended use

Choose this workflow when target-name bootstrapping is preferred over fully
manual stellar/planet parameter entry.
