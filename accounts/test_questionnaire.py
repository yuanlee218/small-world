from django.contrib.auth import get_user_model
from django.test import TestCase, SimpleTestCase, override_settings
from django.urls import reverse
from .questionnaire import QuestionnaireForm, PRIVACY_POLICY
from .models import ProfileAnswer


class DemoBackend:
    privacy_policy = PRIVACY_POLICY
    saved = None

    def load(self, user):
        return {"school": "management", "class_year": "2027", "known_classmates": [],
                "answers": [{"question_key": "niche_topic", "text": "Film cameras", "is_private": False},
                            {"question_key": "collect", "text": "Jazz records", "is_private": True}]}

    def save(self, user, payload):
        type(self).saved = (user.pk, payload)


class FailingBackend(DemoBackend):
    def save(self, user, payload):
        raise ValueError("Storage validation failed")


class OldPolicyBackend(DemoBackend):
    privacy_policy = "private_answers_excluded_v1"


class QuestionnaireValidationTests(SimpleTestCase):
    def data(self):
        return {"school": "management", "class_year": "2027", "answer_niche_topic": "Film cameras", "answer_collect": "Jazz records"}

    def test_minimum_trim_length_and_independent_privacy(self):
        data = self.data()
        data["answer_collect"] = "  "
        self.assertFalse(QuestionnaireForm(data).is_valid())
        data["answer_collect"] = "a"*201
        self.assertFalse(QuestionnaireForm(data).is_valid())
        data["answer_collect"] = "a"*200
        data["private_collect"] = "on"
        form = QuestionnaireForm(data)
        self.assertTrue(form.is_valid(), form.errors)
        answers = {a["question_key"]: a for a in form.payload()["answers"]}
        self.assertFalse(answers["niche_topic"]["is_private"])
        self.assertTrue(answers["collect"]["is_private"])
        self.assertEqual(form.payload()["privacy_policy"], PRIVACY_POLICY)

    def test_email_validation_dedup_and_self_exclusion(self):
        data = self.data()
        data["known_classmates"] = " A@YALE.EDU\na@yale.edu\nb@som.yale.edu\n"
        form = QuestionnaireForm(data)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.payload()["known_classmates"], ["a@yale.edu", "b@som.yale.edu"])
        for email in ("not an email", "a@example.com", "a@yale.edu.evil.example", "self@yale.edu"):
            data["known_classmates"] = email
            self.assertFalse(QuestionnaireForm(data, user_email="self@yale.edu").is_valid())

    def test_options_required_and_question_bank_configurable(self):
        data = self.data()
        data["school"] = "unknown"
        self.assertFalse(QuestionnaireForm(data).is_valid())
        with override_settings(SMALL_WORLD_QUESTIONS=(("one", "One?", ""), ("two", "Two?", ""))):
            form = QuestionnaireForm({"school":"management", "class_year":"2027", "answer_one":"A", "answer_two":"B"})
            self.assertTrue(form.is_valid(), form.errors)
            self.assertEqual(len(form.question_rows()), 2)

    def test_blank_answers_clear_privacy_and_private_answers_count_toward_two(self):
        data = self.data()
        data.update(private_niche_topic="on", private_collect="on", private_teach="on")
        form = QuestionnaireForm(data)
        self.assertTrue(form.is_valid())
        answers = {a["question_key"]: a for a in form.payload()["answers"]}
        self.assertFalse(answers["teach"]["is_private"])
        self.assertTrue(answers["collect"]["is_private"])


class QuestionnaireViewTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="questionnaire-student", email="self@yale.edu")
        self.client.force_login(self.user)
        DemoBackend.saved = None

    @override_settings(DEBUG=True)
    def test_preview_validation_is_explicit_and_never_saves(self):
        response = self.client.post(reverse("questionnaire-preview"), QuestionnaireValidationTests().data())
        self.assertContains(response, "Nothing was saved")
        self.assertFalse(ProfileAnswer.objects.filter(user=self.user).exists())
        self.assertIsNone(DemoBackend.saved)
        bad = self.client.post(reverse("questionnaire-preview"), {"school":"management", "answer_niche_topic":"Keep this text"})
        self.assertContains(bad, "Keep this text")
        self.assertContains(bad, "Please answer at least two questions")

    @override_settings(DEBUG=False)
    def test_preview_hidden_in_production(self):
        self.assertEqual(self.client.get(reverse("questionnaire-preview")).status_code, 404)

    @override_settings(SMALL_WORLD_QUESTIONNAIRE_BACKEND="")
    def test_legacy_fallback_preserves_current_privacy(self):
        response = self.client.get(reverse("questionnaire"), follow=True)
        self.assertContains(response, "Private answers are never used for matching or hints.")

    @override_settings(SMALL_WORLD_QUESTIONNAIRE_BACKEND="accounts.test_questionnaire.DemoBackend")
    def test_adapter_load_save_clear_and_dashboard_switch(self):
        response = self.client.get(reverse("questionnaire"))
        self.assertContains(response, "Film cameras")
        self.assertContains(response, "Jazz records")
        response = self.client.post(reverse("questionnaire"), QuestionnaireValidationTests().data())
        self.assertRedirects(response, reverse("questionnaire"))
        self.assertEqual(DemoBackend.saved[0], self.user.pk)
        self.assertEqual(DemoBackend.saved[1]["known_classmates"], [])
        self.assertContains(self.client.get(reverse("dashboard")), "Edit your questionnaire")
        self.assertFalse(ProfileAnswer.objects.filter(user=self.user).exists())

    def test_login_required(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("questionnaire")).status_code, 302)

    @override_settings(SMALL_WORLD_QUESTIONNAIRE_BACKEND="accounts.test_questionnaire.FailingBackend")
    def test_failed_save_keeps_inputs_and_never_reports_success(self):
        response = self.client.post(reverse("questionnaire"), QuestionnaireValidationTests().data())
        self.assertContains(response, "We couldn’t save these changes.")
        self.assertContains(response, "Film cameras")
        self.assertNotContains(response, "Your questionnaire has been saved.")

    @override_settings(SMALL_WORLD_QUESTIONNAIRE_BACKEND="accounts.test_questionnaire.OldPolicyBackend")
    def test_old_privacy_backend_cannot_enable_v2(self):
        from django.core.exceptions import ImproperlyConfigured
        with self.assertRaises(ImproperlyConfigured):
            self.client.get(reverse("questionnaire"))
