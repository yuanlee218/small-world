from datetime import datetime, time, timedelta

from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponseBadRequest
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from matching.models import Match

from .models import WeeklyOptIn


def upcoming_drop(now):
    local_now = timezone.localtime(now, timezone.get_default_timezone())
    wednesday = local_now.date() + timedelta(days=(2 - local_now.weekday()) % 7)
    cutoff = datetime.combine(wednesday, time(20), tzinfo=local_now.tzinfo)
    if local_now >= cutoff:
        cutoff += timedelta(weeks=1)
    return cutoff


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def weekly_drop(request):
    cutoff = upcoming_drop(timezone.now())
    drop_date = cutoff.date()
    registration = {"drop_date": drop_date, "student": request.user}
    closed = False

    if request.method == "POST":
        if request.POST.get("drop_date") != drop_date.isoformat():
            # An old form must never change a different week's registration.
            closed = True
        elif request.POST.get("action") == "join":
            WeeklyOptIn.objects.get_or_create(**registration)
            messages.success(request, "You’re signed up for this drop.")
            return redirect("weekly-drop")
        elif request.POST.get("action") == "withdraw":
            WeeklyOptIn.objects.filter(**registration).delete()
            messages.success(request, "You’ve withdrawn from this drop.")
            return redirect("weekly-drop")
        else:
            return HttpResponseBadRequest("Unknown registration action.")

    matches = (
        Match.objects.published()
        .for_user(request.user)
        .filter(drop_date__lt=drop_date)
        .select_related("student_a", "student_b")
        .order_by("-drop_date")
    )
    match_history = []
    for match in matches:
        partner = match.partner_of(request.user)
        match_history.append({
            "drop_date": match.drop_date,
            "partner_name": partner.first_name or partner.username,
            "url": reverse("match-interact", args=[match.public_id]),
        })

    return render(
        request,
        "drops/weekly_drop.html",
        {
            "cutoff": cutoff,
            "joined": WeeklyOptIn.objects.filter(**registration).exists(),
            "closed": closed,
            "match_history": match_history,
        },
        status=409 if closed else 200,
    )
