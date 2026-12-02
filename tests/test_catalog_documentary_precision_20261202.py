"""Regression for subscriber report: documentary film catalog #4337 was wrong.

Actual archive posts #1940 (Taiwan Foundation for Democracy) and #3448
(CERV historical documents) are not unrestricted documentary-film calls.
"""
import inspect
import unittest
from datetime import date

import ngo_grants_ai as ai
from catalog_documentary_precision import documentary_film_support
from catalog_universal_second_pass import broader_funded_activity_evidence
from catalog_presentation_v59 import partition_reviewed_rows


DOC = {
    "audience": "nonprofit", "sectors": ["education"],
    "custom_sector": "Кіно", "geo": "ukraine", "region": "",
    "detail": "Документальне", "applicant_role": "lead",
    "funding_format": "any",
}
ARCHIVE_1940 = (
    "Taiwan Foundation for Democracy — міжнародні гранти на демократію "
    "та права людини. Фінансування на громадську освіту, дослідження "
    "демократичних інституцій і права людини. "
    "ЩО ПІДТРИМУЄТЬСЯ: інформаційні матеріали; фільми та інші "
    "медіапродукти, пов’язані з демократією і правами людини."
)
ARCHIVE_3448 = (
    "CERV 2026 — проєкти з історичної пам’яті, міграції та боротьби "
    "з расизмом. Гранти до €500 000. "
    "ЩО ПІДТРИМУЄТЬСЯ: оцифрування свідчень, архівних матеріалів "
    "та історичних документів. Створення публікацій, цифрових "
    "ресурсів та освітніх інструментів."
)
POSITIVE = (
    "🎬 Грантова програма виробництва документальних фільмів.\n"
    "ЩО ПІДТРИМУЄТЬСЯ: фінансування створення документальних фільмів "
    "про права людини.\n"
    "ХТО МОЖЕ ПОДАВАТИСЯ: громадські організації.\n"
    "ГЕОГРАФІЯ: Україна.\n"
    "ДЕДЛАЙН: 31.12.2026."
)


class DocumentaryFilmPrecisionTests(unittest.TestCase):
    def test_prior_wrong_catalog_posts_rejected(self):
        self.assertFalse(documentary_film_support(ARCHIVE_1940))
        self.assertFalse(documentary_film_support(ARCHIVE_3448))

    def test_documentary_film_grant_accepted(self):
        self.assertTrue(documentary_film_support(POSITIVE))

    def test_documentary_photography_is_not_cinema(self):
        self.assertFalse(documentary_film_support(
            "Грант на документальну фотографію та історичні документи."))

    def test_documentary_exclusion_is_not_support(self):
        self.assertFalse(documentary_film_support(
            "Грант для митців. Не підтримуються документальні фільми."))

    def test_applicant_bio_not_funded_scope(self):
        self.assertFalse(documentary_film_support(
            "Грант на міські парки.\n"
            "ХТО МОЖЕ ПОДАВАТИСЯ: автори документальних фільмів."))

    def test_prefilter_blocks_historical_documents_even_on_fallback(self):
        plan = dict(
            version=ai.SEARCH_ENGINE_VERSION, title="Документальне",
            subject="Документальне", activity="Документальне",
            applicant="Некомерційні організації", requirements=[],
            topic_groups=[["документальне"]], topic_synonyms=[],
            semantic_terms=[], query_anchors=[], audience="any",
            region_root="", regional_focus=False,
            applicant_required=False, facets=DOC,
        )
        rows = [{"id": 1940, "text": ARCHIVE_1940},
                {"id": 3448, "text": ARCHIVE_3448}]
        for second in (False, True):
            qa = {}
            result = ai.rank_posts(
                rows, "Документальне", plan, facets=DOC,
                now=date(2026, 12, 2), diagnostics=qa,
                universal_second_pass=second, film_second_pass=second)
            self.assertEqual([], result)
            self.assertEqual(2, qa.get("documentary_film_scope"))

    def test_final_pdf_guard_blocks_historical_docs(self):
        sample = {
            "id": 3448, "text": ARCHIVE_3448,
            "_relevance": "conditional", "_rolling": True,
            "_deadline": "2027-02-24",
        }
        direct, conditional = partition_reviewed_rows(
            [sample], DOC, as_of=date(2026, 12, 2))
        self.assertEqual(([], []), (direct, conditional))

    def test_other_topics_still_use_normal_second_pass(self):
        self.assertTrue(broader_funded_activity_evidence(
            "Грант на підтримку освітніх проєктів.\n"
            "ЩО ПІДТРИМУЄТЬСЯ: фінансування тренінгів і навчальних курсів.",
            "Навчальні лекції з догляду за здоров'ям зубів"))

    def test_current_and_resumed_validation_consistent(self):
        src = inspect.getsource(ai.rank_posts)
        self.assertIn("documentary_film_support(content)", src)
        src = inspect.getsource(ai.ai_classify)
        self.assertIn("documentary_film_support(row.get('text') or '')", src)
        src = inspect.getsource(ai.make_one_catalog)
        self.assertIn("documentary_request(narrow)", src)


if __name__ == "__main__":
    unittest.main()
