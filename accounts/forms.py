from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm, UsernameField
from django.db.models import Q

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




class SignupForm(UserCreationForm):
    # Store the normalized email as the unique Django username, so simultaneous
    # registrations are protected by the existing database uniqueness constraint.
    username = forms.EmailField(label="Email address", max_length=150,
        widget=forms.EmailInput(attrs={"autocomplete": "email"}),
        help_text="Use any valid email address. You’ll use it to log in.")
    first_name = forms.CharField(label="Display name", max_length=150,
        widget=forms.TextInput(attrs={"autocomplete": "name"}),
        help_text="This is the name your match will see.")

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("first_name", "username")

    def clean_username(self):
        email = self.cleaned_data["username"].strip().casefold()
        if get_user_model().objects.filter(Q(username__iexact=email) | Q(email__iexact=email)).exists():
            raise forms.ValidationError("An account with this email already exists. Please log in.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = user.username
        if commit:
            user.save()
        return user


class LoginForm(AuthenticationForm):
    username = UsernameField(label="Email address or username",
        widget=forms.TextInput(attrs={"autofocus": True, "autocomplete": "username"}))

    def clean_username(self):
        value = self.cleaned_data["username"].strip()
        return value.casefold() if "@" in value else value
