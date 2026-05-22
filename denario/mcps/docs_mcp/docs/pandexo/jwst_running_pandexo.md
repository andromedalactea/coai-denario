# JWST_Running_Pandexo.ipynb (converted to markdown)

Source notebook:
<https://raw.githubusercontent.com/natashabatalha/PandExo/master/notebooks/JWST_Running_Pandexo.ipynb>

## Notebook intent

Hands-on setup for running PandExo JWST simulations from scratch:

- initialize `exo_dict`
- configure observation/star/planet fields
- choose default or customized instrument modes
- run `jdi.run_pandexo` for one or many cases

## High-signal steps mirrored from notebook

1. Imports and environment checks:

```python
import pandexo.engine.justdoit as jdi
print(os.environ['pandeia_refdata'])
```

2. Build and edit `exo_dict`:
   - observation (`sat_level`, `noccultations`, baseline, noise floor)
   - star (`type`, magnitude, `temp`, `metal`, `logg`)
   - planet (`user`, `constant`, or `grid` mode)

3. Select instruments:
   - direct list mode (for example `['NIRCam F444W']`)
   - custom `inst_dict = jdi.load_mode_dict(...)` and edit detector fields

4. Run patterns:
   - single mode
   - custom mode dict
   - multiple modes
   - parameter-space loop via `param_space` and `param_range`

## Typical command pattern

```python
result = jdi.run_pandexo(exo_dict, ['NIRCam F444W'])
```

or:

```python
inst_dict = jdi.load_mode_dict('NIRSpec G140H')
result = jdi.run_pandexo(exo_dict, inst_dict)
```
