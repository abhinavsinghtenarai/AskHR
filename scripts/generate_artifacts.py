#!/usr/bin/env python3
"""Generate test artifacts for the Ask HR project.

Currently creates:
  client/policies/global/leave-overview-2023.pdf
    — the superseded 2023 leave policy (PDF format, used to test
      that the system correctly defers to 2026 country-specific policies)

Run from the repo root:
  python scripts/generate_artifacts.py
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _make_pdf(text_lines: list[str]) -> bytes:
    """Generate a minimal but valid PDF/1.4 document from plain text lines.

    No external dependencies — uses raw PDF syntax.
    Supports ASCII + Latin-1 characters only (suitable for policy text).
    """
    def _escape(s: str) -> str:
        return (
            s.replace("\\", "\\\\")
             .replace("(", "\\(")
             .replace(")", "\\)")
             .replace("\r", "")
        )

    # Build page content stream
    ops: list[str] = ["BT", "/F1 10 Tf", "50 740 Td", "13 TL"]
    for line in text_lines:
        # Word-wrap at ~95 chars
        while len(line) > 95:
            cut = line.rfind(" ", 0, 95)
            if cut == -1:
                cut = 95
            ops.append(f"({_escape(line[:cut])}) Tj T*")
            line = line[cut:].lstrip()
        ops.append(f"({_escape(line)}) Tj T*")
    ops.append("ET")

    stream_bytes = "\n".join(ops).encode("latin-1", errors="replace")
    stream_len = len(stream_bytes)

    # Build objects dict
    obj: dict[int, bytes] = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        2: b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        3: (
            b"<< /Type /Page /Parent 2 0 R "
            b"/MediaBox [0 0 612 792] "
            b"/Contents 4 0 R "
            b"/Resources << /Font << /F1 5 0 R >> >> >>"
        ),
        4: (
            f"<< /Length {stream_len} >>\nstream\n".encode()
            + stream_bytes
            + b"\nendstream"
        ),
        5: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    }

    # Assemble body
    body = b"%PDF-1.4\n"
    offsets: dict[int, int] = {}
    for n in sorted(obj):
        offsets[n] = len(body)
        body += f"{n} 0 obj\n".encode() + obj[n] + b"\nendobj\n"

    # Cross-reference table
    xref_offset = len(body)
    n_obj = len(obj)
    xref_lines = [f"xref\n0 {n_obj + 1}\n", "0000000000 65535 f \n"]
    for i in range(1, n_obj + 1):
        xref_lines.append(f"{offsets[i]:010d} 00000 n \n")
    xref_bytes = "".join(xref_lines).encode()

    trailer = (
        f"trailer\n<< /Size {n_obj + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n"
    ).encode()

    return body + xref_bytes + trailer


def generate_leave_overview_2023_pdf(output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    lines = [
        "Corvane Industries",
        "Global Leave Overview — 2023",
        "SUPERSEDED: This document has been replaced by 2026 country-specific policies.",
        "",
        "NOTICE: This document was valid for the 2023 policy year.",
        "It has been superseded by the following 2026 country-specific leave policies:",
        "  - us/leave-policy.md (United States)",
        "  - in/leave-policy.md (India)",
        "  - de/leave-policy.md (Germany)",
        "Where any conflict exists, the 2026 country-specific policy takes precedence.",
        "",
        "1. Overview",
        "This document previously described global leave entitlements for all Corvane employees.",
        "As of 2026, leave policies are managed per country to reflect local labour law requirements.",
        "",
        "2. 2023 Summary (historical reference only)",
        "United States: 15 days annual leave, 10 days sick leave (2023 rates)",
        "India: 18 days earned leave, 7 days casual, 7 days sick (2023 rates)",
        "Germany: 28 days annual leave (2023 rates, now 30 days per 2026 policy)",
        "",
        "3. Changes in 2026",
        "Germany annual leave entitlement increased from 28 to 30 working days.",
        "India earned leave increased from 18 to 21 days per year.",
        "Carry-over rules have been updated for all countries — see country-specific policies.",
        "",
        "Document: global/leave-overview-2023.pdf",
        "Status: SUPERSEDED (do not rely on for current entitlements)",
        "Replaced by: 2026 country-specific leave policies",
    ]

    pdf_bytes = _make_pdf(lines)
    output_path.write_bytes(pdf_bytes)
    print(f"Generated: {output_path}")


if __name__ == "__main__":
    out = REPO_ROOT / "client" / "policies" / "global" / "leave-overview-2023.pdf"
    generate_leave_overview_2023_pdf(out)
    print("Done.")
    sys.exit(0)
