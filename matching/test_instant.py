from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import KnownClassmate, ProfileAnswer, V2_POLICY
from drops.models import WeeklyOptIn
from drops.views import upcoming_drop
from .instant import find_match_now, withdraw_unmatched
from .models import AnswerTag, AnswerTagging, DropRun, Match, Tag, text_hash
from .services import prepare_drop, publish_drop


@override_settings(OPENROUTER_API_KEY="", SMALL_WORLD_TAG_ON_SAVE=False)
class InstantMatchTests(TestCase):
    def setUp(self):
        self.date = upcoming_drop(timezone.now()).date()
        self.tag = Tag.objects.create(slug="camera-repair", label="Film camera repair", hint="A second life for something old.")
        self.a = self.person("a")
        self.b = self.person("b")

    def person(self, name, private=False, joined=True):
        user = get_user_model().objects.create_user(username=name, email=f"{name}@example.net")
        answer = ProfileAnswer.objects.create(user=user, answer="I repair film cameras", question_key="niche_topic", is_private=private, privacy_policy_version=V2_POLICY)
        AnswerTagging.objects.create(answer=answer, text_hash=text_hash(answer.answer), source="seed")
        AnswerTag.objects.create(answer=answer, tag=self.tag, raw_tag="film camera repair")
        if joined:
            WeeklyOptIn.objects.create(student=user, drop_date=self.date)
        return user

    def test_join_publishes_redirects_and_retries_reuse_one_pair(self):
        self.client.force_login(self.a)
        data = {"action": "join", "drop_date": self.date}
        response = self.client.post(reverse("weekly-drop"), data)
        match = Match.objects.get()
        self.assertRedirects(response, reverse("match-interact", args=[match.public_id]))
        self.assertIsNotNone(match.published_at)
        self.assertEqual(find_match_now(self.b, self.date)[0].pk, match.pk)
        self.client.post(reverse("weekly-drop"), data)
        self.assertEqual(Match.objects.count(), 1)
        self.assertFalse(withdraw_unmatched(self.a, self.date))
        self.assertTrue(WeeklyOptIn.objects.filter(student=self.a).exists())

    def test_newcomers_get_pairs_without_rearranging_existing_pairs(self):
        first, _ = find_match_now(self.a, self.date)
        c, d = self.person("c"), self.person("d")
        second, _ = find_match_now(c, self.date)
        self.assertEqual({second.student_a_id, second.student_b_id}, {c.pk, d.pk})
        first.refresh_from_db()
        self.assertEqual({first.student_a_id, first.student_b_id}, {self.a.pk, self.b.pk})
        self.assertEqual(DropRun.objects.get().pair_count, 2)

    def test_never_matches_private_only_known_or_withdrawn_people(self):
        self.b.profile_answers.update(is_private=True)
        self.assertIsNone(find_match_now(self.a, self.date)[0])
        self.b.profile_answers.update(is_private=False)
        KnownClassmate.objects.create(user=self.b, email=self.a.email, known_user=self.a)
        self.assertEqual(find_match_now(self.a, self.date)[1], "no_overlap")
        KnownClassmate.objects.all().delete()
        self.assertTrue(withdraw_unmatched(self.b, self.date))
        self.assertIsNone(find_match_now(self.a, self.date)[0])
        self.assertFalse(Match.objects.exists())

    def test_stale_tags_and_inactive_users_are_not_candidates(self):
        self.b.profile_answers.update(answer="Now I only play chess")
        self.assertIsNone(find_match_now(self.a, self.date)[0])
        self.b.profile_answers.update(answer="I repair film cameras")
        self.b.is_active = False
        self.b.save()
        self.assertIsNone(find_match_now(self.a, self.date)[0])

    def test_previous_pairs_remain_excluded(self):
        old_date = self.date - timedelta(days=7)
        run = DropRun.objects.create(drop_date=old_date, status=DropRun.COMPLETE)
        Match.objects.create(run=run, drop_date=old_date, student_a=self.a, student_b=self.b, score=1, shared_tag=self.tag, published_at=timezone.now())
        self.assertEqual(find_match_now(self.a, self.date)[1], "no_overlap")

    def test_preview_is_not_published_by_student_and_batch_can_finish(self):
        run = prepare_drop(self.date, use_llm=False)
        self.assertEqual(find_match_now(self.a, self.date)[1], "preview_pending")
        self.assertFalse(Match.objects.published().exists())
        publish_drop(run)
        self.assertIsNotNone(find_match_now(self.a, self.date)[0])

    def test_untagged_user_gets_honest_retry_state_without_fake_match(self):
        self.a.profile_answers.update(answer="An edited answer")
        self.assertEqual(find_match_now(self.a, self.date)[1], "tags_pending")
        self.assertFalse(Match.objects.exists())

    def test_unregistered_user_cannot_start_matching(self):
        WeeklyOptIn.objects.filter(student=self.a).delete()
        self.assertEqual(find_match_now(self.a, self.date)[1], "not_joined")
        self.assertFalse(Match.objects.exists())

    def test_contact_only_after_mutual_acceptance_and_reveal_only_after_both_meet(self):
        match, _ = find_match_now(self.a, self.date)
        url = reverse("match-interact", args=[match.public_id])
        self.client.force_login(self.a)
        self.assertNotContains(self.client.get(url), "mailto:")
        status = self.client.get(url, HTTP_ACCEPT="application/json")
        self.assertEqual(status.json(), {"state": "matched"})
        self.assertIn("no-store", status.headers["Cache-Control"])
        self.client.post(url, {"action": "accept"})
        self.assertNotContains(self.client.get(url), "mailto:")
        self.client.force_login(self.b)
        self.client.post(url, {"action": "accept"})
        self.assertContains(self.client.get(url), "mailto:a@example.net")
        self.assertNotContains(self.client.get(url), self.tag.label)
        self.client.post(url, {"action": "confirm_meeting"})
        self.assertNotContains(self.client.get(url), self.tag.label)
        self.client.force_login(self.a)
        self.client.post(url, {"action": "confirm_meeting"})
        self.assertContains(self.client.get(url), self.tag.label)
        outsider = self.person("outsider")
        self.client.force_login(outsider)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_ai_failure_is_recoverable(self):
        from .llm import LLMError
        self.a.profile_answers.update(answer="New interest")
        with patch("matching.instant.llm.is_configured", return_value=True), patch("matching.instant.tagging.tag_user", side_effect=LLMError("offline")):
            self.assertEqual(find_match_now(self.a, self.date)[1], "tags_pending")
        self.assertFalse(Match.objects.exists())


# Row locks serialize join, batch publication and withdrawal in deployed PostgreSQL.
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless
from django.db import connection, connections
from django.test import TransactionTestCase


@skipUnless(connection.vendor == "postgresql", "Requires independent PostgreSQL transactions")
@override_settings(OPENROUTER_API_KEY="", SMALL_WORLD_TAG_ON_SAVE=False)
class ConcurrentInstantMatchTests(TransactionTestCase):
    def test_three_simultaneous_seekers_cannot_share_a_partner(self):
        date = upcoming_drop(timezone.now()).date()
        tag = Tag.objects.create(slug="cameras", label="Camera repair")
        ids = []
        for name in ("one", "two", "three"):
            user = get_user_model().objects.create_user(username=name)
            answer = ProfileAnswer.objects.create(user=user, answer="Camera repair", question_key="niche_topic")
            AnswerTagging.objects.create(answer=answer, text_hash=text_hash(answer.answer), source="seed")
            AnswerTag.objects.create(answer=answer, tag=tag, raw_tag="Camera repair")
            WeeklyOptIn.objects.create(student=user, drop_date=date)
            ids.append(user.pk)
        start = Barrier(3, timeout=10)

        def seek(pk):
            try:
                user = get_user_model().objects.get(pk=pk)
                start.wait()
                return find_match_now(user, date)[1]
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=3) as workers:
            list(workers.map(seek, ids))
        self.assertEqual(Match.objects.count(), 1)
        assigned = [pk for pair in Match.objects.values_list("student_a_id", "student_b_id") for pk in pair]
        self.assertEqual(len(assigned), len(set(assigned)))
