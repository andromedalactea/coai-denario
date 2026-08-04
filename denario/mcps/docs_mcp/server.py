from __future__ import annotations

import logging
import sys
from typing import Literal

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field

from .catalog import (
    CatalogError,
    framework_manifest,
    list_document_metadata,
    read_document,
)


logger = logging.getLogger("denario.docs_mcp")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stderr)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s - %(message)s")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
logger.setLevel(logging.INFO)


FrameworkName = Literal["poseidon", "pandexo", "vulcan", "photochem"]


class DocumentationRequest(BaseModel):
    framework: FrameworkName = Field(
        description=(
            "Framework key to read docs from. "
            "Allowed: poseidon, pandexo, vulcan, photochem."
        )
    )
    document_id: str = Field(
        description=(
            "Markdown document to read: filename with or without the .md suffix "
            "(for example: transmission_clouds or transmission_clouds.md)."
        )
    )


class FrameworkBatchRequest(BaseModel):
    framework: FrameworkName = Field(
        description="Framework key shared by this document group."
    )
    document_ids: list[str] = Field(
        min_length=1,
        description=(
            "List of document IDs for this framework. Each entry accepts file name "
            "with or without .md suffix."
        ),
    )


mcp = FastMCP("denario-docs")


def _normalize_requests(
    framework: FrameworkName | None,
    document_id: str | None,
    requests: list[FrameworkBatchRequest | dict] | None,
) -> list[DocumentationRequest]:
    normalized: list[DocumentationRequest] = []
    if requests:
        for req in requests:
            batch = req if isinstance(req, FrameworkBatchRequest) else FrameworkBatchRequest.model_validate(req)
            for doc_id in batch.document_ids:
                normalized.append(DocumentationRequest(framework=batch.framework, document_id=doc_id))

    if framework is not None or document_id is not None:
        if framework is None or document_id is None:
            raise ValueError(
                "When using single-request mode, both framework and document_id are required."
            )
        normalized.append(
            DocumentationRequest(framework=framework, document_id=document_id)
        )

    if not normalized:
        raise ValueError(
            "Provide either `requests` as grouped batch input or both `framework` and `document_id`."
        )

    return normalized


@mcp.tool()
def read_framework_documentation(
    framework: FrameworkName | None = None,
    document_id: str | None = None,
    requests: list[FrameworkBatchRequest | dict] | None = None,
    include_catalog: bool = False,
    metadata_only: bool = False,
) -> dict:
    """Read one or many framework documentation markdown files in one tool call.

    Each document_id may include the .md suffix or omit it (case-insensitive when present).

    Single mode:
    - framework + document_id

    Batch mode:
    - requests=[{framework, document_ids:[...]}, ...]

    Optional controls:
    - include_catalog=True to append full framework metadata.
    - metadata_only=True to return source metadata without full markdown bodies.
    """

    normalized_requests = _normalize_requests(framework, document_id, requests)
    items: list[dict] = []

    for req in normalized_requests:
        entry: dict = {
            "framework": req.framework,
            "document_id": req.document_id,
        }
        try:
            content, source_path = read_document(req.framework, req.document_id)
            entry["found"] = True
            entry["source_path"] = str(source_path)
            entry["content_chars"] = len(content)
            if not metadata_only:
                entry["content"] = content
        except CatalogError as exc:
            entry["found"] = False
            entry["error"] = str(exc)
        except Exception as exc:  # noqa: BLE001 - ensure per-item isolation
            logger.exception("Unexpected docs read error for %s/%s", req.framework, req.document_id)
            entry["found"] = False
            entry["error"] = f"Unexpected error: {exc}"
        items.append(entry)

    response = {
        "tool": "read_framework_documentation",
        "requested": len(normalized_requests),
        "resolved": sum(1 for item in items if item.get("found")),
        "metadata_only": metadata_only,
        "items": items,
    }
    if include_catalog:
        response["frameworks"] = framework_manifest()
    return response


@mcp.tool()
def list_framework_documents(framework: FrameworkName | None = None) -> dict:
    """List framework documentation IDs and summary-first entrypoints.

    If `framework` is omitted, returns the metadata for all frameworks.
    """

    if framework is None:
        return {
            "tool": "list_framework_documents",
            "frameworks": framework_manifest(),
        }
    return {
        "tool": "list_framework_documents",
        "framework": framework,
        "metadata": list_document_metadata(framework),
    }

def main() -> None:
    logger.info("Starting denario-docs MCP server on stdio.")
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()

