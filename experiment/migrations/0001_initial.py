from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(
            name="Visit",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("visitor_id", models.UUIDField(unique=True)),
                ("variant", models.CharField(choices=[("kudos", "Kudos"), ("thanks", "Thanks")], max_length=6)),
                ("impressed_at", models.DateTimeField(auto_now_add=True)),
                ("clicked_at", models.DateTimeField(null=True)),
            ],
        ),
    ]
