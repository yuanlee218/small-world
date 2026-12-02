from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from drops.views import upcoming_drop
from matching.services import run_drop


class Command(BaseCommand):
    help = "Match everyone signed up for a weekly drop and publish the pairs. Safe to repeat."

    def add_arguments(self, parser):
        parser.add_argument("--date", help="Drop date (YYYY-MM-DD). Defaults to the upcoming drop.")
        parser.add_argument("--no-llm", action="store_true", help="Skip tagging and hint writing.")

    def handle(self, *args, **options):
        try:
            drop_date = date.fromisoformat(options["date"]) if options["date"] else upcoming_drop(timezone.now()).date()
        except ValueError:
            raise CommandError("Use --date YYYY-MM-DD.")
        run = run_drop(drop_date, use_llm=not options["no_llm"])
        self.stdout.write(self.style.SUCCESS(
            f"Drop {run.drop_date}: {run.pair_count} pairs from {run.eligible_count} eligible "
            f"of {run.pool_size} signed up ({run.status})."
        ))
