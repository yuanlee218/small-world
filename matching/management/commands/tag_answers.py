from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from accounts.models import ProfileAnswer
from matching import llm
from matching.tagging import tag_pending


class Command(BaseCommand):
    help = "Tag every answer that is new or was edited since it was last tagged."

    def handle(self, *args, **options):
        if not llm.is_configured():
            raise CommandError("Set OPENROUTER_API_KEY first.")
        users = get_user_model().objects.filter(
            pk__in=ProfileAnswer.objects.eligible_for_tagging().values("user_id")
        )
        tagged, failed = tag_pending(users)
        self.stdout.write(self.style.SUCCESS(f"Tagged {tagged} students; {failed} failed."))
