from datetime import timedelta
import uuid
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import ProfileAnswer
from .demo_interactions import DEMO_GROUP
from .models import AnswerTag, AnswerTagging, DemoChatMessage, DropRun, Match, Tag, text_hash


@override_settings(SMALL_WORLD_DEMO_INTERACTIONS=True, SMALL_WORLD_TAG_ON_SAVE=False)
class DemoFixture(TestCase):
    def setUp(self):
        users = get_user_model()
        self.user = users.objects.create_user(username="viewer")
        self.partner = users.objects.create_user(username="demo-fixture", first_name="Demo friend")
        self.outsider = users.objects.create_user(username="outsider")
        self.partner.groups.add(Group.objects.create(name=DEMO_GROUP))
        tag = Tag.objects.create(slug="hainan", label="Hainan")
        for user in (self.user, self.partner):
            answer = ProfileAnswer.objects.create(user=user, answer="Hainan", question_key="place")
            AnswerTagging.objects.create(answer=answer, text_hash=text_hash(answer.answer), source="seed")
            AnswerTag.objects.create(answer=answer, tag=tag, raw_tag="Hainan")
        run = DropRun.objects.create(drop_date=timezone.now().date(), status=DropRun.COMPLETE)
        self.match = Match.objects.create(run=run, drop_date=run.drop_date, student_a=self.user,
                                         student_b=self.partner, shared_tag=tag, score=1,
                                         published_at=timezone.now())
        self.url = reverse("match-interact", args=[self.match.public_id])
        self.chat_url = reverse("demo-chat", args=[self.match.public_id])
        self.client.force_login(self.user)

    def post(self, action):
        return self.client.post(self.url, {"action": action}, follow=True)

    def reveal(self):
        self.post("accept")
        self.post("confirm_meeting")


class DemoInteractionTests(DemoFixture):
    def test_accept_and_confirm_automatically_respond_and_open_chat(self):
        response = self.post("accept")
        self.assertContains(response, "Confirm meeting")
        self.assertNotContains(response, "Hainan")
        self.assertNotContains(response, "Simulate their")
        self.match.refresh_from_db()
        self.assertTrue(self.match.accepted_a_at and self.match.accepted_b_at)
        self.assertFalse(self.match.met_a_at or self.match.met_b_at)
        response = self.post("confirm_meeting")
        self.assertEqual(response.redirect_chain[-1][0], self.chat_url)
        self.assertContains(response, "Hainan")
        self.assertContains(response, "Your message")
        self.match.refresh_from_db()
        saved = (self.match.met_a_at, self.match.met_b_at)
        self.assertTrue(all(saved))
        self.post("confirm_meeting")
        self.match.refresh_from_db()
        self.assertEqual(saved, (self.match.met_a_at, self.match.met_b_at))

    def test_cannot_confirm_before_accepting(self):
        self.post("confirm_meeting")
        self.match.refresh_from_db()
        self.assertFalse(self.match.met_a_at or self.match.met_b_at)
        self.assertRedirects(self.client.get(self.chat_url), self.url)

    def test_username_prefix_does_not_enable_automatic_responses(self):
        self.partner.groups.clear()
        self.post("accept")
        self.match.refresh_from_db()
        self.assertIsNone(self.match.accepted_b_at)
        self.assertEqual(self.client.get(self.chat_url).status_code, 404)

    @override_settings(SMALL_WORLD_DEMO_INTERACTIONS=False)
    def test_disabled_mode_does_not_respond_or_open_chat(self):
        self.post("accept")
        self.match.refresh_from_db()
        self.assertIsNone(self.match.accepted_b_at)
        self.assertEqual(self.client.get(self.chat_url).status_code, 404)

    def test_outsider_and_unpublished_match_are_inaccessible(self):
        self.client.force_login(self.outsider)
        self.assertEqual(self.client.post(self.url, {"action":"accept"}).status_code, 404)
        self.assertEqual(self.client.get(self.chat_url).status_code, 404)
        self.client.force_login(self.user)
        self.match.published_at = None
        self.match.save()
        self.assertEqual(self.client.post(self.url, {"action":"accept"}).status_code, 404)

    def test_post_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post(self.url, {"action":"accept"}).status_code, 403)
        self.reveal()
        self.assertEqual(client.post(self.chat_url, {"body":"Hi", "client_id":uuid.uuid4()}).status_code, 403)

    def test_hidden_interest_cannot_reveal_or_open_chat(self):
        self.post("accept")
        self.partner.profile_answers.update(is_private=True)
        self.assertNotContains(self.post("confirm_meeting"), "Hainan")
        self.match.refresh_from_db()
        self.assertIsNone(self.match.met_b_at)
        self.assertRedirects(self.client.get(self.chat_url), self.url)

    def test_expired_and_skipped_matches_stay_closed(self):
        self.post("skip")
        self.post("accept")
        self.match.refresh_from_db()
        self.assertIsNone(self.match.accepted_b_at)
        self.match.skipped_a_at = None
        self.match.drop_date = timezone.now().date() - timedelta(days=20)
        self.match.save()
        self.post("accept")
        self.match.refresh_from_db()
        self.assertIsNone(self.match.accepted_b_at)

    def test_resume_old_waiting_state_does_not_rewrite_own_decision(self):
        when = timezone.now()
        self.match.accepted_a_at = when
        self.match.save()
        self.assertContains(self.client.get(self.url), "data-auto-demo")
        self.match.refresh_from_db()
        self.assertIsNone(self.match.accepted_b_at)  # GET never changes a decision
        self.post("accept")
        self.match.refresh_from_db()
        self.assertEqual(self.match.accepted_a_at, when)
        self.assertIsNotNone(self.match.accepted_b_at)

    def test_real_pair_keeps_two_person_flow(self):
        self.partner.groups.clear()
        self.post("accept")
        self.match.refresh_from_db()
        self.assertIsNone(self.match.accepted_b_at)
        self.client.force_login(self.partner)
        self.post("accept")
        self.post("confirm_meeting")
        self.assertNotContains(self.client.get(self.url), "Hainan")
        self.client.force_login(self.user)
        self.assertContains(self.post("confirm_meeting"), "Hainan")
        self.assertEqual(self.client.get(self.chat_url).status_code, 404)


class DemoChatTests(DemoFixture):
    def setUp(self):
        super().setUp()
        self.reveal()

    def send(self, text="Hello", token=None, **extra):
        return self.client.post(self.chat_url, {"body":text,"client_id":token or uuid.uuid4(),**extra},
                                HTTP_ACCEPT="application/json")

    @patch("matching.chat.llm.is_configured", return_value=True)
    @patch("matching.chat.llm.complete_json", return_value={"reply":"Hello from the demo!"})
    def test_persistence_idempotence_and_minimal_ai_context(self, complete, configured):
        ProfileAnswer.objects.create(user=self.user, question_key="collect", answer="Private secret", is_private=True)
        token = uuid.uuid4()
        response = self.send("Tell me more", token, author=self.partner.pk)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["messages"]), 2)
        self.send("Duplicate submission", token)
        self.assertEqual(DemoChatMessage.objects.count(), 2)
        self.assertEqual(complete.call_count, 1)
        self.assertNotIn("Private secret", complete.call_args.args[1])
        self.assertIn("Hainan", complete.call_args.args[1])
        human = DemoChatMessage.objects.get(automated=False)
        self.assertEqual(human.author, self.user)
        self.assertEqual(human.body, "Tell me more")
        self.assertContains(self.client.get(self.chat_url), "Hello from the demo!")

    def test_invalid_messages_and_xss(self):
        for body in ("", "   ", "x"*1001):
            self.assertEqual(self.send(body).status_code, 400)
        self.assertFalse(DemoChatMessage.objects.exists())
        self.send('<script>alert("x")</script>')
        response = self.client.get(self.chat_url)
        self.assertContains(response, "&lt;script&gt;")
        self.assertNotContains(response, '<script>alert("x")</script>')

    def test_permission_is_rechecked_after_reveal(self):
        self.partner.profile_answers.update(is_private=True)
        self.assertEqual(self.send().status_code, 409)
        self.assertFalse(DemoChatMessage.objects.exists())
        self.client.force_login(self.outsider)
        self.assertEqual(self.send().status_code, 404)

    @patch("matching.chat.llm.is_configured", return_value=True)
    def test_ai_failure_has_honest_fallback(self, configured):
        from .llm import LLMError
        with patch("matching.chat.llm.complete_json", side_effect=LLMError("offline")):
            self.assertEqual(self.send("你好").status_code, 200)
        self.assertEqual(DemoChatMessage.objects.get(automated=True).source, "fallback")

    def test_form_works_without_javascript(self):
        response = self.client.post(self.chat_url, {"body":"A normal form post", "client_id":uuid.uuid4()})
        self.assertRedirects(response, self.chat_url)
        self.assertContains(self.client.get(self.chat_url), "A normal form post")
