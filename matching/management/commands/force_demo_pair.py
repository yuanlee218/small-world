from datetime import date

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from drops.models import WeeklyOptIn
from matching import engine
from matching.models import DropRun, Match, Tag
from matching.services import blocked_pairs, build_pool


PAIR_USERNAMES = ("demo-tess", "demo-nora")
PAIR_TAG = "lego-building-pair"


class Command(BaseCommand):
    help = "Replace the published demo matches for Tess and Nora with their acceptance pair."

    def add_arguments(self, parser):
        parser.add_argument("--drop-date", required=True, type=date.fromisoformat)
        parser.add_argument("--confirm", action="store_true")

    @transaction.atomic
    def handle(self, *args, drop_date, confirm, **options):
        if not confirm:
            raise CommandError("Pass --confirm to replace the published demo match assignments.")

        run = DropRun.objects.select_for_update().filter(drop_date=drop_date).first()
        if run is None or run.status != DropRun.COMPLETE:
            raise CommandError(f"No published drop exists for {drop_date}.")

        User = get_user_model()
        users = list(User.objects.filter(username__in=PAIR_USERNAMES).order_by("username"))
        if {user.username for user in users} != set(PAIR_USERNAMES):
            raise CommandError("Both demo-tess and demo-nora must exist.")
        tess, nora = (next(user for user in users if user.username == name) for name in PAIR_USERNAMES)
        if not WeeklyOptIn.objects.filter(drop_date=drop_date, student=tess).exists() or not WeeklyOptIn.objects.filter(
            drop_date=drop_date, student=nora
        ).exists():
            raise CommandError(f"Both demo accounts must be opted in for {drop_date}.")

        existing = list(
            Match.objects.select_for_update().filter(run=run).filter(
                Q(student_a__in=(tess, nora)) | Q(student_b__in=(tess, nora))
            )
        )
        if any({match.student_a_id, match.student_b_id} == {tess.pk, nora.pk} for match in existing):
            self.stdout.write(self.style.SUCCESS(f"demo-tess and demo-nora are already paired for {drop_date}."))
            return

        if frozenset((tess.pk, nora.pk)) in blocked_pairs(drop_date):
            raise CommandError("This pair is blocked by its previous match history.")

        participants, tag_counts, community, theme_counts, _, broad = build_pool(drop_date)
        by_id = {participant.id: participant for participant in participants}
        if tess.pk not in by_id or nora.pk not in by_id:
            raise CommandError("Both demo accounts need a current public interest to be matched.")
        pair = engine.score_pair(
            by_id[tess.pk],
            by_id[nora.pk],
            tag_counts,
            community,
            theme_counts=theme_counts,
            theme_matching=settings.SMALL_WORLD_THEME_MATCHING,
            broad=broad,
        )
        if pair is None or pair.kind != Match.SPECIFIC or pair.tag != PAIR_TAG:
            raise CommandError("The expected shared Lego acceptance interest is unavailable.")

        tag = Tag.objects.filter(slug=PAIR_TAG).first()
        if tag is None:
            raise CommandError("The seeded Lego acceptance tag is missing.")
        for match in existing:
            match.delete()

        now = timezone.now()
        Match.objects.create(
            run=run,
            drop_date=drop_date,
            student_a_id=pair.a,
            student_b_id=pair.b,
            kind=pair.kind,
            shared_tag=tag,
            score=pair.score,
            score_breakdown=pair.breakdown,
            hint=tag.hint,
            suggested_activity=tag.activity,
            hint_source=tag.hint_source,
            algorithm_version=run.algorithm_version,
            published_at=now,
        )
        run.pair_count = run.matches.count()
        run.save(update_fields=["pair_count"])
        self.stdout.write(
            self.style.SUCCESS(
                f"Paired demo-tess and demo-nora for published drop {drop_date}; "
                f"removed {len(existing)} previous demo assignments."
            )
        )
