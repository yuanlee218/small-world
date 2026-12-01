from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .forms import ProfileAnswerForm
from .models import LEGACY_QUESTION_KEY, ProfileAnswer
from drops.models import WeeklyOptIn
from drops.views import upcoming_drop
from .questionnaire import get_questionnaire_backend
from matching.cards import match_card_for


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def dashboard(request):
    backend = get_questionnaire_backend()
    if backend is not None:
        if request.method == "POST":
            messages.info(request, "Please use the updated questionnaire to save your interests.")
            return redirect("questionnaire")
        profile = backend.load(request.user)
        answered = sum(bool(answer["text"].strip()) for answer in profile.get("answers", []))
        cutoff = upcoming_drop(timezone.now())
        return render(request, "dashboard.html", {
            "questionnaire_enabled": True, "saved_answer_count": answered,
            "has_answers": answered >= 2, "cutoff": cutoff,
            "joined": WeeklyOptIn.objects.filter(student=request.user, drop_date=cutoff.date()).exists(),
            "match": match_card_for(request.user),
        })
    profile_answer, _ = ProfileAnswer.objects.get_or_create(
        user=request.user,
        question_key=LEGACY_QUESTION_KEY,
        defaults={"answer": ""},
    )

    if request.method == "POST":
        post_data = request.POST.copy()
        if "is_private" not in post_data:
            private_value = post_data.get("private", post_data.get("visibility", "")).lower()
            if private_value in ("true", "1", "yes", "on", "private"):
                post_data["is_private"] = "on"
        if "answer" not in post_data and "interest" in post_data:
            post_data["answer"] = post_data["interest"]
        form = ProfileAnswerForm(post_data, instance=profile_answer)
        if form.is_valid():
            form.save()
            messages.success(request, "Your interest has been saved.")
            return redirect("dashboard")
    else:
        form = ProfileAnswerForm(instance=profile_answer)

    cutoff = upcoming_drop(timezone.now())
    return render(request, "dashboard.html", {
        "form": form,
        "has_answers": bool(profile_answer.answer),
        "cutoff": cutoff,
        "joined": WeeklyOptIn.objects.filter(student=request.user, drop_date=cutoff.date()).exists(),
    })
