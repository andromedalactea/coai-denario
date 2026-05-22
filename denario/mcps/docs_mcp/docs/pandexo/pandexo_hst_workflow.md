# PandExo HST workflow

Primary source: <https://raw.githubusercontent.com/natashabatalha/PandExo/master/docs/tutorialhst.rst>

## Goal

Configure a WFC3 simulation, run PandExo, and inspect spectrum and scheduling outputs.

## Standard sequence

1. Initialize:

```python
import pandexo.engine.justdoit as jdi
exo_dict = jdi.load_exo_dict()
inst_dict = jdi.load_mode_dict('WFC3 G141')
```

2. Set stellar and planetary fields in `exo_dict`.
3. Configure detector/strategy fields in `inst_dict`:
   - subarray
   - `nsamp`, `samp_seq`
   - number of orbits/channels
   - scan direction
   - schedulability and start window
4. Run:

```python
foo = jdi.run_pandexo(exo_dict, inst_dict, output_file='example.p')
```

## Supported HST mode examples

- `WFC3 G141`
- `WFC3 G102`

## Analysis helpers

From `pandexo.engine.justplotit`:

- `hst_spec(...)` for simulated spectrum
- `hst_time(...)` for earliest/latest start windows and RMS summaries
