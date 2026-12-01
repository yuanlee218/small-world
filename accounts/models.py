from django.conf import settings
from django.db import models
from django.db.models import Q

# Privacy policies a saved answer can be governed by.
# v1: a private answer is never tagged, matched on, or hinted at.
# v2: a private answer may be tagged and add to a pair's score, but it can
#     never make a pair eligible, supply a hint, or be revealed.
LEGACY_POLICY = "private_answers_excluded_v1"
V2_POLICY = "private_matching_public_reveal_v2"
LEGACY_QUESTION_KEY = "niche_topic"


class ProfileAnswerQuerySet(models.QuerySet):
    def public(self):
        return self.filter(is_private=False)

    def eligible_for_matching(self):
        """Answers that may make a pair eligible and be revealed."""
        return self.public().exclude(answer="")

    def eligible_for_hints(self):
        return self.eligible_for_matching()

    def eligible_for_tagging(self):
        """Public answers, plus private ones saved under the v2 policy."""
        return self.exclude(answer="").filter(
            Q(is_private=False) | Q(privacy_policy_version=V2_POLICY)
        )


class ProfileAnswer(models.Model):
    """One answer to one questionnaire question. A user has one per question."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile_answers",
    )
    question_key = models.CharField(max_length=50, default=LEGACY_QUESTION_KEY)
    prompt = models.CharField(
        max_length=200,
        default="What is a niche interest you have?",
    )
    answer = models.TextField()
    is_private = models.BooleanField(default=False)
    privacy_policy_version = models.CharField(max_length=60, default=LEGACY_POLICY)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ProfileAnswerQuerySet.as_manager()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "question_key"], name="unique_answer_per_question"
            ),
        ]

    def __str__(self):
        return f"{self.user.username}/{self.question_key}: {self.answer[:40]}"


class StudentProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="student_profile",
    )
    school = models.CharField(max_length=40, blank=True)
    class_year = models.CharField(max_length=4, blank=True)
    privacy_policy_version = models.CharField(max_length=60, blank=True)
    privacy_accepted_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username}: {self.school} {self.class_year}"


class KnownClassmate(models.Model):
    """A classmate the user already knows well; the pair is never matched.

    The email is kept even when it matches no account yet, and is resolved
    again before every drop. It is never shown to anyone but its owner.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="known_classmates",
    )
    email = models.EmailField(max_length=254)
    known_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "email"], name="unique_known_classmate_email"
            ),
        ]

    def __str__(self):
        return f"{self.user.username} knows {self.email}"
