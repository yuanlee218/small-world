from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from matching import llm
from matching.evaluation import run_hint_eval


class Command(BaseCommand):
    help = "Write hints for the evaluation labels with the real model and check them. Costs under a cent."

    def add_arguments(self, parser):
        parser.add_argument("--min-score", type=float, default=0.9,
                            help="Fail (exit 1) below this share of labels with a usable hint and activity.")

    def handle(self, *args, **options):
        if not llm.is_configured():
            raise CommandError("Set OPENROUTER_API_KEY first.")
        results, score = run_hint_eval()
        for r in results:
            mark = "PASS" if r["passed"] else "FAIL"
            note = "" if r["first_try"] or not r["passed"] else "  (second request)"
            self.stdout.write(f"{mark}  {r['label']:<28} {r['hint'] or 'generic line'} | {r['activity']}{note}")
        passed = sum(r["passed"] for r in results)
        first = sum(r["first_try"] for r in results)
        line = (f"{passed}/{len(results)} usable ({score:.0%}), {first} of them on the first request, "
                f"with {settings.OPENROUTER_MODEL}")
        if score < options["min_score"]:
            raise CommandError(f"{line}; below the required {options['min_score']:.0%}.")
        self.stdout.write(self.style.SUCCESS(line))
