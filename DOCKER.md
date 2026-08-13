# Denario runtime Docker

This repo is the **main tracked project**. Clone it, then rebuild the full stack (Denario + your helper forks + upstream science packages) from here. No wrapper API: the container runs the same Python entrypoints as locally.

The Streamlit GUI image (`compose.yaml` + `docker/Dockerfile.dev`) is unchanged. This file is the **runtime / live-dev** path.

## Clone and rebuild

```bash
git clone git@github.com:andromedalactea/coai-denario.git
cd coai-denario
cp .env.example .env   # fill API keys + HOST_* data paths
./scripts/fetch_deps.sh
docker compose build
docker compose run --rm denario bootstrap
```

`fetch_deps.sh` clones helper repos into `.deps/` (gitignored):

| Checkout | Default remote |
|----------|----------------|
| `.deps/cmbagent` | `andromedalactea/cmbagent` |
| `.deps/coai-open-coscientist` | `andromedalactea/coai-open-coscientist` |
| `.deps/POSEIDON` | upstream `MartianColonist/POSEIDON` (shim applied at bootstrap) |

If this Denario tree already sits next to those folders (older `coai/` workspace), `fetch_deps.sh` points Compose at the **siblings** so your local fork commits stay live-synced.

## Run

Open Coscientist → Denario:

```bash
docker compose --profile oc up -d mcp-academic
docker compose --profile oc run --rm denario \
  python tests/main_open_coscientist.py
```

Denario-only pipeline:

```bash
docker compose run --rm --no-deps denario python tests/main_pipeline.py
```

Each `compose run --rm` starts a short-lived container, then deletes it. The image, `denario_venv` volume, helper checkouts, and `develop-eggs/runs/` stay on disk.

Logs: `develop-eggs/runs/oc_<timestamp>/run_console.log`

## Live sync

- This repo is bind-mounted at `/workspace`
- Helper forks are bind-mounted at `/workspace/.deps/<name>` (or your sibling paths)
- Container `.venv` is a named volume (not the host venv)
- Rebuild/bootstrap only when system packages or pip deps change

## Env

| Concern | Where |
|---------|--------|
| Secrets + OC/Denario knobs | this repo `.env` |
| Helper checkout paths | `HOST_CMBAGENT`, `HOST_OPEN_COSCIENTIST`, `HOST_POSEIDON` |
| Host dataset paths | `HOST_POSEIDON_INPUTS`, `HOST_PANDEIA_REFDATA`, `HOST_PANDEXO_TRDS`, `HOST_THESIS_ROOT` |
| In-container dataset paths | set by Compose → `/data/*` |
