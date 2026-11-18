from datetime import date, datetime, timezone
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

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

    def test_cutoff_uses_new_york_time_across_daylight_saving_change(self):
        # At the October cutoff, the following drop is in standard time.
        october_cutoff = datetime(2026, 10, 29, 0, tzinfo=timezone.utc)
        november_cutoff = datetime(2026, 11, 5, 1, tzinfo=timezone.utc)
        self.assertEqual(upcoming_drop(october_cutoff), november_cutoff)
