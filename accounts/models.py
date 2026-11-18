from django.conf import settings
from django.db import models


class ProfileAnswerQuerySet(models.QuerySet):
    def public(self):
        return self.filter(is_private=False)

    def eligible_for_matching(self):
        return self.public().exclude(answer="")

    def eligible_for_hints(self):
        return self.eligible_for_matching()


class ProfileAnswer(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile_answer",
    )
    prompt = models.CharField(
        max_length=200,
        default="What is a niche interest you have?",
    )
    answer = models.TextField()
    is_private = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ProfileAnswerQuerySet.as_manager()

    def __str__(self):
        return f"{self.user.username}: {self.answer[:40]}"
