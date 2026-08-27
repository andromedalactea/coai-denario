"""Site hook: sanitize PandExo 3.0 template dicts in every venv interpreter."""

from denario.pandexo_runtime import install_import_hook

install_import_hook()
