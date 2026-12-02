from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from matching import llm
from matching.evaluation import run_eval


class Command(BaseCommand):
    help = "Run the tagging evaluation set against the real model. Costs a few cents."

    def add_arguments(self, parser):
        parser.add_argument("--min-score", type=float, default=0.8,
                            help="Fail (exit 1) below this share of passing cases.")

    def handle(self, *args, **options):
        if not llm.is_configured():
            raise CommandError("Set OPENROUTER_API_KEY first.")
        results, score = run_eval()
        for r in results:
            mark = "PASS" if r["passed"] else "FAIL"
            self.stdout.write(f"{mark}  {r['kind']:<9} {r['input']}  ->  {r['detail']}")
        passed = sum(r["passed"] for r in results)
        line = f"{passed}/{len(results)} passed ({score:.0%}) with {settings.OPENROUTER_MODEL}"
        if score < options["min_score"]:
            raise CommandError(f"{line}; below the required {options['min_score']:.0%}.")
        self.stdout.write(self.style.SUCCESS(line))
