# JWST_Analyzing_Pandexo.ipynb (converted to markdown)

Source notebook:
<https://raw.githubusercontent.com/natashabatalha/PandExo/master/notebooks/JWST_Analyzing_Pandexo.ipynb>

## Notebook intent

Post-process and visualize PandExo JWST outputs saved as pickle files.

## Core flow

1. Import plotting helpers:

```python
import pandexo.engine.justplotit as jpi
import pickle as pk
```

2. Load single-run and multi-run outputs:

```python
out = pk.load(open('singlerun.p','rb'))
multi = pk.load(open('three_nirspec_modes.p','rb'))
```

3. Generate 1D spectra with error bars:
   - `jpi.jwst_1d_spec(...)`

4. Inspect noise/background-related plots:
   - `jpi.jwst_noise(...)`
   - related helpers noted in notebook: `jwst_1d_bkg`, `jwst_1d_snr`, `jwst_1d_flux`

5. Inspect 2D detector/saturation behavior:
   - `jpi.jwst_2d_sat(...)`

## Practical usage note

Keep this file paired with `jwst_running_pandexo.md`: run notebook first to
generate `.p` outputs, then analyze with this workflow.
