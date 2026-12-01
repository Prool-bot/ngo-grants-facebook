"""Quality safeguards: compound relevance, applicant conflict, AI audit."""
import inspect
import unittest

import ngo_grants_ai as app
from catalog_request_integrity import applicant_parameter_conflict
from catalog_universal_second_pass import broader_funded_activity_evidence


class CatalogPrecisionAuditTests(unittest.TestCase):
    def test_reject_broad_poverty_grant_for_refugee_employment(self):
        grant = (
            "💶 Грантова програма допомоги місцевим громадам.\n"
            "ЩО ПІДТРИМУЄТЬСЯ: фінансування соціальних ініціатив "
            "та economic empowerment, inclusion і community development.\n"
            "Хто може подаватися: локальні громадські організації."
        )
        detail = ("Фінансування ГО, що допомагає українським біженцям "
                  "з працевлаштуванням")
        self.assertFalse(broader_funded_activity_evidence(grant, detail))

    def test_relevant_refugee_employment_programme_is_candidate(self):
        grant = (
            "Гранти на допомогу громадам.\n"
            "ЩО ПІДТРИМУЄТЬСЯ: фінансування послуг працевлаштування "
            "біженців, job placement та професійна підтримка.\n"
            "Хто може подаватися: ГО."
        )
        detail = "Допомога українським біженцям із працевлаштуванням"
        self.assertTrue(broader_funded_activity_evidence(grant, detail))

    def test_refugee_only_without_employment_not_enough(self):
        grant = (
            "Грант на допомогу біженцям.\n"
            "ЩО ПІДТРИМУЄТЬСЯ: фінансування житла для біженців."
        )
        detail = "Допомога біженцям із працевлаштуванням"
        self.assertFalse(broader_funded_activity_evidence(grant, detail))

    def test_individual_detail_conflicts_with_commercial_menu(self):
        self.assertTrue(applicant_parameter_conflict({
            "audience": "commercial", "detail": "фіз особа"}))

    def test_individual_detail_valid_for_individual_menu(self):
        self.assertEqual(applicant_parameter_conflict({
            "audience": "individual", "detail": "фіз особа"}), "")

    def test_normal_project_mention_not_a_conflict(self):
        self.assertEqual(applicant_parameter_conflict({
            "audience": "commercial",
            "detail": "Підтримка фізичних осіб із навчання музики"}), "")

    def test_conflict_is_not_reported_as_no_grants(self):
        msg = app.public_no_results_text({
            "topic": "фіз особа", "checked_on": "2026-12-01",
            "reason": "conflicting_parameters"})
        self.assertIn("ПАРАМЕТРИ ЗАМОВЛЕННЯ", msg)
        self.assertIn("Пошук не виконувався", msg)
        self.assertNotIn("Відповідних актуальних можливостей не знайдено", msg)

    def test_ai_rejections_audited_without_fabricated_explanation(self):
        src = inspect.getsource(app.make_one_catalog)
        self.assertIn("not_selected_by_ai", src)
        self.assertIn("ai_rejected_audit", src)

    def test_valid_menu_still_uses_standard_rules(self):
        source = inspect.getsource(app.make_one_catalog)
        self.assertIn("applicant_parameter_conflict(facets)", source)
        self.assertIn("if conflict:", source)


if __name__ == "__main__":
    unittest.main()
