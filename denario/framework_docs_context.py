from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import timedelta
import json
import re
import sys
from typing import Any

FRAMEWORK_SUMMARY_DOCS: dict[str, str] = {
    "poseidon": "POSEIDON_FORWARD_TUTORIALS_SUMMARIES",
    "pandexo": "PANDEXO_TUTORIALS_SUMMARIES",
    "vulcan": "VULCAN_TUTORIALS_SUMMARIES",
    "photochem": "PHOTOCHEM_TUTORIALS_SUMMARIES",
}


FRAMEWORK_KEYWORDS: dict[str, tuple[str, ...]] = {
    "poseidon": (
        "poseidon",
        "transmission",
        "emission",
        "retrieval",
        "spectrum",
        "spectra",
        "exoplanet atmosphere",
        "atmospheric retrieval",
    ),
    "pandexo": (
        "pandexo",
        "jwst noise",
        "instrument noise",
        "observability",
        "pandeia",
        "wfc3",
    ),
    # Prefer photochem over vulcan when both could match "photochemistry".
    # Match photochem first in infer_frameworks_from_research_text by listing
    # specific package tokens here; keep vulcan keywords package-specific.
    "photochem": (
        "photochem",
        "evoatmosphere",
        "zahnle_earth",
        "photochem_clima",
        "adiabatclimate",
        "wogan",
    ),
    "vulcan": (
        "vulcan",
        "fastchem_vulcan",
        "vulcan_cfg",
    ),
}


PHOTOCHEM_KEYWORD_DOCS: list[tuple[tuple[str, ...], list[str]]] = [
    (("modern earth", "earth-like", "zahnle"), ["photochem_modern_earth"]),
    (("climate", "adiabat", "rce", "surface temperature"), ["photochem_climate"]),
    (("trappist", "rocky", "m-dwarf", "m dwarf"), ["photochem_trappist1e"]),
    (("cross section", "xsection", "data_dir", "photochem_clima"), ["photochem_model_data"]),
    (("boundary", "flux", "settings.yaml", "eddy"), ["photochem_inputs_settings_boundaries"]),
    (("hot jupiter", "wasp", "gas giant", "brown dwarf"), ["photochem_gas_giants"]),
]


POSEIDON_KEYWORD_DOCS: list[tuple[tuple[str, ...], list[str]]] = [
    (("transmission",), ["transmission_basic", "transmission_contributions"]),
    (("emission", "eclipse"), ["emission_basic", "emission_contributions", "emission_scattering"]),
    (("cloud", "aerosol", "haze", "mie"), ["transmission_clouds", "aerosol_database"]),
    (("high-resolution", "high resolution", "cross-correlation", "cross correlation"), ["transmission_high_res_cross_correlate", "emission_high_res_cross_correlate"]),
    (("stellar contamination", "contamination"), ["transmission_stellar_contamination"]),
    (("terrestrial", "rocky"), ["transmission_terrestrial"]),
    (("2d", "3d", "day-night", "morning-evening"), ["transmission_2D"]),
    (("pt profile", "temperature profile", "isothermal", "guillot"), ["PT_profiles"]),
    (("reflection", "albedo", "surface"), ["reflection", "reflection_emission_surfaces"]),
    (("brown dwarf",), ["brown_dwarf"]),
]


@dataclass
class MCPToolResponse:
    payload: dict[str, Any]
    stderr_tail: str


def _read_docs_locally(
    requests: list[dict[str, Any]],
    include_catalog: bool,
) -> dict[str, Any]:
    """Fallback path when mcp package is unavailable.

    Mirrors the `read_framework_documentation` response shape produced by the
    docs MCP tool so downstream rendering logic can stay unchanged.
    """
    from .mcps.docs_mcp.catalog import (
        CatalogError,
        framework_manifest,
        read_document,
    )

    items: list[dict[str, Any]] = []
    requested = 0
    for group in requests:
        framework = str(group.get("framework", "")).strip().lower()
        document_ids = group.get("document_ids", [])
        if not isinstance(document_ids, list):
            document_ids = []
        for document_id in document_ids:
            requested += 1
            entry: dict[str, Any] = {
                "framework": framework,
                "document_id": str(document_id),
            }
            try:
                content, source_path = read_document(framework, str(document_id))
                entry["found"] = True
                entry["source_path"] = str(source_path)
                entry["content_chars"] = len(content)
                entry["content"] = content
            except CatalogError as exc:
                entry["found"] = False
                entry["error"] = str(exc)
            except Exception as exc:  # noqa: BLE001
                entry["found"] = False
                entry["error"] = f"Unexpected error: {exc}"
            items.append(entry)

    payload: dict[str, Any] = {
        "tool": "read_framework_documentation",
        "requested": requested,
        "resolved": sum(1 for item in items if item.get("found") is True),
        "metadata_only": False,
        "items": items,
        "transport": "local-fallback",
    }
    if include_catalog:
        payload["frameworks"] = framework_manifest()
    return payload


def infer_frameworks_from_research_text(research_text: str) -> list[str]:
    text = research_text.lower()
    frameworks: list[str] = []
    # Prefer photochem when generic "photochemistry" appears without vulcan.
    if "photochem" in text or "evoatmosphere" in text or (
        "photochemistry" in text and "vulcan" not in text
    ):
        frameworks.append("photochem")
    for framework, keywords in FRAMEWORK_KEYWORDS.items():
        if framework in frameworks:
            continue
        if any(keyword in text for keyword in keywords):
            frameworks.append(framework)
    if not frameworks:
        frameworks.append("poseidon")
    return frameworks


def select_documents_for_framework(framework: str, research_text: str, max_documents: int = 8) -> list[str]:
    framework = framework.lower().strip()
    selected: list[str] = []
    summary_doc = FRAMEWORK_SUMMARY_DOCS.get(framework)
    if summary_doc is not None:
        selected.append(summary_doc)

    text = research_text.lower()
    if framework == "poseidon":
        selected.extend(["transmission_basic", "emission_basic"])
        for keywords, docs in POSEIDON_KEYWORD_DOCS:
            if any(keyword in text for keyword in keywords):
                selected.extend(docs)
    elif framework == "photochem":
        selected.append("photochem_overview_and_quickstart")
        for keywords, docs in PHOTOCHEM_KEYWORD_DOCS:
            if any(keyword in text for keyword in keywords):
                selected.extend(docs)

    deduped: list[str] = []
    for doc_id in selected:
        if doc_id not in deduped:
            deduped.append(doc_id)
    return deduped[:max_documents]


def build_docs_requests(frameworks: list[str], research_text: str, max_documents: int = 8) -> list[dict[str, Any]]:
    grouped: list[dict[str, Any]] = []
    for framework in frameworks:
        doc_ids = select_documents_for_framework(framework, research_text, max_documents=max_documents)
        if doc_ids:
            grouped.append({"framework": framework, "document_ids": doc_ids})
    return grouped


def _extract_tool_payload(call_result: Any) -> dict[str, Any]:
    if getattr(call_result, "isError", False):
        raise RuntimeError(f"MCP tool call failed: {call_result}")

    structured_content = getattr(call_result, "structuredContent", None)
    if isinstance(structured_content, dict):
        return structured_content

    content = getattr(call_result, "content", [])
    text_chunks: list[str] = []
    for item in content:
        item_type = getattr(item, "type", None)
        if item_type == "text":
            text = getattr(item, "text", "")
            if text != "":
                text_chunks.append(text)
    if not text_chunks:
        raise RuntimeError("MCP tool response did not include structuredContent or text content.")

    joined = "\n".join(text_chunks)
    try:
        parsed = json.loads(joined)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    return {"raw_text": joined}


async def _call_docs_mcp_async(
    requests: list[dict[str, Any]],
    include_catalog: bool,
    timeout_seconds: int,
) -> MCPToolResponse:
    try:
        from mcp import ClientSession
        from mcp.client.stdio import StdioServerParameters, stdio_client
    except ImportError as exc:
        payload = _read_docs_locally(
            requests=requests,
            include_catalog=include_catalog,
        )
        stderr_tail = (
            "MCP package unavailable; using local docs fallback. "
            f"Original import error: {exc}"
        )
        return MCPToolResponse(payload=payload, stderr_tail=stderr_tail)

    if not requests:
        raise ValueError("At least one grouped framework request is required.")

    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "denario.mcps.docs_mcp.server"],
    )
    async with stdio_client(server_params, errlog=sys.stderr) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            call_result = await session.call_tool(
                "read_framework_documentation",
                arguments={
                    "requests": requests,
                    "include_catalog": include_catalog,
                    "metadata_only": False,
                },
                read_timeout_seconds=timedelta(seconds=timeout_seconds),
            )
    payload = _extract_tool_payload(call_result)
    return MCPToolResponse(payload=payload, stderr_tail="")


def call_docs_mcp_read_framework_documentation(
    requests: list[dict[str, Any]],
    include_catalog: bool = False,
    timeout_seconds: int = 90,
) -> MCPToolResponse:
    return asyncio.run(
        asyncio.wait_for(
            _call_docs_mcp_async(
                requests=requests,
                include_catalog=include_catalog,
                timeout_seconds=timeout_seconds,
            ),
            timeout=timeout_seconds + 10,
        )
    )


def render_docs_context_markdown(
    mcp_payload: dict[str, Any],
    requested_groups: list[dict[str, Any]],
    max_chars_per_doc: int = 6000,
) -> str:
    lines: list[str] = []
    lines.append("## Framework Documentation Context (MCP)")
    lines.append("")
    lines.append("This context was retrieved through `denario-docs-mcp` via stdio and adapted for the current research state.")
    lines.append("")
    lines.append("### Requested Documents")
    for group in requested_groups:
        framework = group.get("framework", "unknown")
        doc_ids = group.get("document_ids", [])
        lines.append(f"- `{framework}`: {', '.join(str(d) for d in doc_ids)}")
    lines.append("")

    items = mcp_payload.get("items", []) if isinstance(mcp_payload, dict) else []
    found_items = [item for item in items if isinstance(item, dict) and item.get("found") is True]
    lines.append("### Retrieved Snippets")
    if not found_items:
        lines.append("- No documentation items were resolved from MCP.")
    else:
        for item in found_items:
            framework = item.get("framework", "unknown")
            document_id = item.get("document_id", "unknown")
            source_path = item.get("source_path", "unknown")
            content = item.get("content", "")
            snippet = content[:max_chars_per_doc]
            if len(content) > max_chars_per_doc:
                snippet += "\n\n[... truncated ...]"
            lines.append(f"#### {framework}/{document_id}")
            lines.append(f"Source: `{source_path}`")
            lines.append("")
            lines.append(snippet)
            lines.append("")

    return "\n".join(lines).strip() + "\n"


def replace_or_append_docs_context_block(original_text: str, context_block: str) -> str:
    start_marker = "<!-- MCP_DOCS_CONTEXT_START -->"
    end_marker = "<!-- MCP_DOCS_CONTEXT_END -->"
    wrapped = f"{start_marker}\n{context_block.rstrip()}\n{end_marker}"
    pattern = re.compile(
        re.escape(start_marker) + r".*?" + re.escape(end_marker),
        flags=re.DOTALL,
    )

    if pattern.search(original_text):
        updated = pattern.sub(wrapped, original_text)
    else:
        separator = "\n\n" if original_text.strip() else ""
        updated = original_text.rstrip() + separator + wrapped + "\n"
    return updated
