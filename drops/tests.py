from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection, connections, transaction
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from matching.models import DropRun, Match

from .models import WeeklyOptIn
from .views import upcoming_drop


class WeeklyDropTests(TestCase):
    drop_date = date(2026, 11, 18)

    @classmethod
    def setUpTestData(cls):
        cls.student = get_user_model().objects.create_user(username="participant")
        cls.other = get_user_model().objects.create_user(username="classmate")

    def setUp(self):
        self.url = reverse("weekly-drop")
        before_cutoff = datetime(2026, 11, 19, 0, 59, tzinfo=timezone.utc)
        clock = patch("drops.views.timezone.now", return_value=before_cutoff)
        self.now = clock.start()
        self.addCleanup(clock.stop)
        self.client.force_login(self.student)

    def submit(self, action):
        return self.client.post(self.url, {"action": action, "drop_date": self.drop_date})

    def test_login_required_to_view_or_join(self):
        self.client.logout()
        for response in (self.client.get(self.url), self.submit("join")):
            self.assertRedirects(response, reverse("login") + "?next=" + self.url)
        self.assertFalse(WeeklyOptIn.objects.exists())

    def test_join_refresh_and_retry(self):
        self.assertContains(self.client.get(reverse("dashboard")), self.url)
        self.assertContains(self.client.get(self.url), "Join this drop")
        for _ in range(2):
            self.assertRedirects(self.submit("join"), self.url)
        self.assertContains(self.client.get(self.url), "You’re signed up")
        pool = WeeklyOptIn.objects.filter(drop_date=self.drop_date)
        self.assertEqual(list(pool.values_list("student_id", flat=True)), [self.student.pk])
        with self.assertRaises(IntegrityError), transaction.atomic():
            WeeklyOptIn.objects.create(student=self.student, drop_date=self.drop_date)

    def test_withdraw_changes_only_own_registration_and_allows_rejoining(self):
        WeeklyOptIn.objects.create(student=self.other, drop_date=self.drop_date)
        self.submit("join")
        self.submit("withdraw")
        self.assertRedirects(self.submit("withdraw"), self.url)
        self.assertContains(self.client.get(self.url), "Join this drop")
        self.assertEqual(list(WeeklyOptIn.objects.values_list("student_id", flat=True)), [self.other.pk])
        self.assertRedirects(self.submit("join"), self.url)

    def test_cutoff_preserves_closed_pool_and_requires_fresh_consent(self):
        self.submit("join")
        self.now.return_value = datetime(2026, 11, 19, 1, tzinfo=timezone.utc)
        for action in ("withdraw", "join"):
            self.assertContains(self.submit(action), "registration period has closed", status_code=409)
        self.assertTrue(WeeklyOptIn.objects.filter(student=self.student, drop_date=self.drop_date).exists())
        self.assertContains(self.client.get(self.url), "Join this drop")
        self.assertContains(self.client.get(self.url), "November 25")
        self.assertEqual(WeeklyOptIn.objects.count(), 1)
        next_week = self.client.post(self.url, {"action": "join", "drop_date": "2026-11-25"})
        self.assertRedirects(next_week, self.url)
        weeks = WeeklyOptIn.objects.filter(student=self.student).order_by("drop_date")
        self.assertEqual(
            list(weeks.values_list("drop_date", flat=True)),
            [self.drop_date, date(2026, 11, 25)],
        )

    def test_invalid_action_and_missing_csrf_token_cannot_change_registration(self):
        self.assertEqual(self.submit("unknown").status_code, 400)
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.student)
        response = browser.post(self.url, {"action": "join", "drop_date": self.drop_date})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(WeeklyOptIn.objects.exists())

    def test_match_history_shows_only_own_published_earlier_drops(self):
        unrelated = get_user_model().objects.create_user(username="unrelated")
        unrelated_partner = get_user_model().objects.create_user(username="unrelated-partner")

        def create_match(drop_date, student_a, student_b, published=True):
            run = DropRun.objects.create(
                drop_date=drop_date,
                status=DropRun.COMPLETE if published else DropRun.PENDING,
                algorithm_version="test",
            )
            a, b = sorted((student_a, student_b), key=lambda user: user.pk)
            return Match.objects.create(
                run=run,
                drop_date=drop_date,
                student_a=a,
                student_b=b,
                score=1,
                algorithm_version="test",
                published_at=datetime.now(timezone.utc) if published else None,
            )

        newest = create_match(date(2026, 11, 11), self.student, self.other)
        oldest = create_match(date(2026, 11, 4), self.student, self.other)
        current = create_match(self.drop_date, self.student, self.other)
        create_match(date(2026, 11, 2), self.student, self.other, published=False)
        create_match(date(2026, 11, 9), unrelated, unrelated_partner)

        response = self.client.get(self.url)

        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(
            [entry["drop_date"] for entry in response.context["match_history"]],
            [date(2026, 11, 11), date(2026, 11, 4)],
        )
        self.assertContains(response, "Your match history")
        self.assertContains(response, "classmate")
        self.assertContains(
            response, reverse("match-interact", args=[newest.public_id])
        )
        self.assertContains(
            response, reverse("match-interact", args=[oldest.public_id])
        )
        self.assertNotContains(
            response, reverse("match-interact", args=[current.public_id])
        )
        self.assertNotContains(response, "unrelated-partner")

    def test_cutoff_uses_new_york_time_across_daylight_saving_change(self):
        # At the October cutoff, the following drop is in standard time.
        october_cutoff = datetime(2026, 10, 29, 0, tzinfo=timezone.utc)
        november_cutoff = datetime(2026, 11, 5, 1, tzinfo=timezone.utc)
        self.assertEqual(upcoming_drop(october_cutoff), november_cutoff)


@skipUnless(connection.vendor == "postgresql", "Requires independent PostgreSQL transactions")
class ParallelRegistrationTests(TransactionTestCase):
    def test_simultaneous_submissions_create_one_entry(self):
        student = get_user_model().objects.create_user(username="parallel")
        self.client.force_login(student)
        url = reverse("weekly-drop")
        data = {"action": "join", "drop_date": "2026-11-18"}
        start = Barrier(4, timeout=10)

        def join(_):
            browser = Client()
            browser.cookies.update(self.client.cookies)
            try:
                start.wait()
                return browser.post(url, data).status_code
            finally:
                connections.close_all()

        before_cutoff = datetime(2026, 11, 18, 20, tzinfo=timezone.utc)
        with patch("drops.views.timezone.now", return_value=before_cutoff):
            with ThreadPoolExecutor(max_workers=4) as workers:
                self.assertEqual(list(workers.map(join, range(4))), [302] * 4)
        registrations = WeeklyOptIn.objects.filter(student=student, drop_date=data["drop_date"])
        self.assertEqual(registrations.count(), 1)
