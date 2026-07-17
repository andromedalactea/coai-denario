# Denario Docs MCP

`denario-docs-mcp` is a FastMCP **stdio** server that exposes tools to discover and
read framework documentation shipped as Markdown under `denario/mcps/docs_mcp/docs/`.

## What this MCP does

- Serves bundled `.md` files per framework directory (`poseidon`, `pandexo`, `vulcan`, `photochem`).
- **Single read:** `framework` + `document_id`.
- **Grouped batch:** `requests` = list of `{ "framework", "document_ids": [...] }` — each framework is named once per group; the tool expands to one result row per document.
- Per-item success or failure: one missing file does not fail the whole batch.
- **`document_id`** may omit or include `.md`; a trailing `.md` is matched case-insensitively and normalized to lowercase `.md` on disk (helps on case-sensitive filesystems).

## Layout on disk

| Framework  | Directory | Routing / index file (good first fetch) |
|-------------|-----------|-------------------------------------------|
| `poseidon`  | `docs/poseidon/`  | `POSEIDON_FORWARD_TUTORIALS_SUMMARIES.md` |
| `pandexo` | `docs/pandexo/`  | `PANDEXO_TUTORIALS_SUMMARIES.md` |
| `vulcan`    | `docs/vulcan/`    | `VULCAN_TUTORIALS_SUMMARIES.md` |
| `photochem` | `docs/photochem/` | `PHOTOCHEM_TUTORIALS_SUMMARIES.md` |

Upstream references (not bundled; for humans maintaining the corpus):

- PandExo: [GitHub](https://github.com/natashabatalha/PandExo), [docs](https://natashabatalha.github.io/PandExo/includeme.html), [notebooks](https://github.com/natashabatalha/PandExo/tree/master/notebooks)
- VULCAN: [README](https://github.com/exoclime/VULCAN/blob/master/README.md), [cfg_examples](https://github.com/exoclime/VULCAN/tree/master/cfg_examples)
- Photochem: [UofA Photochem Workshop](https://github.com/Nicholaswogan/UofA_Photochem_Workshop) (source for the bundled Photochem docs)

Logging goes to **stderr** only (stdio JSON-RPC must not use stdout for logs).

## Tools

### `read_framework_documentation`

Read one or many framework Markdown files in one call.

#### Input modes

**1. Single mode**

```json
{
  "framework": "poseidon",
  "document_id": "transmission_clouds"
}
```

**2. Grouped batch mode** (`framework` once per object, many `document_ids`)

```json
{
  "requests": [
    {
      "framework": "poseidon",
      "document_ids": ["transmission_basic", "emission_basic.md"]
    }
  ]
}
```

**3. Multiple frameworks in one call**

```json
{
  "requests": [
    { "framework": "poseidon", "document_ids": ["POSEIDON_FORWARD_TUTORIALS_SUMMARIES"] },
    { "framework": "pandexo", "document_ids": ["pandexo_jwst_workflow", "jwst_running_pandexo"] },
    { "framework": "vulcan", "document_ids": ["vulcan_overview_and_quickstart", "cfg_hd189"] }
  ]
}
```

Each entry in `document_ids` becomes one element in `items` (same order as expanded).

#### Optional flags

```json
{
  "requests": [
    { "framework": "poseidon", "document_ids": ["transmission_basic"] }
  ],
  "metadata_only": true,
  "include_catalog": false
}
```

- `metadata_only` (default `false`): return `source_path` + `content_chars` without full `content`.
- `include_catalog` (default `false`): append full framework metadata (`description`, `summary_document_ids`, `document_ids`).

#### `document_id` normalization

Examples that resolve to the same file `transmission_basic.md`:

- `transmission_basic`
- `transmission_basic.md`
- `transmission_basic.MD`

`document_id` must be a **basename only** (no `/` or `\`).

#### Response shape

```json
{
  "tool": "read_framework_documentation",
  "requested": 2,
  "resolved": 2,
  "metadata_only": false,
  "items": [
    {
      "framework": "poseidon",
      "document_id": "transmission_basic",
      "found": true,
      "content": "...markdown...",
      "source_path": "/abs/path/to/transmission_basic.md",
      "content_chars": 12345
    }
  ]
}
```

When `include_catalog=true`, response also includes:

- `frameworks.<key>.description`
- `frameworks.<key>.summary_document_ids`
- `frameworks.<key>.document_ids` (sorted `*.md` basenames)

### `list_framework_documents`

Lightweight discovery endpoint to avoid loading markdown content.

**All frameworks**

```json
{}
```

**Single framework**

```json
{
  "framework": "pandexo"
}
```

Response includes `description`, `summary_document_ids`, and `document_ids`.

### Errors

Each item in `items` may include:

- `"found": false`
- `"error": "<reason>"`

Common reasons:

- Unknown `framework` key.
- Framework disabled in catalog (`FrameworkNotConfiguredError`).
- Document not found or invalid `document_id`.
- Invalid batch shape (e.g. single mode with only one of `framework` / `document_id`).

## Supported frameworks

All four keys are **configured** and ship docs in the wheel:

- **`poseidon`** — forward-model tutorial split Markdown + summaries.
- **`pandexo`** — overview, install/data notes, JWST/HST workflows, notebook-derived `.md`, and `PANDEXO_TUTORIALS_SUMMARIES.md`.
- **`vulcan`** — overview, structure, inputs, cfg example docs, and `VULCAN_TUTORIALS_SUMMARIES.md`.
- **`photochem`** — overview, Modern Earth, inputs/BCs, model data, climate, TRAPPIST-1e, gas giants, and `PHOTOCHEM_TUTORIALS_SUMMARIES.md` (from the [UofA Photochem Workshop](https://github.com/Nicholaswogan/UofA_Photochem_Workshop)).

## Run the MCP locally

From repo root:

```bash
uv run denario-docs-mcp
```

This starts the server on stdio.

## Test with MCP Inspector

Reference: <https://modelcontextprotocol.io/docs/tools/inspector>

### Start Inspector with this server

Use the **absolute path** to your `coai-denario` clone (the directory that contains `pyproject.toml`).

```bash
npx -y @modelcontextprotocol/inspector \
  uv \
  --directory <path-to-coai-denario> \
  run \
  denario-docs-mcp
```

### Configure through the Inspector UI

1. Transport: `stdio`.
2. Command: `uv`.
3. Args:
   - `--directory`
   - `<path-to-coai-denario>`
   - `run`
   - `denario-docs-mcp`
4. Connect.
5. Open `Tools` tab and select `list_framework_documents` or `read_framework_documentation`.
6. Paste JSON args and run.
7. Check `Notifications` for stderr logs if needed.

### Cursor (or other MCP clients)

Point the client at the same process: command `uv`, arguments
`--directory`, `<path-to-coai-denario>`, `run`, `denario-docs-mcp`, transport **stdio**.
The tool names exposed to the model are:

- `list_framework_documents`
- `read_framework_documentation`

## Package wiring

- Dependency includes `mcp[cli]`.
- Script entrypoint:
  - `denario-docs-mcp = "denario.mcps.docs_mcp.server:main"`
- Bundled docs are force-included in wheel:
  - `denario/mcps/docs_mcp/docs`

## Extend to a new framework

1. Add docs under `denario/mcps/docs_mcp/docs/<framework>/`.
2. Enable that framework in `FRAMEWORKS` in `catalog.py`.
3. Restart the MCP server.
4. Validate through Inspector with a single and batch request.

## Troubleshooting

- If Inspector cannot connect:
  - Verify `uv` is installed and in `PATH`.
  - Verify `--directory` points to this repo.
  - Verify `denario-docs-mcp` entrypoint resolves in that environment.
- If all reads fail:
  - Confirm docs are present inside `denario/mcps/docs_mcp/docs/`.
  - Confirm framework is configured (`frameworks.<key>.configured == true`).
