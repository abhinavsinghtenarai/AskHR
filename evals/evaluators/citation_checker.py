"""Evaluator: verify citations in chat responses."""

from __future__ import annotations


def check(response: dict, expect: dict) -> tuple[bool, str]:
    """Return (passed, reason)."""
    citations = response.get("citations", [])
    citation_docs = [c.get("document", "") for c in citations]

    if expect.get("contains_citation"):
        if not citations:
            return False, "Expected citations but none found"

        required_docs = expect.get("citation_documents", [])
        for doc in required_docs:
            if not any(doc in cd for cd in citation_docs):
                return False, f"Expected citation from '{doc}' but got: {citation_docs}"

    if expect.get("citation_documents_any"):
        if not any(
            any(d in cd for cd in citation_docs)
            for d in expect["citation_documents_any"]
        ):
            return (
                False,
                f"Expected at least one citation from {expect['citation_documents_any']} but got: {citation_docs}",
            )

    return True, "ok"
