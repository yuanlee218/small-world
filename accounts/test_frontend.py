from django.contrib.auth import get_user_model
from django.template.loader import render_to_string
from django.test import TestCase, override_settings
from django.urls import reverse

from smallworld.ui import MATCH_STATES, make_match_card


class FrontendJourneyTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="ui-student")
        self.client.force_login(self.user)

    @override_settings(SMALL_WORLD_QUESTIONNAIRE_BACKEND="")
    def test_save_feedback_and_validation_keep_entered_answer(self):
        response = self.client.post(reverse("dashboard"), {"answer": "I collect vintage maps"}, follow=True)
        self.assertContains(response, "Your interest has been saved.")
        response = self.client.post(reverse("dashboard"), {"answer": ""})
        self.assertContains(response, "This field is required.")

    def test_dashboard_tracks_real_registration(self):
        response = self.client.get(reverse("weekly-drop"))
        date = response.context["cutoff"].date().isoformat()
        self.client.post(reverse("weekly-drop"), {"action": "join", "drop_date": date})
        self.assertContains(self.client.get(reverse("dashboard")), "Find or view your match")
        self.client.post(reverse("weekly-drop"), {"action": "withdraw", "drop_date": date})
        self.assertContains(self.client.get(reverse("dashboard")), "Join this week’s drop")

    def test_unrevealed_interest_never_enters_payload_or_html(self):
        for state in MATCH_STATES:
            with self.subTest(state=state):
                card = make_match_card(state, shared_interest="SECRET-INTEREST")
                html = render_to_string("components/match_card.html", {"match": card})
                if state == "revealed":
                    self.assertIn("SECRET-INTEREST", html)
                else:
                    self.assertNotIn("shared_interest", card)
                    self.assertNotIn("SECRET-INTEREST", html)

    @override_settings(DEBUG=True)
    def test_preview_states_are_read_only_and_escape_user_content(self):
        for state in MATCH_STATES:
            self.assertEqual(self.client.get(reverse("ui-preview"), {"state": state}).status_code, 200)
        self.assertEqual(self.client.post(reverse("ui-preview")).status_code, 405)
        self.assertEqual(self.client.get(reverse("ui-preview"), {"state": "invalid"}).status_code, 404)
        card = make_match_card("matched", partner_name="<script>alert(1)</script>")
        html = render_to_string("components/match_card.html", {"match": card})
        self.assertNotIn("<script>", html)
        self.assertIn("disabled", html)

    @override_settings(DEBUG=False)
    def test_gallery_is_unavailable_in_production(self):
        self.assertEqual(self.client.get(reverse("ui-preview")).status_code, 404)
