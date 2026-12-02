from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from drops.models import WeeklyOptIn
from drops.views import upcoming_drop

from . import llm
from .models import DropRun
from .services import build_pool, run_drop


def full_name(user):
    return user.get_full_name() or user.username


def staff_only(view):
    """Organizer pages: signed in and marked as staff, otherwise 403."""

    @login_required
    def wrapped(request, *args, **kwargs):
        if not request.user.is_staff:
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapped


@never_cache
@staff_only
@require_http_methods(["GET", "POST"])
def drops(request):
    drop_date = upcoming_drop(timezone.now()).date()
    if request.method == "POST":
        try:
            requested = date.fromisoformat(request.POST.get("drop_date", ""))
        except ValueError:
            raise Http404
        if not WeeklyOptIn.objects.filter(drop_date=requested).exists():
            messages.info(request, "Nobody has joined that drop yet, so there is nothing to match.")
            return redirect("staff-drops")
        already = DropRun.objects.filter(drop_date=requested, status=DropRun.COMPLETE).exists()
        run = run_drop(requested, triggered_by=request.user)
        if already:
            messages.info(request, "That drop was already matched. Nothing was changed.")
        else:
            messages.success(request, f"Matched {run.pair_count} pairs for {run.drop_date:%b %d}.")
        return redirect("staff-drop-detail", drop_date=run.drop_date.isoformat())

    participants, _, community, _, pool_size, _ = build_pool(drop_date)
    return render(request, "matching/drops.html", {
        "drop_date": drop_date,
        "pool_size": pool_size,
        "eligible_count": len(participants),
        "community": community,
        "current_run": DropRun.objects.filter(drop_date=drop_date).first(),
        "runs": DropRun.objects.order_by("-drop_date")[:20],
        "llm_ready": llm.is_configured(),
    })


@never_cache
@staff_only
@require_http_methods(["GET"])
def drop_detail(request, drop_date):
    try:
        parsed = date.fromisoformat(drop_date)
    except ValueError:
        raise Http404
    run = get_object_or_404(DropRun, drop_date=parsed)
    matches = list(
        run.matches.select_related("student_a", "student_b", "shared_tag").order_by("-score")
    )
    paired = {m.student_a_id for m in matches} | {m.student_b_id for m in matches}
    unmatched = [
        full_name(o.student)
        for o in WeeklyOptIn.objects.filter(drop_date=parsed).select_related("student").order_by("student__username")
        if o.student_id not in paired
    ]
    rows = [{
        "a": full_name(m.student_a), "b": full_name(m.student_b),
        "interest": m.shared_tag.label if m.shared_tag_id else f"{m.shared_theme} (theme)",
        "complementary": m.is_complementary, "score": m.score,
        "broad": bool(m.shared_tag_id and m.shared_tag.is_broad),
        "multipliers": m.score_breakdown.get("multipliers", {}),
        "shared_public": m.score_breakdown.get("shared_public", 0),
        "shared_private": m.score_breakdown.get("shared_private", 0),
        "hint": m.hint, "activity": m.suggested_activity, "hint_source": m.hint_source,
    } for m in matches]
    return render(request, "matching/drop_detail.html", {"run": run, "rows": rows, "unmatched": unmatched})
