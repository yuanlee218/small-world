import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction


class Command(BaseCommand):
    help = "Create or update the grader and organizer accounts and the fictional demo community."

    def handle(self, *args, **options):
        self._grader()
        self._organizer()
        if os.getenv("SEED_DEMO_DATA", "1") == "1":
            from matching.demo import seed_demo

            summary = seed_demo(password=os.getenv("DEMO_PASSWORD", ""))
            self.stdout.write(self.style.SUCCESS(f"Demo data ready: {summary}."))

    @transaction.atomic
    def _grader(self):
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

    @transaction.atomic
    def _organizer(self):
        """A staff account that may run the weekly matching. Optional."""
        password = os.getenv("ORGANIZER_PASSWORD")
        if not password:
            self.stdout.write("ORGANIZER_PASSWORD not set; no organizer account created.")
            return
        username = os.getenv("ORGANIZER_USERNAME", "organizer")
        user, _ = get_user_model().objects.get_or_create(
            username=username,
            defaults={"email": "organizer@example.com", "first_name": "Organizer"},
        )
        changed = []
        if not user.is_staff:
            user.is_staff = True
            changed.append("is_staff")
        if not user.check_password(password):
            user.set_password(password)
            changed.append("password")
        if changed:
            user.save(update_fields=changed)
        self.stdout.write(self.style.SUCCESS("Organizer account ready."))
