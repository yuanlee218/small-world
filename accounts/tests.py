from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import ProfileAnswer


# The legacy single-answer page, used only when the questionnaire backend is off.
@override_settings(SMALL_WORLD_QUESTIONNAIRE_BACKEND="")
class ProfileAnswerTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="student",
            password="test-password",
        )
        self.client.login(username="student", password="test-password")

    def test_student_can_save_edit_and_refresh_answer(self):
        response = self.client.post(
            reverse("dashboard"),
            {"answer": "I collect antique transit maps", "is_private": ""},
        )
        self.assertRedirects(response, reverse("dashboard"))

        answer = ProfileAnswer.objects.get(user=self.user)
        self.assertEqual(answer.answer, "I collect antique transit maps")
        self.assertFalse(answer.is_private)

        response = self.client.post(
            reverse("dashboard"),
            {"answer": "I make miniature moss gardens"},
        )
        self.assertRedirects(response, reverse("dashboard"))

        answer.refresh_from_db()
        self.assertEqual(answer.answer, "I make miniature moss gardens")
        self.assertContains(
            self.client.get(reverse("dashboard")),
            "I make miniature moss gardens",
        )

    def test_private_answer_is_excluded_from_matching_and_hints(self):
        public = ProfileAnswer.objects.create(
            user=self.user,
            answer="Amateur astronomy",
            is_private=False,
        )
        other = get_user_model().objects.create_user(username="other")
        private = ProfileAnswer.objects.create(
            user=other,
            answer="Obsolete calculators",
            is_private=True,
        )

        eligible = ProfileAnswer.objects.eligible_for_matching()
        hints = ProfileAnswer.objects.eligible_for_hints()
        self.assertIn(public, eligible)
        self.assertIn(public, hints)
        self.assertNotIn(private, eligible)
        self.assertNotIn(private, hints)

    def test_dashboard_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("dashboard"))
        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('dashboard')}",
        )
