from datetime import date
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.db.models import Q
from django.test import TestCase
from django.utils import timezone

from accounts.models import ProfileAnswer, StudentProfile
from drops.models import WeeklyOptIn

from .models import AnswerTag, AnswerTagging, DropRun, Match, Tag, text_hash


class ForceDemoPairTests(TestCase):
    def setUp(self):
        users = get_user_model()
        self.tess = users.objects.create_user(username="demo-tess")
        self.nora = users.objects.create_user(username="demo-nora")
        self.alex = users.objects.create_user(username="demo-alex")
        self.sam = users.objects.create_user(username="demo-sam")
        self.drop_date = date(2026, 12, 9)
        now = timezone.now()
        self.run = DropRun.objects.create(
            drop_date=self.drop_date,
            status=DropRun.COMPLETE,
            algorithm_version="test",
            pair_count=2,
        )
        for user, school in (
            (self.tess, "management"),
            (self.nora, "law"),
            (self.alex, "management"),
            (self.sam, "management"),
        ):
            StudentProfile.objects.create(user=user, school=school, class_year="2027")
            WeeklyOptIn.objects.create(drop_date=self.drop_date, student=user)

        tag = Tag.objects.create(
            slug="lego-building-pair",
            label="lego building",
            theme="construction toys",
            hint="The Lego hint.",
            activity="The Lego activity.",
            hint_source="seed",
        )
        for user, text in (
            (self.tess, "Lego, entire cities on my bedroom floor"),
            (self.nora, "Building a Lego set start to finish in one sitting"),
        ):
            answer = ProfileAnswer.objects.create(
                user=user,
                question_key="weekend",
                answer=text,
                is_private=False,
            )
            AnswerTagging.objects.create(answer=answer, text_hash=text_hash(text), source="seed")
            AnswerTag.objects.create(answer=answer, tag=tag, raw_tag=text)

        now = timezone.now()
        Match.objects.create(
            run=self.run,
            drop_date=self.drop_date,
            student_a=self.tess,
            student_b=self.alex,
            score=1,
            algorithm_version="test",
            published_at=now,
        )
        Match.objects.create(
            run=self.run,
            drop_date=self.drop_date,
            student_a=self.nora,
            student_b=self.sam,
            score=1,
            algorithm_version="test",
            published_at=now,
        )

    def test_requires_explicit_confirmation(self):
        with self.assertRaisesMessage(CommandError, "Pass --confirm"):
            call_command("force_demo_pair", drop_date=self.drop_date.isoformat())
        self.assertEqual(Match.objects.filter(run=self.run).count(), 2)

    def test_replaces_only_the_named_demo_assignments_in_published_run(self):
        output = StringIO()
        call_command(
            "force_demo_pair",
            drop_date=self.drop_date.isoformat(),
            confirm=True,
            stdout=output,
        )

        pair = Match.objects.filter(run=self.run).filter(
            Q(student_a=self.tess, student_b=self.nora)
            | Q(student_a=self.nora, student_b=self.tess)
        ).get()
        self.assertEqual({pair.student_a_id, pair.student_b_id}, {self.tess.pk, self.nora.pk})
        self.assertEqual(pair.shared_tag.slug, "lego-building-pair")
        self.assertEqual(pair.hint, "The Lego hint.")
        self.assertEqual(pair.suggested_activity, "The Lego activity.")
        self.assertFalse(Match.objects.filter(run=self.run, student_a=self.tess, student_b=self.alex).exists())
        self.assertFalse(Match.objects.filter(run=self.run, student_a=self.nora, student_b=self.sam).exists())
        self.assertEqual(self.run.matches.count(), 1)
        self.run.refresh_from_db()
        self.assertEqual(self.run.pair_count, 1)
        self.assertIn("Paired demo-tess and demo-nora", output.getvalue())

    def test_is_idempotent_when_pair_is_already_published(self):
        Match.objects.filter(run=self.run).delete()
        tag = Tag.objects.get(slug="lego-building-pair")
        Match.objects.create(
            run=self.run,
            drop_date=self.drop_date,
            student_a=self.tess,
            student_b=self.nora,
            shared_tag=tag,
            score=1,
            algorithm_version="test",
            published_at=timezone.now(),
        )
        call_command("force_demo_pair", drop_date=self.drop_date.isoformat(), confirm=True, stdout=StringIO())
        self.assertEqual(Match.objects.filter(run=self.run).count(), 1)
