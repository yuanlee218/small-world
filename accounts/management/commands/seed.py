import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction


class Command(BaseCommand):
    help = "Create or update the dedicated grader account."

    @transaction.atomic
    def handle(self, *args, **options):
        username = os.getenv("GRADER_USERNAME", "grader")
        password = os.getenv("GRADER_PASSWORD")
        if not password:
            raise CommandError("Set GRADER_PASSWORD before running seed.")
        user, _ = get_user_model().objects.get_or_create(
            username=username,
            defaults={"email": "grader@example.com", "first_name": "Grader"},
        )
        if user.is_staff or user.is_superuser:
            raise CommandError("Choose a dedicated, unprivileged grader username.")
        if not user.check_password(password):
            user.set_password(password)
            user.save(update_fields=["password"])
        self.stdout.write(self.style.SUCCESS("Grader account ready."))
