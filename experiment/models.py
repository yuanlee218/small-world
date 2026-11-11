from django.db import models


class Visit(models.Model):
    class Variant(models.TextChoices):
        KUDOS = "kudos"
        THANKS = "thanks"

    visitor_id = models.UUIDField(unique=True)
    variant = models.CharField(max_length=6, choices=Variant.choices)
    impressed_at = models.DateTimeField(auto_now_add=True)
    clicked_at = models.DateTimeField(null=True)
