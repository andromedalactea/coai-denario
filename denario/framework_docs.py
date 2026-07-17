"""Real-time framework documentation lookup tools for cmbagent agents.

These are thin, synchronous, dependency-free wrappers around the bundled docs
catalog (:mod:`denario.mcps.docs_mcp.catalog`). They are exposed as agent tools
so that the tool-calling cmbagent LLM agents (planner, plan reviewer, controller
and researcher) can consult POSEIDON / PandExo / VULCAN / Photochem documentation
*in real time* while planning steps, correcting framework failures, and interpreting
results.

Why in-process (no MCP client / asyncio) here:
- The documentation lives on disk inside this very package, so reading it
  directly is the most robust and lowest-latency option for tool calls that
  happen inside the agent loop. Spawning the stdio MCP server per call would add
  latency and a failure mode (subprocess/event-loop issues) with no benefit when
  the corpus is local. The standalone MCP server (``server.py``) remains the
  transport for external/out-of-process consumers.
"""

from __future__ import annotations

from .mcps.docs_mcp.catalog import (
    CatalogError,
    framework_keys,
    framework_manifest,
    list_document_metadata,
    read_document,
)

# Cap a single returned document so one tool call cannot overflow the agent
# context window. The summary entrypoints (e.g. POSEIDON_FORWARD_TUTORIALS_
# SUMMARIES) stay well under this limit.
_MAX_DOC_CHARS = 16000


def list_framework_documents(framework: str = "") -> str:
    """List available documentation files for a simulation framework.

    Args:
        framework: One of "poseidon", "pandexo", "vulcan", "photochem". Pass an empty string
            (the default) to list documents for every framework.

    Returns:
        A human-readable catalog of frameworks, their recommended
        summary-first entrypoints, and the document_id values that can be passed
        to ``read_framework_documentation``.
    """
    fw = (framework or "").strip().lower()
    try:
        if not fw:
            manifest = framework_manifest()
            lines = ["Available framework documentation:"]
            for key, meta in manifest.items():
                lines.append("")
                lines.append("Framework: " + key)
                if meta.get("description"):
                    lines.append("  description: " + str(meta["description"]))
                summary = meta.get("summary_document_ids") or []
                if summary:
                    lines.append("  start_here (summary docs): " + ", ".join(summary))
                doc_ids = meta.get("document_ids") or []
                lines.append(
                    "  documents (" + str(len(doc_ids)) + "): " + ", ".join(doc_ids)
                )
            lines.append("")
            lines.append(
                "Call read_framework_documentation(framework, document_id) to read one."
            )
            return "\n".join(lines)

        meta = list_document_metadata(fw)
        lines = ["Documentation for framework: " + fw]
        if meta.get("description"):
            lines.append("description: " + str(meta["description"]))
        summary = meta.get("summary_document_ids") or []
        if summary:
            lines.append("start_here (summary docs): " + ", ".join(summary))
        doc_ids = meta.get("document_ids") or []
        lines.append("documents (" + str(len(doc_ids)) + "):")
        for doc_id in doc_ids:
            lines.append("  - " + doc_id)
        lines.append("")
        lines.append(
            "Call read_framework_documentation('"
            + fw
            + "', '<document_id>') to read one."
        )
        return "\n".join(lines)
    except CatalogError as exc:
        return (
            "Could not list documents for framework '"
            + str(framework)
            + "': "
            + str(exc)
            + " Valid frameworks: "
            + ", ".join(framework_keys())
            + "."
        )
    except Exception as exc:  # noqa: BLE001 - tool must never raise to the agent
        return "Unexpected error while listing framework documents: " + str(exc)


def read_framework_documentation(framework: str, document_id: str) -> str:
    """Read one framework documentation Markdown file and return its full text.

    Use this to consult the real API and worked examples before writing or
    fixing framework code -- e.g. POSEIDON's supported chemical species and the
    create_star / create_planet / define_model / make_atmosphere /
    read_opacities / compute_spectrum workflow.

    Args:
        framework: One of "poseidon", "pandexo", "vulcan", "photochem".
        document_id: A document file name from ``list_framework_documents`` (the
            ``.md`` suffix is optional).

    Returns:
        The Markdown content of the requested document (truncated if very long),
        or a helpful error message that lists valid document ids.
    """
    fw = (framework or "").strip().lower()
    doc = (document_id or "").strip()
    try:
        content, source_path = read_document(fw, doc)
    except CatalogError as exc:
        hint = ""
        try:
            meta = list_document_metadata(fw)
            doc_ids = meta.get("document_ids") or []
            if doc_ids:
                hint = (
                    " Available document_id values for '"
                    + fw
                    + "': "
                    + ", ".join(doc_ids)
                    + "."
                )
        except Exception:  # noqa: BLE001
            hint = " Valid frameworks: " + ", ".join(framework_keys()) + "."
        return (
            "Could not read '"
            + str(document_id)
            + "' for '"
            + str(framework)
            + "': "
            + str(exc)
            + hint
        )
    except Exception as exc:  # noqa: BLE001 - tool must never raise to the agent
        return "Unexpected error while reading framework documentation: " + str(exc)

    header = "# " + fw + "/" + doc + " (source: " + str(source_path) + ")\n\n"
    if len(content) > _MAX_DOC_CHARS:
        content = (
            content[:_MAX_DOC_CHARS]
            + "\n\n[... truncated; request a more specific document for the rest ...]"
        )
    return header + content
