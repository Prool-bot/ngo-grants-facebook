"""Validate apparent contradictions in structured catalog requests.

The free-text field is a project *topic*, not an override for the explicitly
selected applicant category. Detect only unmistakable applicant-only phrases.
No personal identifiers, calls or side effects.
"""
from __future__ import annotations

import re
import unicodedata

_ONLY_PERSON = re.compile(
    r"^(?:фіз(?:ична|ичн\w*)?\s*особ\w*|фіз\s*особа|"
    r"individual|individual\s+applicant|private\s+person|"
    r"приватн\w*\s+особ\w*)\s*[.!?]*$", re.I
)
_ONLY_COMPANY = re.compile(
    r"^(?:юридичн\w*\s+особ\w*|комерційн\w*\s+організаці\w*|"
    r"\bфоп\b|\bпідприєм\w*|\bкомпані\w*|"
    r"business|company|commercial\s+organization)\s*[.!?]*$", re.I
)
_ONLY_NGO = re.compile(
    r"^(?:\bго\b|\bнго\b|\bngo\b|"
    r"громадськ\w*\s+організаці\w*|"
    r"благодійн\w*\s+фонд\w*|"
    r"некомерційн\w*\s+організаці\w*|nonprofit)\s*[.!?]*$", re.I
)


def applicant_parameter_conflict(facets: dict | None) -> str:
    if not isinstance(facets, dict):
        return ""
    topic = unicodedata.normalize(
        "NFKC", str(facets.get("detail") or "")).casefold().strip()
    category = str(facets.get("audience") or "")
    if not topic or category in ("", "all"):
        return ""
    if _ONLY_PERSON.fullmatch(topic) and category != "individual":
        return "У темі зазначено фізичну особу, але в меню вибрано інший тип заявника."
    if _ONLY_COMPANY.fullmatch(topic) and category != "commercial":
        return "У темі зазначено бізнес/ФОП, але в меню вибрано інший тип заявника."
    if _ONLY_NGO.fullmatch(topic) and category != "nonprofit":
        return "У темі зазначено ГО, але в меню вибрано інший тип заявника."
    return ""
