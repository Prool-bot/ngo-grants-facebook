"""Conservative funded-activity validation for subscriber catalogue requests.

A free-form project *goal* is not interchangeable with a broad sector tag.
Keep the check independent of the LLM and of the catalogue publisher.
Only explicitly supported, narrow intents receive hard semantic gates.
"""
from __future__ import annotations

import re
import unicodedata

from catalog_grant_only_gate import funding_evidence


_ADVOCACY_REQUEST = re.compile(
    r"адвокаці\w*|адвокатуванн\w*|\badvocacy\b|"
    r"громадськ\w*\s+нагляд|policy\s+advocacy", re.I
)
_ADVOCACY_ACTIVITY = re.compile(
    r"адвокаці\w*|адвокатуванн\w*|\badvocacy\b|"
    r"громадськ\w*\s+нагляд|громадськ\w*\s+контрол\w*|"
    r"policy\s+advocacy|кампані\w*\s+з\s+вплив\w*\s+на\s+політик\w*",
    re.I
)
_YOUTH_REQUEST = re.compile(
    r"молодіжн\w*|молод\w*\s+ініціатив\w*|"
    r"молод\w*\s+проєкт\w*|\byouth\b", re.I
)
_YOUTH_PURPOSE = re.compile(
    r"молодіжн\w*|молод\w*|\byouth\b|"
    r"підлітк\w*|\badolescents?\b", re.I
)
_GRANT_REQUEST = re.compile(
    r"^\s*(?:грант\w*|мікрогрант\w*|фінансуванн\w*)\b", re.I
)
_RESTRICTED_ADVOCACY = re.compile(
    r"(?:прив.язк\w*\s+до\s+(?:конкретн\w*\s+)?мирн\w*\s+процес\w*|"
    r"через\s+(?:міжнародн\w*\s+)?партнерськ\w*\s+ngo|"
    r"обов.язков\w*\s+партнерств\w*\s+з\s+міжнародн\w*|"
    r"specific\s+peace\s+process)", re.I
)
_HEADER_APPLICANTS = re.compile(
    r"^(?:хто\s+може|хто\s+пода|заявник\w*|учасник\w*|"
    r"eligible\s+applicants|who\s+can\s+apply)", re.I
)
_HEADER_POSITIVE = re.compile(
    r"^(?:що\s+підтриму|що\s+фінансу|суть\s+конкурс\w*|"
    r"основн\w*\s+напрям\w*|пріоритетн\w*\s+напрям\w*|"
    r"допустим\w*\s+напрям\w*|мета\s+програм\w*|"
    r"funded\s+activities|supported\s+projects?|"
    r"eligible\s+activities)", re.I
)
_HEADER_END = re.compile(
    r"^(?:географія|дедлайн|дата|як\s+подат|"
    r"офіційн\w*\s+(?:сторінк\w*|умов\w*)|"
    r"посилання|контакт\w*|who\s+can\s+apply|"
    r"how\s+to\s+apply|deadline|geography)", re.I
)
_NEGATIVE = re.compile(
    r"^(?:не\s+підтриму\w*|не\s+фінансу\w*|"
    r"не\s+підход\w*|виключ\w*|"
    r"not\s+(?:supported|funded|eligible)|ineligible)", re.I
)


def _positive_project_scope(post: str) -> str:
    raw = unicodedata.normalize("NFKC", str(post or "")).casefold()
    raw = re.sub(r"https?://\S+|#[^\s]+", " ", raw)
    lines: list[str] = []
    in_scope = True
    for original in raw.splitlines():
        line = re.sub(r"^[^\w]+", "", original).strip()
        if not line:
            continue
        if _NEGATIVE.match(line) or _HEADER_APPLICANTS.match(line) or _HEADER_END.match(line):
            in_scope = False
            continue
        if _HEADER_POSITIVE.match(line):
            in_scope = True
        if in_scope:
            lines.append(line)
    return "\n".join(lines)[:5500]


def explicit_grant_request(facets: dict | None) -> bool:
    return bool(facets and _GRANT_REQUEST.search(str(facets.get("detail") or "")))


def project_activity_fit(post: str, facets: dict | None) -> tuple[str, str]:
    """Return ('direct'|'conditional'|'reject', source-based explanation).

    This is a *targeted* check, not a replacement for the full AI relevance
    assessment. For unspecified intents, preserve the legacy classification.
    """
    if not facets:
        return "direct", ""
    detail = unicodedata.normalize(
        "NFKC", str(facets.get("detail") or "")).casefold()
    custom = unicodedata.normalize(
        "NFKC", str(facets.get("custom_sector") or "")).casefold()
    scope = _positive_project_scope(post)
    if _ADVOCACY_REQUEST.search(detail):
        if not _ADVOCACY_ACTIVITY.search(scope):
            return "reject", "Програма не фінансує адвокаційну діяльність."
        if _RESTRICTED_ADVOCACY.search(post):
            return (
                "conditional",
                "Адвокаційна діяльність обмежена спеціальним контекстом "
                "(наприклад, конкретним мирним процесом або партнерством)."
            )
        return "direct", ""
    if _YOUTH_REQUEST.search(detail + " " + custom):
        # A broad social or scaling grant is not by itself a *direct*
        # youth-initiative opportunity. Keep a potentially adaptable genuine
        # project grant as conditional rather than inventing youth eligibility.
        if not _YOUTH_PURPOSE.search(scope):
            if funding_evidence(post)[0]:
                return (
                    "conditional",
                    "Фінансування саме молодіжної ініціативи не підтверджене "
                    "описом конкурсу; уточніть допустиму цільову групу."
                )
            return "reject", "Не підтверджено фінансування молодіжних ініціатив."
    return "direct", ""
