"""Strict source-backed evidence for documentary *film* opportunities.

Do not confuse documentary cinema with historical documents, archives,
documentary evidence, reporting or generic media-literacy programming.
This is an archive-level scope check, not real-time donor verification.
"""
from __future__ import annotations

import re
import unicodedata

# Specific filmmaking object, distinct from documentary materials/documents.
_DOC_FILM = re.compile(
    r"(?:документальн\w*\s+(?:кіно\w*|фільм\w*|стрічк\w*|"
    r"кінопроєкт\w*|кінопроект\w*|кінематограф\w*)|"
    r"(?:кіно\w*|фільм\w*|стрічк\w*)\s+документальн\w*|"
    r"докфільм\w*|доккіно\w*|документалістик\w*|"
    r"documentar(?:y|ies)\s+(?:film\w*|cinema|filmmak\w*|"
    r"production|movie\w*|project\w*)|"
    r"(?:film\w*|cinema|filmmak\w*)\s+(?:of\s+)?"
    r"documentar(?:y|ies))", re.I
)
_FUNDED = re.compile(
    r"(?:грант\w*|фінанс\w*|підтрим\w*|виробництв\w*|"
    r"створенн\w*|розробк\w*|зйомк\w*|"
    r"grant\w*|fund\w*|support\w*|production|develop\w*|"
    r"filmmak\w*)", re.I
)
_NEGATIVE = re.compile(
    r"(?:не\s+(?:фінансу\w*|підтриму\w*|допуска\w*)|"
    r"not\s+(?:funded|supported|eligible)|ineligible|"
    r"excluded\s+activities)", re.I
)
_APPLICANT_OR_FOOTER = re.compile(
    r"^(?:хто\s+може|хто\s+пода|заявник\w*|учасник\w*|"
    r"для\s+кого|географія|дедлайн|термін|як\s+подат|"
    r"посиланн\w*|eligible\s+applicants|who\s+can\s+apply|"
    r"geography|deadline|how\s+to\s+apply)", re.I
)
_POSITIVE_SECTION = re.compile(
    r"^(?:що\s+підтриму|що\s+фінансу|напрями\s+підтрим|"
    r"допустим\w*\s+(?:проєкт\w*|активност\w*|діяльност\w*)|"
    r"мета\s+програми|funded\s+(?:projects|activities)|"
    r"eligible\s+activities|supported\s+projects)", re.I
)


def documentary_film_support(post: str) -> bool:
    """A funded documentary-film purpose must appear in positive grant scope.

    Distinctive subject and a funding/creation signal must be in the
    announcement's introduction or supported-activity section, not a list of
    eligible *people*, commentary or a hashtag/URL.
    """
    raw = unicodedata.normalize("NFKC", str(post or ""))
    raw = re.sub(r"https?://\S+|#[^\s]+", " ", raw)
    sections: list[str] = []
    current: list[str] = []
    active = True
    for line in raw.splitlines():
        line = re.sub(r"^[^\w]+", "", line).strip()
        if not line:
            continue
        if _NEGATIVE.search(line) or _APPLICANT_OR_FOOTER.match(line):
            if current:
                sections.append(" ".join(current))
            current = []
            active = False
            continue
        if _POSITIVE_SECTION.match(line):
            if current:
                sections.append(" ".join(current))
            current = []
            active = True
        if active:
            current.append(line)
    if current:
        sections.append(" ".join(current))
    for scope in sections:
        # A generic grant footer plus a separate film-related biography is
        # not evidence that the grant funds film production.
        for match in _DOC_FILM.finditer(scope):
            near = scope[max(0, match.start()-180):match.end()+180]
            if _FUNDED.search(near):
                return True
    return False
