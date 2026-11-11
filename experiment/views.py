from fractions import Fraction
from hashlib import sha1
from secrets import choice
from uuid import uuid4

from django.conf import settings
from django.core.signing import BadSignature
from django.db.models import Count
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from .models import Visit

COOKIE = "small_world_ab_visitor"
COOKIE_AGE = 60 * 60 * 24 * 365


def check_hash(team_hash):
    nickname = settings.TEAM_NICKNAME
    if not nickname or sha1(nickname.encode("utf-8")).hexdigest()[:7] != team_hash:
        raise Http404


@never_cache
@require_http_methods(["GET", "POST"])
def experiment(request, team_hash):
    check_hash(team_hash)
    try:
        visitor_id = request.get_signed_cookie(COOKIE, max_age=COOKIE_AGE)
    except (KeyError, BadSignature):
        visitor_id = None

    if request.method == "POST":
        if visitor_id:
            Visit.objects.filter(visitor_id=visitor_id, clicked_at__isnull=True).update(
                clicked_at=timezone.now()
            )
        return redirect("experiment", team_hash=team_hash)

    visit, _ = Visit.objects.get_or_create(
        visitor_id=visitor_id or uuid4(),
        defaults={"variant": choice(Visit.Variant.values)},
    )
    response = render(request, "experiment.html", {
        "variant": visit.variant,
        "members": settings.TEAM_MEMBERS,
    })
    if not visitor_id:
        response.set_signed_cookie(
            COOKIE, str(visit.visitor_id), max_age=COOKIE_AGE,
            secure=not settings.DEBUG, httponly=True, samesite="Lax",
        )
    return response


@never_cache
@require_GET
def stats(request, team_hash):
    check_hash(team_hash)
    counts = {variant: {"impressions": 0, "clicks": 0} for variant in Visit.Variant.values}
    for row in Visit.objects.values("variant").annotate(
        impressions=Count("pk"), clicks=Count("clicked_at")
    ):
        counts[row["variant"]] = {"impressions": row["impressions"], "clicks": row["clicks"]}

    def rate(variant):
        count = counts[variant]
        return Fraction(count["clicks"], count["impressions"] or 1)

    return JsonResponse({"preferred": max(counts, key=rate), **counts})
