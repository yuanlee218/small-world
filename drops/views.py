from datetime import datetime, time, timedelta

from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponseBadRequest
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .models import WeeklyOptIn


def upcoming_drop(now):
    local_now = timezone.localtime(now, timezone.get_default_timezone())
    wednesday = local_now.date() + timedelta(days=(2 - local_now.weekday()) % 7)
    cutoff = datetime.combine(wednesday, time(20), tzinfo=local_now.tzinfo)
    if local_now >= cutoff:
        cutoff += timedelta(weeks=1)
    return cutoff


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

    return render(
        request,
        "drops/weekly_drop.html",
        {
            "cutoff": cutoff,
            "joined": WeeklyOptIn.objects.filter(**registration).exists(),
            "closed": closed,
        },
        status=409 if closed else 200,
    )
