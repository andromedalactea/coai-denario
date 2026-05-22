# PandExo overview and getting started

Sources:

- <https://github.com/natashabatalha/PandExo>
- <https://natashabatalha.github.io/PandExo/includeme.html>

## What PandExo is

PandExo is a community tool (online and Python package) for exoplanet
observation planning. It uses STScI Pandeia throughput modeling for JWST/HST and
adds exoplanet-oriented wrappers for transit/eclipse simulations.

## Install locally vs use online

Install locally if you will run many simulations, need batch workflows, or want
local plotting and post-processing.

Use online when your usage is infrequent and you do not need local automation.

## Minimum requirements (high level)

- Python >= 3.8
- PandExo Python package (`pandexo.engine`)
- External data bundles required by the official docs:
  - Pandeia JWST reference data
  - pysynphot stellar SED data
  - pysynphot normalization bandpass data

## Core API entrypoint

Most examples use:

```python
import pandexo.engine.justdoit as jdi
```

Then:

- `jdi.load_exo_dict()` to start input setup
- `jdi.print_instruments()` to inspect instrument keys
- `jdi.run_pandexo(...)` to execute simulations
