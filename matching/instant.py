"""Match one joining student immediately, without rearranging existing pairs.

The weekly DropRun row is the shared lock used by the batch matcher too. All
candidates must still be opted in and unassigned when this transaction runs.
LLM work happens before locking; hints use the cached value or a safe fallback.
"""
import functools
import logging

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from accounts.questionnaire_backend import resolve_known_classmates
from drops.models import WeeklyOptIn
from . import engine, hints, llm, tagging
from .models import DropRun, Match, Tag
from .services import blocked_pairs, build_pool

logger = logging.getLogger(__name__)

MESSAGES = {
    "not_joined": "Join this drop before looking for a match.",
    "tags_pending": "Your answers are saved, but their interest tags are not ready yet. Try finding a match again shortly.",
    "public_interest": "We need a usable public interest to find your match. Edit your interests and leave at least one specific answer public.",
    "empty_pool": "There isn’t an available classmate in this drop yet. You’re signed up; try again when someone joins.",
    "no_overlap": "No available classmate shares a public interest with you yet. You can add another interest or try again as the pool grows.",
    "preview_pending": "An organizer is reviewing this drop’s pairs. Please try again shortly.",
}


def find_match_now(user, drop_date):
    existing = Match.objects.published().for_user(user).filter(drop_date=drop_date).first()
    if existing:
        return existing, None
    if not WeeklyOptIn.objects.filter(student=user, drop_date=drop_date).exists():
        return None, "not_joined"
    # Usually already tagged on questionnaire save. Retry only this student,
    # with a short timeout, never an LLM pass over the entire waiting pool.
    if tagging.answers_needing_tags(user) and llm.is_configured():
        try:
            tagging.tag_user(user, complete=functools.partial(llm.complete_json, timeout=(2, 5)))
        except llm.LLMError:
            logger.warning("Instant matching could not refresh tags for user %s", user.pk)
    resolve_known_classmates()
    run, _ = DropRun.objects.get_or_create(
        drop_date=drop_date, defaults={"algorithm_version": engine.ALGORITHM_VERSION}
    )
    with transaction.atomic():
        run = DropRun.objects.select_for_update().filter(pk=run.pk).first()
        if run is None:
            return None, "preview_pending"
        existing = Match.objects.for_user(user).filter(drop_date=drop_date).first()
        if existing:
            return (existing, None) if existing.published_at else (None, "preview_pending")
        if not WeeklyOptIn.objects.filter(student=user, drop_date=drop_date).exists():
            return None, "not_joined"
        # Do not silently publish or change an organizer's unpublished preview.
        if run.matches.filter(published_at__isnull=True).exists():
            return None, "preview_pending"
        participants, counts, community, theme_counts, pool_size, broad = build_pool(drop_date)
        assigned = {pk for pair in Match.objects.filter(drop_date=drop_date).values_list(
            "student_a_id", "student_b_id") for pk in pair}
        active_ids = set(get_user_model().objects.filter(is_active=True).values_list("pk", flat=True))
        available = [p for p in participants if p.id not in assigned and p.id in active_ids]
        me = next((p for p in available if p.id == user.pk), None)
        if me is None:
            return None, "tags_pending" if tagging.answers_needing_tags(user) else "public_interest"
        others = [p for p in available if p.id != user.pk]
        if not others:
            return None, "empty_pool"
        blocked = blocked_pairs(drop_date)
        candidates = []
        for other in others:
            if frozenset((me.id, other.id)) in blocked:
                continue
            pair = engine.score_pair(me, other, counts, community,
                                     theme_counts=theme_counts, theme_matching=False, broad=broad)
            if pair:
                candidates.append(pair)
        if not candidates:
            return None, "no_overlap"
        pair = min(candidates, key=lambda p: (-p.score, p.a, p.b))
        tag = Tag.objects.get(slug=pair.tag)
        now = timezone.now()
        match = Match.objects.create(
            run=run, drop_date=drop_date, student_a_id=pair.a, student_b_id=pair.b,
            shared_tag=tag, kind=pair.kind, is_complementary=pair.complementary,
            score=pair.score, score_breakdown=pair.breakdown,
            hint=tag.hint or hints.FALLBACK_HINT,
            suggested_activity=tag.activity or hints.FALLBACK_ACTIVITY,
            hint_source=tag.hint_source if tag.hint else "fallback",
            algorithm_version=engine.ALGORITHM_VERSION, published_at=now,
        )
        run.status, run.completed_at = DropRun.COMPLETE, now
        run.pool_size, run.eligible_count = pool_size, len(participants)
        run.pair_count = run.matches.count()
        run.save(update_fields=["status", "completed_at", "pool_size", "eligible_count", "pair_count"])
        return match, None


def withdraw_unmatched(user, drop_date):
    """Serialize withdrawal with pairing, so a withdrawn student is never chosen."""
    run, _ = DropRun.objects.get_or_create(
        drop_date=drop_date, defaults={"algorithm_version": engine.ALGORITHM_VERSION}
    )
    with transaction.atomic():
        if DropRun.objects.select_for_update().filter(pk=run.pk).first() is None:
            return False
        match = Match.objects.for_user(user).filter(drop_date=drop_date).first()
        if match:
            return False
        WeeklyOptIn.objects.filter(student=user, drop_date=drop_date).delete()
        return True
