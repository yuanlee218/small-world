from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import DropRun, Match, Tag


class MatchInteractionTests(TestCase):
    def setUp(self):
        users = get_user_model()
        self.a = users.objects.create_user(username="alex")
        self.b = users.objects.create_user(username="blair")
        self.outsider = users.objects.create_user(username="casey")
        now = timezone.now()
        run = DropRun.objects.create(drop_date=now.date(), status=DropRun.COMPLETE)
        self.match = Match.objects.create(
            run=run, drop_date=run.drop_date, student_a=self.a, student_b=self.b,
            shared_tag=Tag.objects.create(slug="film-cameras", label="Vintage film cameras"),
            hint="Something from the past", score=1, published_at=now,
        )
        self.url = reverse("match-interact", args=[self.match.public_id])

    def act(self, user, action):
        self.client.force_login(user)
        return self.client.post(self.url, {"action": action}, follow=True)

    @patch.object(Match, "shared_interest_available", return_value=True)
    def test_both_confirm_before_reveal(self, available):
        self.act(self.a, "confirm_meeting")
        self.match.refresh_from_db()
        self.assertIsNone(self.match.met_a_at)
        self.assertContains(self.act(self.a, "accept"), "Waiting for a reply")
        self.assertContains(self.act(self.b, "accept"), "Both interested")
        self.assertNotContains(self.act(self.a, "confirm_meeting"), "Vintage film cameras")
        self.match.refresh_from_db()
        first_confirmation = self.match.met_a_at
        self.act(self.a, "confirm_meeting")
        self.match.refresh_from_db()
        self.assertEqual(self.match.met_a_at, first_confirmation)
        self.assertContains(self.act(self.b, "confirm_meeting"), "Vintage film cameras")
        self.client.force_login(self.a)
        self.assertContains(self.client.get(self.url), "Vintage film cameras")
        available.return_value = False
        response = self.client.get(self.url)
        self.assertContains(response, "Shared interest unavailable")
        self.assertNotContains(response, "Vintage film cameras")
        self.assertNotContains(response, "Something from the past")

    def test_skip_closes_match_for_both(self):
        self.act(self.a, "accept")
        self.assertContains(self.act(self.b, "skip"), "This match is closed")
        self.assertContains(self.act(self.a, "confirm_meeting"), "This match is closed")
        self.match.refresh_from_db()
        self.assertIsNotNone(self.match.skipped_b_at)
        self.assertIsNone(self.match.met_a_at)

    def test_outsider_cannot_read_or_change_match(self):
        self.assertEqual(self.act(self.outsider, "accept").status_code, 404)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.match.refresh_from_db()
        self.assertIsNone(self.match.accepted_a_at)
        self.assertIsNone(self.match.accepted_b_at)

    def test_action_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.a)
        self.assertEqual(client.post(self.url, {"action": "accept"}).status_code, 403)

    def test_only_mutual_unmet_pair_can_rematch_at_next_drop(self):
        from datetime import timedelta

        from .interactions import next_drop_cutoff
        from .services import blocked_pairs

        accepted = self.match.published_at
        self.match.accepted_a_at = accepted
        self.match.accepted_b_at = accepted
        self.match.save()
        cutoff = next_drop_cutoff(self.match.drop_date)
        pair = frozenset((self.a.pk, self.b.pk))
        with patch("django.utils.timezone.now", return_value=cutoff - timedelta(seconds=1)):
            self.assertIn(pair, blocked_pairs(cutoff.date()))
        with patch("django.utils.timezone.now", return_value=cutoff):
            self.assertNotIn(pair, blocked_pairs(cutoff.date()))
            self.assertContains(self.act(self.a, "confirm_meeting"), "This match has ended")
            self.match.refresh_from_db()
            self.assertIsNone(self.match.met_a_at)
            for field in ("met_a_at", "skipped_b_at", "accepted_b_at"):
                original = getattr(self.match, field)
                setattr(self.match, field, None if original else accepted)
                self.match.save(update_fields=[field])
                self.assertIn(pair, blocked_pairs(cutoff.date()))
                setattr(self.match, field, original)
                self.match.save(update_fields=[field])
