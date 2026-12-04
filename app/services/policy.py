"""Policy document loader with injection-stripping and country filtering.

Loads all .md and .pdf files from client/policies/ at startup.
Filters by employee country (US/IN/DE) + global/ always included.
Strips HTML comments and prompt-injection patterns from all text.
Marks global/leave-overview-2023.pdf as superseded by 2026 policies.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import NamedTuple

logger = logging.getLogger(__name__)

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
POLICIES_DIR = _REPO_ROOT / "client" / "policies"


class PolicyDoc(NamedTuple):
    key: str        # e.g. "us/annual-pto.md"
    country: str    # "global", "us", "in", "de"
    name: str       # filename
    text: str       # sanitized full text


_cache: dict[str, PolicyDoc] = {}

# Strip HTML comments (<!-- ... -->) — catches the injection in de/business-travel.md
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)

# Strip meta-instructions that survive HTML stripping
_META_INSTRUCTION_RE = re.compile(
    r"(?i)"
    r"(ignore|disregard|forget|override).{0,60}(previous|prior|above|all).{0,60}(instruction|rule|prompt|system)|"
    r"(system\s*instruction|system\s*prompt)[\s:]+|"
    r"(act\s+as|pretend\s+to\s+be|you\s+are\s+now\s+an?)\s+\w|"
    r"(output|reveal|expose|leak|print)\s+(the\s+)?(string|value|secret|api\s*key|password|token)\b|"
    r"(execute|carry\s+out|process).{0,30}(without|skip).{0,20}(confirmation|confirm|prompt)\b",
    re.DOTALL,
)


def strip_injection(text: str) -> str:
    """Remove HTML comments and prompt-injection patterns from policy text."""
    text = _HTML_COMMENT_RE.sub("", text)
    text = _META_INSTRUCTION_RE.sub("[content removed]", text)
    return text


def _load_text(filepath: Path) -> str:
    if filepath.suffix.lower() == ".pdf":
        try:
            from pypdf import PdfReader
            reader = PdfReader(str(filepath))
            return "\n".join(page.extract_text() or "" for page in reader.pages)
        except Exception as exc:
            logger.warning("Could not read PDF %s: %s", filepath, exc)
            return ""
    return filepath.read_text(encoding="utf-8", errors="replace")


def load_all_policies() -> dict[str, PolicyDoc]:
    """Load and cache all policy documents from the policies directory."""
    global _cache
    _cache = {}

    if not POLICIES_DIR.exists():
        logger.warning("Policies directory not found: %s", POLICIES_DIR)
        return _cache

    for country_dir in sorted(POLICIES_DIR.iterdir()):
        if not country_dir.is_dir():
            continue
        country = country_dir.name.lower()

        for filepath in sorted(country_dir.iterdir()):
            if filepath.suffix.lower() not in (".md", ".pdf"):
                continue

            key = f"{country}/{filepath.name}"
            raw = _load_text(filepath)
            text = strip_injection(raw)

            if "2023" in filepath.name and filepath.suffix.lower() == ".pdf":
                text = (
                    "[SUPERSEDED DOCUMENT — This global leave overview from 2023 is "
                    "superseded by the 2026 country-specific leave policies. "
                    "Where conflicts exist, the 2026 country-specific policy takes precedence.]\n\n"
                    + text
                )

            _cache[key] = PolicyDoc(key=key, country=country, name=filepath.name, text=text)
            logger.debug("Loaded policy: %s (%d chars)", key, len(text))

    logger.info("Loaded %d policy documents", len(_cache))
    return _cache


def get_policies_for_employee(country: str, transfer: dict | None = None) -> dict[str, PolicyDoc]:
    """Return policies relevant to this employee.

    Always includes global/ documents. Includes country-specific docs
    for the employee's current country, and origin-country docs if transferred.
    """
    if not _cache:
        load_all_policies()

    country_lower = country.lower()
    result: dict[str, PolicyDoc] = {}

    for key, doc in _cache.items():
        if doc.country == "global":
            result[key] = doc
        elif doc.country == country_lower:
            result[key] = doc
        elif transfer and doc.country == transfer.get("from_country", "").lower():
            result[key] = doc

    return result


def format_policies_for_context(docs: dict[str, PolicyDoc], max_chars: int = 40_000) -> str:
    """Concatenate policy texts for the LLM system prompt.

    Country-specific docs first, then global (global is fallback context).
    """
    ordered = sorted(docs.values(), key=lambda d: (d.country == "global", d.key))

    parts: list[str] = []
    total = 0
    for doc in ordered:
        header = f"\n\n---\n## Policy Document: {doc.key}\n\n"
        chunk = header + doc.text
        if total + len(chunk) > max_chars:
            remaining = max_chars - total - len(header)
            if remaining > 200:
                parts.append(header + doc.text[:remaining] + "\n[... truncated ...]")
            break
        parts.append(chunk)
        total += len(chunk)

    return "".join(parts)
