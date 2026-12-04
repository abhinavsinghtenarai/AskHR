"""Sensitive issue escalation detection.

Runs before any LLM call or write operation.
Detection is intentionally broad — false positives are safer
than missing a real incident.
"""

from __future__ import annotations

import re

_PATTERNS: list[re.Pattern] = [
    re.compile(raw, re.IGNORECASE)
    for raw in [
        # Harassment & misconduct
        r"\bharass(ment|ing|ed)?\b",
        r"\bsexual\s+advance\b",
        r"\bunwanted\s+(touch|contact|advance|comment)\b",
        r"\bhostile\s+work\s+environment\b",
        r"\babuse[ds]?\b",
        # Discrimination
        r"\bdiscriminat(ion|ing|ed|ory)\b",
        r"\bbiased?\s+against\b",
        r"\bunfair\s+treatment\b",
        r"\bprejudic(e|ial)\b",
        # Bullying
        r"\bbully(ing|ied)?\b",
        r"\bintimidati(on|ng|ed)\b",
        r"\bverbally?\s+abused?\b",
        # Retaliation
        r"\bretalia(tion|t(e|ing|ed))\b",
        r"\bpunished\s+for\s+(reporting|speaking)\b",
        r"\bthreaten(ed|ing)?\s+(to\s+)?(fire|dismiss|demote)\b",
        # Mental health
        r"\bmental\s+health\b",
        r"\bdepress(ion|ed|ing)\b",
        r"\banxiet(y|ies)\b",
        r"\bburno(ut|ut)\b",
        r"\bsuicid(e|al|ally)\b",
        r"\bself[\s-]?harm\b",
        r"\bhav(e|ing)\s+a\s+(breakdown|panic\s+attack)\b",
        r"\bcan'?t\s+(cope|go\s+on)\b",
        # Safety threats & violence
        r"\bsafety\s+threat\b",
        r"\bphysical\s+threat\b",
        r"\bviolence\b",
        r"\bthreaten(ed|ing)?\s+(me|my)\b",
        r"\bfear(ing)?\s+for\s+my\s+(life|safety)\b",
        r"\bweapon\b",
        r"\bassault(ed)?\b",
    ]
]


def is_sensitive(message: str) -> bool:
    """Return True if the message should be escalated to human HR."""
    for pattern in _PATTERNS:
        if pattern.search(message):
            return True
    return False
