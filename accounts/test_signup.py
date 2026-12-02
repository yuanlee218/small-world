from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from .forms import SignupForm


@override_settings(SMALL_WORLD_TAG_ON_SAVE=False)
class PublicSignupTests(TestCase):
    password = "Copper!Canvas7Forest"

    def data(self, email="person@example.net", **extra):
        return {"first_name": "Alex", "username": email, "password1": self.password,
                "password2": self.password, **extra}

    def test_any_email_creates_unprivileged_account_and_logs_in(self):
        response = self.client.post(reverse("signup"), self.data(" Person@Example.NET ", is_staff="on", is_superuser="on"))
        self.assertRedirects(response, reverse("questionnaire"))
        user = get_user_model().objects.get(username="person@example.net")
        self.assertEqual(user.email, "person@example.net")
        self.assertEqual(user.first_name, "Alex")
        self.assertTrue(user.check_password(self.password))
        self.assertNotEqual(user.password, self.password)
        self.assertFalse(user.is_staff or user.is_superuser)
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)
        self.assertContains(self.client.get(reverse("questionnaire")), "Your interests")

    def test_duplicate_email_and_legacy_account_email_cannot_register_again(self):
        get_user_model().objects.create_user(username="legacy-student", email="person@example.net")
        response = self.client.post(reverse("signup"), self.data("PERSON@EXAMPLE.NET"))
        self.assertContains(response, "An account with this email already exists")
        self.assertEqual(get_user_model().objects.count(), 1)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_invalid_signup_preserves_name_email_not_password_and_creates_nothing(self):
        for changes in ({"username":"not-an-email"}, {"password2":"different"}, {"password1":"12345678", "password2":"12345678"}, {"first_name":""}):
            with self.subTest(changes=changes):
                response = self.client.post(reverse("signup"), self.data(**changes))
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["form"].errors)
                self.assertNotContains(response, 'value="'+self.password+'"')
        self.assertFalse(get_user_model().objects.exists())

    def test_login_accepts_normalized_email_and_existing_username(self):
        self.client.post(reverse("signup"), self.data())
        self.client.logout()
        self.assertRedirects(self.client.post(reverse("login"), {"username":"PERSON@EXAMPLE.NET", "password":self.password}), reverse("dashboard"))
        self.client.logout()
        get_user_model().objects.create_user(username="grader-old", password=self.password)
        self.assertRedirects(self.client.post(reverse("login"), {"username":"grader-old", "password":self.password}), reverse("dashboard"))

    def test_get_csrf_duplicate_race_and_signed_in_visits(self):
        self.assertEqual(self.client.get(reverse("signup")).status_code, 200)
        self.assertFalse(get_user_model().objects.exists())
        browser = Client(enforce_csrf_checks=True)
        self.assertEqual(browser.post(reverse("signup"), self.data()).status_code, 403)
        with patch.object(SignupForm, "save", side_effect=IntegrityError("duplicate")):
            response = self.client.post(reverse("signup"), self.data())
        self.assertContains(response, "This account could not be created")
        self.assertNotIn("_auth_user_id", self.client.session)
        self.client.post(reverse("signup"), self.data(), QUERY_STRING="next=https://example.org/")
        self.assertRedirects(self.client.get(reverse("signup")), reverse("dashboard"))

    @override_settings(SMALL_WORLD_QUESTIONNAIRE_BACKEND="")
    def test_legacy_mode_redirects_to_dashboard(self):
        self.assertRedirects(self.client.post(reverse("signup"), self.data()), reverse("dashboard"))

    def test_onboarding_answers_persist_for_new_account(self):
        self.client.post(reverse("signup"), self.data())
        response = self.client.post(reverse("questionnaire"), {"school":"management", "class_year":"2027",
            "answer_niche_topic":"Film cameras", "answer_collect":"Jazz records"})
        self.assertRedirects(response, reverse("questionnaire"))
        self.assertContains(self.client.get(reverse("questionnaire")), "Film cameras")
        self.assertContains(self.client.get(reverse("dashboard")), "2 answered")
