"""Questionnaire presentation and validation. Persistence is supplied by Hugo's adapter."""
from datetime import date

from django import forms
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.validators import validate_email
from django.utils.module_loading import import_string

PRIVACY_POLICY = "private_matching_public_reveal_v2"
QUESTION_BANK = (
    ("niche_topic", "A niche topic I could talk about for 30 minutes…", "For example, the history of Japanese jazz records"),
    ("teach", "Something I could teach you in 20 minutes…", "For example, developing black-and-white film"),
    ("childhood", "As a kid, I was obsessed with…", "For example, identifying every bird in my neighborhood"),
    ("collect", "Something I collect or hoard…", "For example, vintage transit maps"),
    ("replay", "I keep rewatching, rereading, or replaying…", "Name a film, book, show, game or piece of music"),
    ("place", "A place I've lived that I still miss…", "Name the place and one specific thing you miss"),
    ("weekend", "My most unusual weekend ritual…", "For example, repairing old mechanical clocks"),
)


# Yale's official schools: https://www.yale.edu/yale-board-trustees/governance-history/laws
SCHOOL_CHOICES = (
    ("yale-college", "Yale College"),
    ("arts-sciences", "Graduate School of Arts and Sciences"),
    ("architecture", "School of Architecture"),
    ("art", "School of Art"),
    ("divinity", "Divinity School"),
    ("drama", "David Geffen School of Drama"),
    ("engineering", "School of Engineering and Applied Science"),
    ("environment", "School of the Environment"),
    ("global-affairs", "Jackson School of Global Affairs"),
    ("law", "Law School"),
    ("management", "School of Management"),
    ("medicine", "School of Medicine"),
    ("music", "School of Music"),
    ("nursing", "School of Nursing"),
    ("public-health", "School of Public Health"),
)


def question_bank():
    return getattr(settings, "SMALL_WORLD_QUESTIONS", QUESTION_BANK)


def get_questionnaire_backend():
    path = getattr(settings, "SMALL_WORLD_QUESTIONNAIRE_BACKEND", "")
    if not path:
        return None
    backend = import_string(path)()
    if getattr(backend, "privacy_policy", None) != PRIVACY_POLICY:
        raise ImproperlyConfigured("Questionnaire backend must implement the v2 privacy policy before enabling this UI.")
    return backend


class QuestionnaireForm(forms.Form):
    school = forms.ChoiceField(label="School")
    class_year = forms.ChoiceField(label="Graduation year")
    known_classmates = forms.CharField(
        label="Classmates you already know well", required=False, max_length=5000,
        widget=forms.Textarea(attrs={"rows": 4, "placeholder": "classmate@yale.edu\nanother.classmate@yale.edu"}),
        help_text="Optional. Enter their Yale email addresses, one per line. We won’t match you with them, even if only one of you lists the other. This list won’t be shown to classmates.",
    )

    def __init__(self, *args, user_email="", **kwargs):
        super().__init__(*args, **kwargs)
        self.user_email = user_email.strip().casefold()
        self.questions = tuple(question_bank())
        self.fields["school"].choices = [("", "Choose your school"), *getattr(settings, "SMALL_WORLD_SCHOOL_CHOICES", SCHOOL_CHOICES)]
        year = date.today().year
        self.fields["class_year"].choices = [("", "Choose your graduation year"), *getattr(settings, "SMALL_WORLD_CLASS_YEAR_CHOICES", [(str(y), str(y)) for y in range(year-1, year+5)])]
        for key, label, placeholder in self.questions:
            self.fields[f"answer_{key}"] = forms.CharField(
                label=label, required=False, max_length=200, strip=True,
                widget=forms.Textarea(attrs={"rows": 3, "maxlength": 200, "placeholder": placeholder,
                    "data-answer": "", "aria-describedby": f"id_answer_{key}_help id_answer_{key}_errors"}),
            )
            self.fields[f"private_{key}"] = forms.BooleanField(
                label="Keep this answer private", required=False,
                widget=forms.CheckboxInput(attrs={"aria-describedby": f"id_private_{key}_help"}),
            )

    def question_rows(self):
        return [{"key": key, "number": f"{i:02}", "answer": self[f"answer_{key}"], "private": self[f"private_{key}"]}
                for i, (key, _, _) in enumerate(self.questions, 1)]

    def clean_known_classmates(self):
        lines = self.cleaned_data["known_classmates"].splitlines()
        emails = []
        for line in lines:
            email = line.strip().casefold()
            if not email:
                continue
            validate_email(email)
            domain = email.rsplit("@", 1)[1]
            if domain != "yale.edu" and not domain.endswith(".yale.edu"):
                raise forms.ValidationError("Use Yale email addresses, one per line.")
            if email == self.user_email:
                raise forms.ValidationError("Leave your own email off this list.")
            if email not in emails:
                emails.append(email)
        if len(emails) > 50:
            raise forms.ValidationError("Enter no more than 50 classmates.")
        return "\n".join(emails)

    def clean(self):
        data = super().clean()
        answered = sum(bool(data.get(f"answer_{key}")) for key, _, _ in self.questions)
        if answered < 2:
            raise forms.ValidationError("Please answer at least two questions. You can choose any two.")
        return data

    def payload(self):
        """Call only after is_valid(). Blank answers mean clear, never silently retain."""
        return {
            "privacy_policy": PRIVACY_POLICY,
            "school": self.cleaned_data["school"],
            "class_year": self.cleaned_data["class_year"],
            "known_classmates": self.cleaned_data["known_classmates"].splitlines(),
            "answers": [{"question_key": key, "text": self.cleaned_data[f"answer_{key}"],
                         "is_private": self.cleaned_data[f"private_{key}"] if self.cleaned_data[f"answer_{key}"] else False}
                        for key, _, _ in self.questions],
        }
