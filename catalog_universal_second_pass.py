"""Evidence-bounded second pass for zero-result topical catalogue searches.

This function widens only the *candidate pool*. It does not establish the
funder's live deadline, applicant eligibility, financing or relevance.
No networking, model calls, ordering limits, or side effects.
"""
from __future__ import annotations

import re
import unicodedata

from catalog_guard_v57 import funded_scope

# An explicit positive programme/funded-activity statement, not a bare sector
# or donor name. Links, hashtags, exclusions and applicant lists cannot count.
_FUNDING = re.compile(
    r"(?:грант\w*|фінансуванн\w*|фінансу\w*|"
    r"підтримк\w*\s+(?:проєкт\w*|проект\w*|ініціатив\w*|"
    r"діяльност\w*|програм\w*)|"
    r"grant(?:s|\s+funding)?\b|project\s+funding|"
    r"fund(?:ed|ing)?\s+(?:projects?|initiatives?|activities)|"
    r"support\s+(?:for\s+)?(?:projects?|initiatives?))", re.I
)
_NEGATIVE = re.compile(
    r"(?:не\s+(?:фінансу\w*|підтриму\w*|допуска\w*)|"
    r"not\s+(?:funded|supported|eligible)|"
    r"excluded\s+activities|ineligible\s+activities)", re.I
)
_APPLICANT = re.compile(
    r"^(?:хто\s+може|хто\s+пода|заявник|учасник|"
    r"для\s+кого|eligible\s+applicants|who\s+can\s+apply)", re.I
)
_END = re.compile(
    r"^(?:географія|дедлайн|термін\s+подання|як\s+подат|"
    r"умови\s+участі|контакти|посилання|"
    r"geography|deadline|how\s+to\s+apply)", re.I
)
_REOPEN = re.compile(
    r"^(?:що\s+підтриму|що\s+фінансу|напрям\w*\s+підтрим|"
    r"мета\s+програми|фінансуванн|supported\s+activities|"
    r"funded\s+projects?|eligible\s+activities)", re.I
)
# Deliberately few ACTIVITY families, unrelated to applicant type. A user
# asking about a very narrow deliverable may receive broader *same-action*
# schemes for human review, never an automatically confirmed grant.
_ACTIONS = (
    (
        re.compile(r"навчанн\w*|навчальн\w*|лекці\w*|тренінг\w*|"
                   r"освіт\w*|education|training|workshop|lecture", re.I),
        re.compile(r"освіт\w*|навчанн\w*|тренінг\w*|курс\w*|"
                   r"підвищенн\w*\s+кваліфікац\w*|"
                   r"education|training|learning|capacity\s+building", re.I),
    ),
    (
        re.compile(r"виготовленн\w*|виробництв\w*|виробленн\w*|"
                   r"створенн\w*\s+(?:засоб\w*|матеріал\w*)|"
                   r"manufactur\w*|production", re.I),
        re.compile(r"виробництв\w*|виготовленн\w*|"
                   r"матеріал\w*|оснащенн\w*|обладнанн\w*|"
                   r"забезпеченн\w*\s+засоб\w*|"
                   r"manufactur\w*|production|supplies|equipment", re.I),
    ),
    (
        re.compile(r"наданн\w*\s+послуг\w*|соціальн\w*\s+послуг\w*|"
                   r"допомог\w*|підтримк\w*\s+люд\w*|"
                   r"service\s+delivery|assistance", re.I),
        re.compile(r"наданн\w*\s+послуг\w*|соціальн\w*\s+послуг\w*|"
                   r"гуманітарн\w*\s+допомог\w*|"
                   r"service\s+delivery|humanitarian\s+assistance", re.I),
    ),
)


def _positive_scope(post: str) -> str:
    text = unicodedata.normalize("NFKC", str(post or "")).casefold()
    text = re.sub(r"https?://\S+|#[^\s]+", " ", text)
    keep: list[str] = []
    active = True
    for original in text.splitlines():
        line = re.sub(r"^[^\w]+", "", original).strip()
        if not line:
            continue
        if _NEGATIVE.search(line) or _APPLICANT.match(line) or _END.match(line):
            active = False
            continue
        if _REOPEN.match(line):
            active = True
        if active:
            keep.append(line)
    return "\n".join(keep)[:4000]


def broader_funded_activity_evidence(post: str, detail: str) -> bool:
    """True only for a broader funded *activity*, never applicant/sector alone.

    This is candidate-level, not proof that the narrow proposal is supported.
    Such rows must be conditional and pass all other gates and AI review.
    """
    detail = unicodedata.normalize("NFKC", str(detail or "")).casefold().strip()
    if not detail:
        return False
    scope = _positive_scope(post)
    if not scope or not _FUNDING.search(scope):
        return False
    # Compound request guard: "employment of Ukrainian refugees" is an
    # activity AND beneficiary, not merely generic aid, organisational support
    # or economic empowerment. Never turn an unrelated unrestricted grant
    # into an employment/refugee opportunity.
    employment = re.search(
        r"працевлаштув\w*|зайнятост\w*|employment|job\s+placement", detail)
    refugees = re.search(
        r"біженц\w*|біженк\w*|переміщен\w*|refugees?|displaced", detail)
    if employment:
        if not re.search(
                r"працевлаштув\w*|працевлаштован\w*|зайнятост\w*|"
                r"employment|job\s+placement|job\s+matching|"
                r"livelihoods?\s+(?:for|support)", scope):
            return False
    if refugees:
        if not re.search(
                r"біженц\w*|біженк\w*|переміщен\w*|"
                r"refugees?|displaced|\bidps?\b", scope):
            return False
    # Check the same funded activity family. This avoids replacing e.g.
    # dental-care training with a dentistry prize or a health research paper.
    for query, funded in _ACTIONS:
        if query.search(detail) and funded.search(scope):
            return True
    # Otherwise require a distinctive user-derived topical term in the
    # positive scope. Do not match 'project', 'grant', 'development', etc.
    tokens = re.findall(r"[a-zа-яіїєґ]{5,}", detail)
    exclude = (
        "грант", "проєкт", "проект", "розвит", "створен", "підтрим",
        "фінанс", "програм", "можлив", "допомог", "участ", "організац",
    )
    anchors = [t[:5] for t in tokens if not t.startswith(exclude)]
    return bool(anchors and any(
        re.search(r"(?<!\w)" + re.escape(token) + r"\w*", scope)
        for token in anchors
    ))
