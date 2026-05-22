# PandExo installation and data dependencies

Sources:

- <https://natashabatalha.github.io/PandExo/includeme.html>
- <https://github.com/natashabatalha/PandExo>

## Required external data

PandExo installation requires three data families documented by upstream:

1. JWST Pandeia reference data
2. Stellar SEDs for pysynphot
3. Normalization bandpass tables for pysynphot

## Environment variables commonly needed

```bash
export pandeia_refdata="/path/to/pandeia_refdata"
export PYSYN_CDBS="/path/to/trds"
```

These are required for full engine runs; without them, imports may work while
actual simulations fail.

## Practical compatibility notes

In this repository's PandExo install report, common issues include:

- NumPy major-version mismatch with `pandeia.engine==3.0`
- missing `pkg_resources` in newer setuptools stacks
- mixed user-site and env-site packages causing inconsistent imports

For this reason, a strict and isolated environment is strongly recommended for
reproducible runs.

## Reference commands

```bash
pip install pandexo.engine
python -c "import pandexo.engine.justdoit as jdi; print('ok')"
```

Then validate a minimal `run_pandexo` call after data variables are set.
