"""No-side-effect catalogue partitioning for the v5.9 preview.

Only validated, reviewed candidate rows may enter this helper. It does not
search the archive, send Telegram messages, or alter the stored order queue.
"""
from __future__ import annotations

from datetime import date, datetime
from catalog_documentary_precision import documentary_film_support
from catalog_grant_only_gate import grant_only_eligible
from catalog_guard_v57 import quality_status
from catalog_topic_funding_fit import project_activity_fit, explicit_grant_request
from catalog_precision_guard import supports_explicit_open_applicants, same_grant_round
from catalog_quality_v60 import (effective_entry_deadline, same_day_deadline_expired,
                                 qualification_warnings, opportunity_kind,
                                 funding_profile, open_for_new_applicants,
                                 institutional_application_dependency,
                                 consortium_application_dependency,
                                 specialized_ngo_dependency,
                                 insufficient_archive_source,
                                 urgent_deadline_note,
                                 missing_actionable_source)


def partition_reviewed_rows(rows: list[dict], facets: dict | None,
                            *, as_of: date, as_of_dt: datetime | None = None) -> tuple[list[dict], list[dict]]:
    """Return (direct, conditional); reject expired and unverifiable calls.

    The historical AI tier cannot upgrade a guard-level conditional to direct.
    Conditional rows must carry a user-facing verification reason.
    """
    direct, conditional = [], []
    seen = set()
    accepted: list[dict] = []
    for original in rows:
        row = dict(original)
        ident = row.get("id")
        if not open_for_new_applicants(row.get("text") or "", as_of):
            continue
        if ident in seen:
            continue
        seen.add(ident)
        deadline_raw = row.get("_deadline")
        try:
            deadline = date.fromisoformat(deadline_raw) if deadline_raw else None
        except (ValueError, TypeError):
            continue
        deadline = effective_entry_deadline(row.get("text") or "", deadline)
        if deadline is not None:
            row["_deadline"] = deadline.isoformat()
        if deadline is None and not row.get("_rolling"):
            continue
        if deadline is not None and deadline < as_of:
            continue
        if same_day_deadline_expired(row.get("text") or "", deadline, as_of_dt):
            continue
        urgency = urgent_deadline_note(deadline, as_of)
        if urgency:
            previous_note = str(row.get("_deadline_note") or "").strip()
            row["_deadline_note"] = " ".join(
                part for part in (urgency, previous_note) if part)
        # The same programme must never appear in both direct and conditional PDFs.
        if any(same_grant_round(row, previous) for previous in accepted):
            continue
        if facets is not None and not supports_explicit_open_applicants(
                row.get("text") or "", facets.get("detail") or ""):
            continue
        topic_fit, topic_explanation = project_activity_fit(row.get("text") or "", facets)
        if topic_fit == "reject":
            continue
        # Last-line safeguard: AI and candidate retrieval must not turn
        # archival/historical 'documents' into documentary film funding.
        if facets is not None:
            subject = facets.get("detail") or facets.get("custom_sector") or ""
            from ngo_grants_ai import documentary_request
            if documentary_request(subject) and not documentary_film_support(
                    row.get("text") or ""):
                continue
        # Hard funding gate: do not publish a non-grant or an unverified
        # funding mechanism even in the conditional grant-only PDF.
        if not grant_only_eligible(row.get("text") or "", facets):
            continue
        guard = quality_status(row.get("text") or "", facets) if facets is not None else "direct"
        if guard == "reject":
            continue
        level = row.get("_relevance")
        if level not in ("direct", "conditional"):
            continue
        if guard == "conditional" and level == "direct":
            level = "conditional"
        kind, kind_label = opportunity_kind(row.get("text") or "")
        support_kind, support_label, support_warnings = funding_profile(
            row.get("text") or "")
        row["_opportunity_type"] = kind
        row["_opportunity_label"] = kind_label
        row["_support_type"] = support_kind
        row["_support_label"] = support_label
        if kind == "conference_cfp" and facets and facets.get("funding_format") == "grant_only":
            continue
        # The user's explicit request for a grant cannot be satisfied by
        # potential partnerships, a paid exhibition or a prize alone, even
        # when the menu's broad funding_format is "any".
        if explicit_grant_request(facets) and support_kind in (
                "partnership_eoi", "open_call", "award", "scholarship",
                "fellowship", "residency"):
            continue
        if facets and facets.get("funding_format") == "grant_only" and (
                support_kind in ("partnership_eoi", "advertising_credit")):
            continue
        # A funding-only request cannot receive an exhibition or paid open call
        # without affirmative project-grant evidence.
        if (facets and facets.get("funding_format") == "grant_only"
                and support_kind in ("open_call", "award", "scholarship",
                                     "fellowship", "residency")):
            # These are valuable for the "any opportunity" menu, but a prize,
            # study stipend or non-cash exhibition is not a project grant.
            continue
        warnings = qualification_warnings(row.get("text") or "", facets)
        # Being a qualified artist, PhD candidate or student is an eligibility
        # requirement, NOT a change in the legal right to apply personally.
        # Keep qualification warnings visible without forcing CONDITIONAL.
        previous_warning = str(row.get("_funding_warning") or "").strip()
        information = " ".join(support_warnings + warnings)
        row["_funding_warning"] = " ".join(
            x for x in (previous_warning, information) if x)
        mandatory_partner = institutional_application_dependency(row.get("text") or "")
        consortium_required = consortium_application_dependency(row.get("text") or "", facets)
        specialization_required = specialized_ngo_dependency(row.get("text") or "", facets)
        source_missing = (missing_actionable_source(row.get("text") or "")
                          or insufficient_archive_source(row.get("text") or ""))
        # Grant-shaped noncash benefits and broad programmes that merely
        # *might* allow a specific project must not be called a direct match.
        noncash_grant_request = (explicit_grant_request(facets)
                                 and support_kind == "advertising_credit")
        if topic_fit == "conditional" or noncash_grant_request:
            level = "conditional"
            prior = str(row.get("_conditional_reason") or "").strip()
            detail = (
                "Рекламний кредит замість грошового гранту; "
                "не фінансує витрати на реалізацію проєкту."
                if noncash_grant_request else topic_explanation)
            if detail and detail not in prior:
                row["_conditional_reason"] = " ".join(
                    fragment for fragment in (prior, detail) if fragment)
        # An unknown support mechanism may not be advertised as a direct
        # match even if the broad menu accepts non-grant opportunities.
        funding_unconfirmed = support_kind == "other"
        if (kind == "conference_cfp" or mandatory_partner or consortium_required
                or specialization_required or source_missing or funding_unconfirmed):
            level = "conditional"
            previous_reason = str(row.get("_conditional_reason") or "").strip()
            reasons = [
                kind_label if kind == "conference_cfp" else "",
                mandatory_partner,
                consortium_required,
                specialization_required,
                ("Формат підтримки/фінансування не встановлено.")
                if funding_unconfirmed else "",
                ("Недостатньо першоджерел або дієвого посилання для перевірки умов заявки; "
                 "перевірте офіційні правила організатора.")
                if source_missing else "",
            ]
            row["_conditional_reason"] = " ".join(
                x for x in (previous_reason, *reasons) if x
            )
        accepted.append(row)
        row["_relevance"] = level
        if level == "direct":
            direct.append(row)
        else:
            reason = str(row.get("_conditional_reason") or "").strip()
            if not reason:
                reason = (
                    "Не всі умови участі або відповідність конкретної цільової "
                    "групи підтверджені. Перевірте правила до подання."
                )
            row["_conditional_reason"] = reason
            conditional.append(row)
    return direct, conditional
