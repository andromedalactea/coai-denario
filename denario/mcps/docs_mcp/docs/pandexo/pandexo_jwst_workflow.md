# PandExo JWST workflow

Primary source: <https://raw.githubusercontent.com/natashabatalha/PandExo/master/docs/tutorialjwst.rst>

## Goal

Build an `exo_dict`, choose one or more JWST modes, run `jdi.run_pandexo`, and
inspect output with plotting helpers.

## Standard sequence

1. Import API and create base dict:

```python
import pandexo.engine.justdoit as jdi
exo_dict = jdi.load_exo_dict()
```

2. Fill observation fields (saturation, occultations, baseline, noise floor).
3. Fill star fields (type, magnitude, `temp`, `metal`, `logg`, radius info).
4. Fill planet fields (user spectrum, constant, or grid mode).
5. Run with either:
   - default mode keys (list of strings), or
   - custom `inst_dict` loaded with `jdi.load_mode_dict(...)`.

## Run patterns

`jdi.run_pandexo` supports:

- single mode / single target
- custom instrument dict / single target
- several modes / single target
- parameter-space sweeps (`param_space`, `param_range`)

## Typical JWST instrument keys

Examples listed in upstream docs include:

- `NIRSpec G140M`, `NIRSpec G140H`, `NIRSpec Prism`
- `NIRCam F322W2`, `NIRCam F444W`
- `NIRISS SOSS`
- `MIRI LRS`

## Output analysis hooks

Use `pandexo.engine.justplotit` for common plots:

- `jwst_1d_spec`
- `jwst_noise`
- `jwst_2d_det`

Pickled output files can be loaded and post-processed offline.
