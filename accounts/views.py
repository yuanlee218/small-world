from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .forms import ProfileAnswerForm
from .models import ProfileAnswer


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def dashboard(request):
    profile_answer, _ = ProfileAnswer.objects.get_or_create(
        user=request.user,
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
            return redirect("dashboard")
    else:
        form = ProfileAnswerForm(instance=profile_answer)

    return render(request, "dashboard.html", {"form": form})
