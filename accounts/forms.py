from django import forms

from .models import ProfileAnswer


class ProfileAnswerForm(forms.ModelForm):
    class Meta:
        model = ProfileAnswer
        fields = ("answer", "is_private")
        widgets = {
            "answer": forms.Textarea(attrs={
                "rows": 4,
                "maxlength": 500,
                "placeholder": "For example, collecting unusual maps",
                "aria-describedby": "answer-help answer-errors",
            }),
        }
        labels = {
            "answer": "Niche interest",
            "is_private": "Keep this answer private",
        }
        help_texts = {
            "answer": "A playful, specific interest makes a better overlap.",
            "is_private": "Private answers are never used for matching or hints.",
        }
