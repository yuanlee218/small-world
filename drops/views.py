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
    from matching.instant import MESSAGES, find_match_now, withdraw_unmatched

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
            match, reason = find_match_now(request.user, drop_date)
            if match:
                messages.success(request, "Your connection is ready. Say hello!")
                return redirect("match-interact", public_id=match.public_id)
            messages.info(request, MESSAGES[reason])
            return redirect("weekly-drop")
        elif request.POST.get("action") == "withdraw":
            if withdraw_unmatched(request.user, drop_date):
                messages.success(request, "You’ve withdrawn from this drop.")
            else:
                messages.info(request, "You already have a match. Open your connection to see the available actions.")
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
            "current_match": Match.objects.published().for_user(request.user).filter(drop_date=drop_date).first(),
            "demo_pool": WeeklyOptIn.objects.filter(drop_date=drop_date, student__username__startswith="sw-demo-").exists(),
        },
        status=409 if closed else 200,
    )
