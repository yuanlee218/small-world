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

from . import diagnostics, llm
from .models import DropRun
from .services import build_pool, discard_preview, prepare_drop, publish_drop

ACTIONS = ("preview", "recompute", "publish")


def full_name(user):
    return user.get_full_name() or user.username


def pairs(count):
    return f"{count} pair{'' if count == 1 else 's'}"


def preview_token(run):
    """Names the preview a page showed, so Publish can only publish that one.

    A recompute makes a new run, so its id changes; the pair count covers a
    run whose pairs were chosen after the page was loaded.
    """
    return f"{run.pk}:{run.pair_count}"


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
    """The organizer's page. Matching is two steps: preview, then publish."""
    drop_date = upcoming_drop(timezone.now()).date()
    if request.method == "POST":
        try:
            requested = date.fromisoformat(request.POST.get("drop_date", ""))
        except ValueError:
            raise Http404
        action = request.POST.get("action", "preview")
        if action not in ACTIONS:
            raise Http404
        if not WeeklyOptIn.objects.filter(drop_date=requested).exists():
            messages.info(request, "Nobody has joined that drop yet, so there is nothing to match.")
            return redirect("staff-drops")
        run = DropRun.objects.filter(drop_date=requested).first()
        if run is not None and run.status == DropRun.COMPLETE:
            messages.info(request, "That drop is already published. Nothing was changed.")
        elif action == "publish":
            if run is None:
                messages.info(request, "Preview the drop first, then publish it.")
                return redirect("staff-drops")
            published = None
            if request.POST.get("preview") == preview_token(run):
                published = publish_drop(run, expected_pairs=run.pair_count)
            if published is None:
                messages.info(
                    request,
                    "The preview changed while this page was open, so nothing was published. "
                    "Check the pairs again, then publish.",
                )
            else:
                messages.success(
                    request,
                    f"Published {pairs(published.pair_count)} for {published.drop_date:%b %d}. "
                    "Students can see their match now.",
                )
        else:
            if action == "recompute":
                discard_preview(requested)
            run = prepare_drop(requested, triggered_by=request.user)
            if run.status == DropRun.COMPLETE:
                messages.info(request, "That drop is already published. Nothing was changed.")
            else:
                messages.success(
                    request, f"Preview ready: {pairs(run.pair_count)} for {run.drop_date:%b %d}. Nothing is published yet."
                )
        return redirect("staff-drop-detail", drop_date=requested.isoformat())

    participants, _, community, _, pool_size, _ = build_pool(drop_date)
    pool_ids = WeeklyOptIn.objects.filter(drop_date=drop_date).values_list("student_id", flat=True)
    pending_answers, pending_people = diagnostics.pending_summary(list(pool_ids))
    return render(request, "matching/drops.html", {
        "drop_date": drop_date,
        "pool_size": pool_size,
        "eligible_count": len(participants),
        "community": community,
        "pending_answers": pending_answers,
        "pending_people": pending_people,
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
    is_preview = run.status != DropRun.COMPLETE
    matches = list(
        run.matches.select_related("student_a", "student_b", "shared_tag").order_by("-score")
    )
    paired = {m.student_a_id for m in matches} | {m.student_b_id for m in matches}
    opt_ins = list(
        WeeklyOptIn.objects.filter(drop_date=parsed).select_related("student").order_by("student__username")
    )

    def shown(match, field, tag_field):
        # A preview has not copied the hint onto the match yet; it is still on the tag.
        return getattr(match, field) or (getattr(match.shared_tag, tag_field) if match.shared_tag_id else "")

    rows = [{
        "a": full_name(m.student_a), "b": full_name(m.student_b),
        "interest": m.shared_tag.label if m.shared_tag_id else f"{m.shared_theme} (theme)",
        "complementary": m.is_complementary, "score": m.score,
        "broad": bool(m.shared_tag_id and m.shared_tag.is_broad),
        "multipliers": m.score_breakdown.get("multipliers", {}),
        "shared_public": m.score_breakdown.get("shared_public", 0),
        "shared_private": m.score_breakdown.get("shared_private", 0),
        "hint": shown(m, "hint", "hint"), "activity": shown(m, "suggested_activity", "activity"),
        "hint_source": shown(m, "hint_source", "hint_source"),
    } for m in matches]
    context = {
        "run": run, "rows": rows, "is_preview": is_preview,
        "unmatched": [full_name(o.student) for o in opt_ins if o.student_id not in paired],
    }
    if is_preview:
        pending_answers, pending_people = diagnostics.pending_summary([o.student_id for o in opt_ins])
        context.update({
            "preview_token": preview_token(run),
            "reasons": [{"name": full_name(r["user"]), "text": r["text"]}
                        for r in diagnostics.explain_unmatched(parsed, paired)],
            "pending_answers": pending_answers,
            "pending_people": pending_people,
            "signed_up_now": len(opt_ins),
            "generic_hints": sum(row["hint_source"] == "fallback" for row in rows),
        })
    return render(request, "matching/drop_detail.html", context)
