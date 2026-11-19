from django.conf import settings
from django.db import models


class WeeklyOptIn(models.Model):
    drop_date = models.DateField()
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["drop_date", "student"], name="unique_student_per_drop"
            ),
        ]
