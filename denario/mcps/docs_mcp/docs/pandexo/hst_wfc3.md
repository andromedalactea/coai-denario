# HST_WFC3.ipynb (converted to markdown)

Source notebook:
<https://raw.githubusercontent.com/natashabatalha/PandExo/master/notebooks/HST_WFC3.ipynb>

## Notebook intent

Demonstrate WFC3/IR noise simulation for transiting/eclipsing exoplanets,
including spectrum uncertainty and observation start-window constraints.

## Core workflow

1. Initialize:

```python
import pandexo.engine.justdoit as jdi
exo_dict = jdi.load_exo_dict()
inst_dict = jdi.load_mode_dict('WFC3 G141')
```

2. Configure target inputs (example: WASP-43b fields).
3. Configure WFC3 strategy:
   - subarray (`GRISM256`/`GRISM512`)
   - `nsamp`, `samp_seq`
   - `norbits`, `nchan`
   - scan direction and schedulability
4. Run:

```python
foo = jdi.run_pandexo(exo_dict, inst_dict, output_file='wasp43b.p')
```

5. Inspect returned metadata (`foo['wfc3_TExoNS']['info']`) and plot outputs.

## Typical outputs highlighted by notebook

- transit depth uncertainty (ppm)
- recommended scan rate and scan height
- orbital phase start-window interval
