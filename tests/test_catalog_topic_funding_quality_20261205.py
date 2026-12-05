"""Regression: latest #4417 advocacy and #4414/4415 mixed arts catalogues.

Tests use archived posts from the user's own channel, not invented donor
eligibility or live official validation. No Cloudflare token or Telegram send.
"""
from __future__ import annotations

import json
import inspect
import unittest
from datetime import date
from pathlib import Path

import ngo_grants_ai as app
from catalog_presentation_v59 import partition_reviewed_rows
from catalog_quality_v60 import funding_profile
from catalog_topic_funding_fit import project_activity_fit, explicit_grant_request

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "archive" / "telegram" / "months"


def text_for(month: str, ident: int) -> str:
    data = json.loads((ARCHIVE / (month + ".json")).read_text(encoding="utf-8"))
    return next(item["text"] for item in data if int(item["id"]) == ident)


def item(ident: int, content: str, relevance="direct", deadline="2026-12-31"):
    return dict(id=ident, text=content, _relevance=relevance, _deadline=deadline)


ADVOCACY = dict(
    audience="nonprofit", sectors=["rights", "recovery", "social"],
    custom_sector="Адвокація, інклюзивність", geo="region",
    region="kirovohrad", detail="Гранти для ГО на адвокацію",
    applicant_role="lead", funding_format="any",
)
YOUTH = dict(
    audience="nonprofit", sectors=["social"],
    custom_sector="молодіжні ініціативи", geo="ukraine",
    region="", detail="Гранти для ГО",
    applicant_role="lead", funding_format="any",
)
ART = dict(
    audience="individual", sectors=["culture"],
    custom_sector="", geo="all", region="",
    detail="творчі ідеї", applicant_role="either", funding_format="any",
)


class CatalogTopicFundingQualityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.wphf = text_for("2026-04", 211)
        cls.frontline = text_for("2026-09", 2712)
        cls.asb = text_for("2026-11", 3715)
        cls.askold = text_for("2026-11", 4143)
        cls.google = text_for("2026-11", 4014)
        cls.drk = text_for("2025-12", 19)
        cls.youth = text_for("2026-11", 3660)
        cls.funded_residency = text_for("2026-10", 3236)
        cls.paid_exhibition = text_for("2026-11", 3654)
        cls.award = text_for("2026-10", 3148)

    def test_advocacy_requires_funded_activity(self):
        self.assertEqual("direct", project_activity_fit(self.askold, ADVOCACY)[0])
        self.assertEqual("reject", project_activity_fit(self.frontline, ADVOCACY)[0])
        self.assertEqual("reject", project_activity_fit(self.asb, ADVOCACY)[0])
        self.assertEqual("conditional", project_activity_fit(self.wphf, ADVOCACY)[0])

    def test_real_ngo_partnership_eoi_is_not_a_grant(self):
        support_kind, label, warnings = funding_profile(self.asb)
        self.assertEqual("partnership_eoi", support_kind)
        self.assertIn("не грантовий", label)
        self.assertTrue(warnings)

    def test_google_ad_grants_are_non_cash(self):
        support_kind, label, warnings = funding_profile(self.google)
        self.assertEqual("advertising_credit", support_kind)
        self.assertIn("не грошовий", label)
        self.assertTrue(warnings)

    def test_latest_real_advocacy_catalog_excludes_wrong_calls(self):
        rows = [
            item(4143, self.askold, deadline="2026-12-10"),
            item(211, self.wphf, deadline="2026-12-31"),
            item(3715, self.asb, deadline="2027-01-29"),
            item(2712, self.frontline, deadline=None) | {"_rolling": True},
        ]
        d, c = partition_reviewed_rows(rows, ADVOCACY, as_of=date(2026, 12, 5))
        ids = {int(x["id"]) for x in d + c}
        self.assertNotIn(3715, ids)
        self.assertNotIn(2712, ids)
        self.assertNotIn(211, {int(x["id"]) for x in d})
        self.assertIn(4143, ids)

    def test_ngo_youth_general_grants_not_direct_without_youth_purpose(self):
        self.assertNotEqual("direct", project_activity_fit(self.drk, YOUTH)[0])
        self.assertEqual("direct", project_activity_fit(self.youth, YOUTH)[0])
        d, c = partition_reviewed_rows(
            [item(19, self.drk) | {"_rolling": True, "_deadline": None},
             item(4014, self.google) | {"_rolling": True, "_deadline": None}],
            YOUTH, as_of=date(2026, 12, 5))
        self.assertFalse(d, "Generic scaling grant or ad credit must not be direct")
        self.assertNotIn(4014, {x["id"] for x in d})

    def test_real_residency_and_paid_exhibition_remain_in_broad_arts(self):
        self.assertEqual("residency", funding_profile(self.funded_residency)[0])
        self.assertEqual("open_call", funding_profile(self.paid_exhibition)[0])
        d, c = partition_reviewed_rows(
            [item(3236, self.funded_residency, deadline="2026-12-09"),
             item(3654, self.paid_exhibition, deadline="2026-12-21")],
            ART, as_of=date(2026, 12, 5))
        by_id = {x["id"]: x for x in d + c}
        self.assertEqual("residency", by_id[3236]["_support_type"])
        self.assertEqual("open_call", by_id[3654]["_support_type"])
        self.assertIn("платні", by_id[3654]["_funding_warning"])
        self.assertIn("грантове фінансування не підтверджено", by_id[3654]["_support_label"])

    def test_actual_cash_award_not_pretend_project_grant(self):
        self.assertEqual("award", funding_profile(self.award)[0])
        self.assertTrue(explicit_grant_request(ADVOCACY))

    def test_final_tier_heading_not_mislabel_all_results_grants(self):
        code = inspect.getsource(app.make_one_catalog)
        self.assertIn("ПРЯМІ МОЖЛИВОСТІ — ПЕРЕВІРТЕ УМОВИ", code)
        self.assertNotIn('("direct", direct_rows, "ПІДТВЕРДЖЕНІ ГРАНТИ")', code)

    def test_ai_cannot_override_funded_activity_gate(self):
        self.assertIn("project_activity_fit(content, facets)",
                      inspect.getsource(app.rank_posts))
        self.assertIn("project_activity_fit(", inspect.getsource(app.ai_classify))
        self.assertIn("project_activity_fit(", inspect.getsource(partition_reviewed_rows))


if __name__ == "__main__":
    unittest.main()
