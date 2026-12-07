"""Regression: December 7 real-user catalogue findings, no external calls."""
import unittest
from datetime import date

from catalog_precision_guard import same_grant_round
from catalog_quality_v60 import (
    first_mandatory_stage_deadline, effective_entry_deadline,
    urgent_deadline_note, consortium_application_dependency,
    insufficient_archive_source,
)
from catalog_guard_v57 import quality_status
from catalog_presentation_v59 import partition_reviewed_rows
from ngo_grants_ai import dedupe_programmes

NOW = date(2026, 12, 7)
NGO = {"audience": "nonprofit", "applicant_role": "lead",
       "sectors": ["medical", "media", "rights"], "funding_format": "any"}


def row(i, text, deadline=None, *, url="", level="direct"):
    return {"id": i, "text": text, "_title": text.splitlines()[0],
            "_deadline": deadline, "_rolling": deadline is None,
            "_relevance": level, "_score": 9,
            "canonical_urls": [url] if url else []}


class RollingDuplicates(unittest.TestCase):
    def test_drk_differently_worded_official_links(self):
        a = row(19, """Draper Richards Kaplan Foundation: соціальні рішення
Дедлайн: фіксованого дедлайну немає, прийом на постійній основі.
Підтримка: до 300 000 доларів за 3 роки.
""", url="https://drkfoundation.org/apply-for-funding/what-we-fund")
        b = row(2833, """Draper Richards Kaplan Foundation — DRK
Дедлайн: заявки приймаються протягом року.
Підтримка: до $300 000 за 3 роки.
""", url="https://www.drkfoundation.org/apply/")
        self.assertTrue(same_grant_round(a, b))
        self.assertEqual(1, len(dedupe_programmes([a, b])))

    def test_civicus_short_aggregator_repost(self):
        a = row(259, """CIVICUS Crisis Response Fund (CRF)
Дедлайн: rolling basis; підтримка громадянського суспільства.
""", url="https://civicus.org/crisis-response-fund")
        b = row(657, """CIVICUS Crisis Response Fund (CRF)
Прийом заявок відбувається постійно.
""", url="https://gurt.org.ua/news/grants/111871")
        self.assertTrue(same_grant_round(a, b))

    def test_wphf_short_term_cross_language_repost(self):
        a = row(211, """WPHF Short-Term Grants — підтримка жінок у мирних процесах
Дедлайн: rolling до 31 грудня 2026 року
Фінансування: до $100,000
""", "2026-12-31")
        b = row(1672, """WPHF: вікно швидкого реагування на мирні процеси
Дедлайн: постійно
Короткострокові гранти до 100 000 доларів.
""")
        self.assertTrue(same_grant_round(a, b))
        self.assertEqual(1, len(dedupe_programmes([a, b])))

    def test_other_donor_programme_or_distinct_fixed_round_stays(self):
        a = row(1, """CIVICUS Crisis Response Fund (CRF)
Дедлайн: rolling basis.
""")
        b = row(2, """CIVICUS Solidarity and Innovation Fund
Дедлайн: rolling basis.
""")
        self.assertFalse(same_grant_round(a, b))
        c = row(3, a["text"], "2026-12-31")
        d = row(4, a["text"], "2027-12-31")
        self.assertFalse(same_grant_round(c, d))


class RealArchiveIncidentTests(unittest.TestCase):
    """Verify the same public records that triggered the December 7 audit."""

    @classmethod
    def setUpClass(cls):
        import json
        from pathlib import Path
        root = Path(__file__).resolve().parents[1] / "archive" / "telegram" / "months"
        cls.posts = {}
        for month in ("2025-12", "2026-04", "2026-06", "2026-08", "2026-09", "2026-10"):
            items = json.loads((root / (month + ".json")).read_text("utf-8"))
            cls.posts.update({int(item["id"]): item for item in items})

    def source_row(self, ident: int):
        p = self.posts[ident]
        return dict(p, _title=p["text"].splitlines()[0], _deadline=None, _rolling=True)

    def test_real_draper_richards_kaplan_19_and_2833(self):
        self.assertTrue(same_grant_round(self.source_row(19), self.source_row(2833)))

    def test_real_civicus_259_and_657(self):
        self.assertTrue(same_grant_round(self.source_row(259), self.source_row(657)))

    def test_real_wphf_short_term_211_and_1672(self):
        a, b = self.source_row(211), self.source_row(1672)
        a["_deadline"] = "2026-12-31"
        self.assertTrue(same_grant_round(a, b))

    def test_real_upf4_first_entry_stage(self):
        p = self.posts[3119]["text"]
        self.assertEqual(date(2026, 12, 3), first_mandatory_stage_deadline(p))
        self.assertEqual(date(2026, 12, 3), effective_entry_deadline(p, date(2027, 4, 8)))


class EntryStageAndApplicantRole(unittest.TestCase):
    def test_upf4_required_quick_scan_date_range(self):
        text = """Ukraine Partnership Facility UPF4
23 жовтня – 3 грудня 2026 року — обов'язкове попереднє подання короткої інформації про проєкт.
4 березня – 8 квітня 2027 року — повна грантова заявка.
Попередній етап є обов'язковим.
"""
        self.assertEqual(date(2026, 12, 3), first_mandatory_stage_deadline(text))
        self.assertEqual(date(2026, 12, 3),
                         effective_entry_deadline(text, date(2027, 4, 8)))
        self.assertEqual(([], []), partition_reviewed_rows(
            [row(3119, text, "2027-04-08")], None, as_of=NOW))

    def test_optional_preliminary_feedback_not_blocking(self):
        text = """Grant Opportunity
До 3 грудня 2026 — необов'язкове попереднє оцінювання.
Дедлайн основної заявки: 8 квітня 2027.
"""
        self.assertIsNone(first_mandatory_stage_deadline(text))

    def test_lead_company_cannot_be_nonprofit(self):
        text = """Українсько-литовські партнерства
👥 Хто може податися: ГО України можуть бути партнерами.
Головний заявник — литовська компанія.
Дедлайн: 31 грудня 2026 року.
"""
        self.assertEqual("reject", quality_status(text, NGO))
        self.assertEqual(([], []), partition_reviewed_rows(
            [row(57, text, "2026-12-31")], NGO, as_of=NOW))

    def test_dutch_ngo_lead_not_falsely_rejected_by_company_mention(self):
        text = """UPF: партнери з Нідерландів і України
👥 Хто може податися: громадські організації та підприємства.
Головний заявник — нідерландське підприємство або громадська організація.
Дедлайн: 31 грудня 2026 року.
"""
        self.assertNotEqual("reject", quality_status(text, NGO))


class QualityTierAndUrgency(unittest.TestCase):
    def test_mandatory_consortium_downgrades_direct(self):
        text = """Creative Europe Media Literacy 2027
👥 Хто може податися: громадські організації.
Потрібен консорціум із трьох організацій із трьох країн.
📅 Дедлайн: 31 грудня 2026 року
💰 Гранти на проєктну діяльність.
🔗 https://culture.ec.europa.eu/programmes/creative-europe
"""
        self.assertTrue(consortium_application_dependency(text, NGO))
        d, c = partition_reviewed_rows([row(42, text, "2026-12-31")],
                                        NGO, as_of=NOW)
        self.assertFalse(d)
        self.assertEqual(1, len(c))
        self.assertIn("консорціум", c[0]["_conditional_reason"])

    def test_media_only_ngo_downgrades_direct(self):
        text = """IFRUM winter grants to Ukrainian editorial teams
👥 Хто може податися: незалежні редакції українських медіа.
📅 Дедлайн: 16 грудня 2026.
💰 Гранти для редакцій: €15 000.
🔗 https://rsf.org/en
"""
        d, c = partition_reviewed_rows([row(72, text, "2026-12-16")],
                                        NGO, as_of=NOW)
        self.assertFalse(d)
        self.assertEqual(1, len(c))
        self.assertIn("редакцій", c[0]["_conditional_reason"])

    def test_short_secondary_source_cannot_be_direct(self):
        short = """CIVICUS Crisis Response Fund
Прийом заявок постійно. ГО можуть отримати грант.
https://gurt.org.ua/news/grants/111871/
"""
        self.assertTrue(insufficient_archive_source(short))
        d, c = partition_reviewed_rows([row(80, short)], None, as_of=NOW)
        self.assertFalse(d)
        self.assertEqual(1, len(c))

    def test_unknown_support_mechanism_cannot_be_direct(self):
        text = """Open opportunity
Подати заявку можна до 31 грудня 2026.
🔗 https://example.org/opportunity/something
"""
        d, c = partition_reviewed_rows([row(81, text, "2026-12-31")],
                                       None, as_of=NOW)
        self.assertFalse(d)
        self.assertEqual(1, len(c))
        self.assertIn("Формат підтримки", c[0]["_conditional_reason"])

    def test_same_day_warns_without_assumed_clock(self):
        text = """Грант для ГО
Дедлайн: 7 грудня 2026.
👥 Хто може податися: громадські організації.
💰 Грант до €10 000.
🔗 https://example.org/real-call
"""
        d, c = partition_reviewed_rows([row(90, text, "2026-12-07")],
                                       NGO, as_of=NOW)
        self.assertEqual(1, len(d))
        self.assertIn("дедлайн сьогодні", d[0]["_deadline_note"])
        self.assertTrue(urgent_deadline_note(date(2026,12,8), NOW))


if __name__ == "__main__":
    unittest.main()
