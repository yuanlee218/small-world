from django.apps import AppConfig


class MatchingConfig(AppConfig):
    name = "matching"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        from accounts.questionnaire_backend import questionnaire_saved

        from .tagging import on_questionnaire_saved

        questionnaire_saved.connect(on_questionnaire_saved, dispatch_uid="matching.tag_on_save")
