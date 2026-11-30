"""Regression tests for zero-result universal candidate recheck."""
import inspect
import unittest
from datetime import date

import ngo_grants_ai as ai
from catalog_universal_second_pass import broader_funded_activity_evidence

TODAY = date(2026, 11, 30)
PLAN = dict(
    title="Навчання", subject="лекції з догляду за здоров’ям зубів",
    activity="лекції з догляду за здоров’ям зубів", topic_groups=[["зуб"]],
    topic_synonyms=[], semantic_terms=[], query_anchors=[],
    audience="any", region_root="", regional_focus=False,
    applicant_required=False, source_query="лекції з догляду за здоров’ям зубів",
)
FACETS = {
    "audience": "nonprofit", "sectors": ["education", "medical"],
    "custom_sector": "", "detail": "лекції з догляду за здоров’ям зубів",
    "geo": "ukraine", "region": "", "applicant_role": "lead",
    "funding_format": "grant_only",
}
EDUCATION_GRANT = (
    "🎓 Грантова програма підтримки освіти в Україні.\n"
    "ЩО ПІДТРИМУЄТЬСЯ: фінансування проєктів проведення "
    "тренінгів та навчальних курсів для місцевих громад.\n"
    "ХТО МОЖЕ ПОДАВАТИСЯ: громадські організації.\n"
    "ГЕОГРАФІЯ: Україна.\n"
    "ДЕДЛАЙН: 31.12.2026.\n"
    "https://example.org/grants/education"
)


class UniversalSecondPassTest(unittest.TestCase):
    def test_broad_training_is_candidate_only(self):
        self.assertTrue(broader_funded_activity_evidence(
            EDUCATION_GRANT, "лекції з догляду за здоров’ям зубів"))

    def test_camouflage_materials_can_be_considered_provisionally(self):
        self.assertTrue(broader_funded_activity_evidence(
            "Грантова програма з підтримки проєктів.\n"
            "ЩО ПІДТРИМУЄТЬСЯ: фінансування проєктів виготовлення "
            "матеріалів для гуманітарних потреб.\n"
            "ХТО МОЖЕ ПОДАВАТИСЯ: громадські організації.",
            "Виготовлення засобів маскування"))

    def test_no_eligibility_section_shortcut(self):
        self.assertFalse(broader_funded_activity_evidence(
            "Грант на дослідження клімату.\n"
            "ХТО МОЖЕ ПОДАВАТИСЯ: викладачі освітніх курсів.",
            "навчальні тренінги для дітей"))

    def test_negative_funded_activity_not_positive(self):
        self.assertFalse(broader_funded_activity_evidence(
            "Грант на дослідження клімату.\n"
            "Не підтримуються навчальні тренінги.",
            "навчальні тренінги для дітей"))

    def test_general_sector_alone_not_enough(self):
        self.assertFalse(broader_funded_activity_evidence(
            "Соціальні та освітні ініціативи для всіх.",
            "лекції з догляду за здоров'ям зубів"))

    def test_non_grant_still_blocked_in_strict_mode(self):
        self.assertFalse(ai.grant_only_eligible(
            "Менторська програма для тренерів.", FACETS))

    def test_rank_second_pass_contains_funded_but_unconfirmed_niche(self):
        sample = {"id": 991177, "text": EDUCATION_GRANT}
        qa = {}
        plan = dict(PLAN, facets=FACETS)
        rows = ai.rank_posts(
            [sample], "лекції з догляду за здоров’ям зубів",
            plan, now=TODAY, facets=FACETS, diagnostics=qa,
            universal_second_pass=True)
        self.assertEqual([991177], [x["id"] for x in rows])
        self.assertTrue(rows[0]["_universal_second_pass"])
        self.assertIn("Ширша програма", rows[0]["_conditional_reason"])

    def test_zero_result_retry_is_not_all_queries_unconditionally(self):
        src = inspect.getsource(ai.make_one_catalog)
        self.assertIn("if not ranked:", src)
        self.assertIn("universal_second_pass=True", src)
        self.assertIn("keywords['universal_second_pass']", src)
        self.assertIn("SEARCH_ENGINE_VERSION", src)

    def test_reviewer_cannot_promote_fallback_to_direct(self):
        src = inspect.getsource(ai.ai_classify)
        self.assertIn("row.get('_universal_second_pass')", src)
        self.assertIn("level_actual = 'conditional'", src)


if __name__ == "__main__":
    unittest.main()
