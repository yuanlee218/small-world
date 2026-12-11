from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .cards import match_card
from .demo_interactions import apply_action_with_demo
from .models import Match


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def match_interact(request, public_id):
    if request.method == "POST":
        action = request.POST.get("action")
        if action not in {"accept", "skip", "confirm_meeting"}:
            return HttpResponseBadRequest("Unknown match action.")
        if not apply_action_with_demo(public_id, request.user, action):
            messages.info(request, "This action is no longer available. Check the current match status below.")
        return redirect("match-interact", public_id=public_id)
    match = get_object_or_404(
        Match.objects.published().for_user(request.user).select_related("student_a", "student_b", "shared_tag"),
        public_id=public_id,
    )
    card = match_card(match, request.user)
    if request.headers.get("Accept") == "application/json":
        return JsonResponse({"state": card["state"]})
    if card["demo_mode"] and card["state"] == "revealed":
        return redirect("demo-chat", public_id=public_id)
    return render(request, "matching/match.html", {"match": card})
