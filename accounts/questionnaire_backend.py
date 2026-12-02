"""Database storage behind the multi-question questionnaire page.

The page (accounts/questionnaire.py, questionnaire_views.py) only ever calls
`load(user)` and `save(user, payload)`. Everything about tables stays here.
"""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.dispatch import Signal
from django.utils import timezone

from .models import V2_POLICY, KnownClassmate, ProfileAnswer, StudentProfile
from .questionnaire import SCHOOL_CHOICES, question_bank

MAX_ANSWER_LENGTH = 200
MAX_KNOWN_CLASSMATES = 50
ALLOWED_PAYLOAD_KEYS = {"privacy_policy", "school", "class_year", "known_classmates", "answers"}
ALLOWED_ANSWER_KEYS = {"question_key", "text", "is_private"}

# Sent after a questionnaire is committed. The matching app listens and tags
# the new answers; storage itself never depends on the matching app.
questionnaire_saved = Signal()


def resolve_known_classmates(queryset=None):
    """Link stored emails to accounts. Returns how many rows changed.

    Matching is by the account's email, ignoring case. Yale aliases
    (netid@ vs first.last@) cannot be told apart without a directory, so an
    email that matches no account stays stored and is tried again later.
    """
    rows = KnownClassmate.objects.all() if queryset is None else queryset
    users = {
        email.casefold(): pk
        for pk, email in get_user_model().objects.exclude(email="").values_list("pk", "email")
    }
    changed = 0
    for row in rows:
        target = users.get(row.email.casefold())
        if target == row.user_id:
            target = None
        if target != row.known_user_id:
            row.known_user_id = target
            row.save(update_fields=["known_user"])
            changed += 1
    return changed


class QuestionnaireBackend:
    privacy_policy = V2_POLICY

    def load(self, user):
        keys = [key for key, _, _ in question_bank()]
        saved = {
            answer.question_key: answer
            for answer in ProfileAnswer.objects.filter(user=user, question_key__in=keys)
        }
        profile = StudentProfile.objects.filter(user=user).first()
        return {
            "school": profile.school if profile else "",
            "class_year": profile.class_year if profile else "",
            "known_classmates": list(
                KnownClassmate.objects.filter(user=user).order_by("pk").values_list("email", flat=True)
            ),
            "answers": [
                {"question_key": key, "text": saved[key].answer, "is_private": saved[key].is_private}
                for key in keys
                if key in saved and saved[key].answer.strip()
            ],
        }

    def save(self, user, payload):
        cleaned = self._validate(user, payload)
        with transaction.atomic():
            for key, (text, is_private, prompt) in cleaned["answers"].items():
                if not text:
                    ProfileAnswer.objects.filter(user=user, question_key=key).delete()
                    continue
                ProfileAnswer.objects.update_or_create(
                    user=user,
                    question_key=key,
                    defaults={
                        "answer": text,
                        "is_private": is_private,
                        "prompt": prompt[:200],
                        "privacy_policy_version": V2_POLICY,
                    },
                )
            StudentProfile.objects.update_or_create(
                user=user,
                defaults={
                    "school": cleaned["school"],
                    "class_year": cleaned["class_year"],
                    "privacy_policy_version": V2_POLICY,
                    "privacy_accepted_at": timezone.now(),
                },
            )
            emails = cleaned["known_classmates"]
            KnownClassmate.objects.filter(user=user).exclude(email__in=emails).delete()
            existing = set(KnownClassmate.objects.filter(user=user).values_list("email", flat=True))
            KnownClassmate.objects.bulk_create(
                KnownClassmate(user=user, email=email) for email in emails if email not in existing
            )
            resolve_known_classmates(KnownClassmate.objects.filter(user=user))
            transaction.on_commit(
                lambda: questionnaire_saved.send_robust(sender=type(self), user=user)
            )

    def _validate(self, user, payload):
        """Reject anything the page should never send. Raises ValueError."""
        if not isinstance(payload, dict) or set(payload) - ALLOWED_PAYLOAD_KEYS:
            raise ValueError("Unexpected questionnaire fields.")
        if payload.get("privacy_policy") != V2_POLICY:
            raise ValueError("Unsupported privacy policy.")

        school = payload.get("school", "")
        schools = {code for code, _ in getattr(settings, "SMALL_WORLD_SCHOOL_CHOICES", SCHOOL_CHOICES)}
        if school not in schools:
            raise ValueError("Unknown school.")
        class_year = str(payload.get("class_year", ""))
        if not (class_year.isdigit() and len(class_year) == 4):
            raise ValueError("Unknown graduation year.")

        prompts = {key: label for key, label, _ in question_bank()}
        answers = {}
        raw_answers = payload.get("answers")
        if not isinstance(raw_answers, list):
            raise ValueError("Answers must be a list.")
        for item in raw_answers:
            if not isinstance(item, dict) or set(item) - ALLOWED_ANSWER_KEYS:
                raise ValueError("Unexpected answer fields.")
            key = item.get("question_key")
            if key not in prompts or key in answers:
                raise ValueError("Unknown or repeated question.")
            text = item.get("text", "")
            if not isinstance(text, str):
                raise ValueError("Answer text must be a string.")
            text = text.strip()
            if len(text) > MAX_ANSWER_LENGTH:
                raise ValueError("Answer is too long.")
            answers[key] = (text, bool(item.get("is_private")) and bool(text), prompts[key])
        if sum(bool(text) for text, _, _ in answers.values()) < 2:
            raise ValueError("At least two answers are required.")

        raw_emails = payload.get("known_classmates", [])
        if not isinstance(raw_emails, list) or len(raw_emails) > MAX_KNOWN_CLASSMATES:
            raise ValueError("Invalid classmate list.")
        emails = []
        own = (user.email or "").strip().casefold()
        for email in raw_emails:
            if not isinstance(email, str) or "@" not in email or len(email) > 254:
                raise ValueError("Invalid classmate email.")
            email = email.strip().casefold()
            if email == own:
                raise ValueError("Leave your own email off the list.")
            if email not in emails:
                emails.append(email)
        return {"school": school, "class_year": class_year, "answers": answers,
                "known_classmates": emails}
