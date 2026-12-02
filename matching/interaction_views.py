from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .cards import match_card
from .interactions import apply_action
from .models import Match


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def match_interact(request, public_id):
    if request.method == "POST":
        action = request.POST.get("action")
        if action not in {"accept", "skip", "confirm_meeting"}:
            return HttpResponseBadRequest("Unknown match action.")
        if not apply_action(public_id, request.user, action):
            messages.info(request, "This action is no longer available. Check the current match status below.")
        return redirect("match-interact", public_id=public_id)
    match = get_object_or_404(
        Match.objects.published().for_user(request.user).select_related("student_a", "student_b", "shared_tag"),
        public_id=public_id,
    )
    return render(request, "matching/match.html", {"match": match_card(match, request.user)})
