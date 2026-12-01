import csv
import sys
from datetime import date

from django.core.management.base import BaseCommand, CommandError

from matching.models import Match

HEADER = ["match_id", "drop_date", "student_a_id", "student_b_id", "shared_tag_id", "hint",
          "published_at_utc", "algorithm_version"]


class Command(BaseCommand):
    help = ("Print a drop's pairs as matches_output.csv (docs/mgt656/contracts). "
            "Private backend data: it names the shared interest, so never publish it.")

    def add_arguments(self, parser):
        parser.add_argument("date", help="Drop date (YYYY-MM-DD).")

    def handle(self, *args, **options):
        try:
            drop_date = date.fromisoformat(options["date"])
        except ValueError:
            raise CommandError("Use a date like 2026-12-02.")
        writer = csv.writer(sys.stdout)
        writer.writerow(HEADER)
        matches = Match.objects.published().filter(drop_date=drop_date).select_related(
            "student_a", "student_b", "shared_tag").order_by("pk")
        for m in matches:
            writer.writerow([
                m.public_id, m.drop_date.isoformat(), m.student_a.username, m.student_b.username,
                m.shared_tag.slug if m.shared_tag_id else f"theme:{m.shared_theme}", m.hint,
                m.published_at.strftime("%Y-%m-%dT%H:%M:%SZ"), m.algorithm_version,
            ])
