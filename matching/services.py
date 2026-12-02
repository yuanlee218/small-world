"""Run one weekly drop: read the pool from the database, match it, publish.

Safe to call again for the same week. A finished run is never recomputed, and
a run interrupted before publishing keeps the pairs it already chose.
"""

import logging
import time
from collections import defaultdict

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from accounts.models import KnownClassmate, StudentProfile
from accounts.questionnaire_backend import resolve_known_classmates
from drops.models import WeeklyOptIn

from . import engine, hints, tagging
from .models import DropRun, Match, Tag, eligible_answer_tags

logger = logging.getLogger(__name__)

# Keep a web-triggered run inside the server's request timeout.
LLM_BUDGET_SECONDS = 45


def blocked_pairs(before_date):
    """Pairs that must never be matched again.

    Agreed rule: a pair is blocked once it was revealed or either person
    skipped; a pair that never got to meet may be matched again. Skips and
    confirmations live in Part 3's participant records, which do not exist yet,
    so for now every earlier match blocks its pair. Narrow this once they do.
    """
    return {
        frozenset(pair)
        for pair in Match.objects.filter(drop_date__lt=before_date).values_list("student_a_id", "student_b_id")
    }


def build_pool(drop_date):
    """Returns (participants, tag_counts, community, theme_counts, pool_size, broad).

    `broad` is the set of tag slugs that name a whole field rather than a
    specific interest.
    """
    pool_ids = set(WeeklyOptIn.objects.filter(drop_date=drop_date).values_list("student_id", flat=True))

    public = defaultdict(set)
    private = defaultdict(set)
    teach = defaultdict(set)
    learn = defaultdict(set)
    themes = defaultdict(dict)
    holders = defaultdict(set)
    theme_holders = defaultdict(set)
    broad = set()
    for row in eligible_answer_tags():
        answer = row.answer
        if not (hasattr(answer, "tagging") and answer.tagging.is_current()):
            continue
        user_id, slug = answer.user_id, row.tag.slug
        holders[slug].add(user_id)
        if row.tag.is_broad:
            broad.add(slug)
        if answer.is_private:
            private[user_id].add(slug)
        else:
            public[user_id].add(slug)
            themes[user_id][slug] = row.tag.theme
            if row.tag.theme:
                theme_holders[row.tag.theme].add(user_id)
        if answer.question_key == "teach":
            teach[user_id].add(slug)
        elif answer.question_key == "learn":
            learn[user_id].add(slug)

    tag_counts = {slug: len(users) for slug, users in holders.items()}
    theme_counts = {theme: len(users) for theme, users in theme_holders.items()}
    community = len({user for users in holders.values() for user in users})

    profiles = {p.user_id: p for p in StudentProfile.objects.filter(user_id__in=pool_ids)}
    known = defaultdict(set)
    for user_id, other in KnownClassmate.objects.filter(
        user_id__in=pool_ids, known_user__isnull=False
    ).values_list("user_id", "known_user_id"):
        known[user_id].add(other)

    # History: the headline of each person's latest match, and whether their
    # latest finished drop left them without a match.
    last_tag = {}
    previous = Match.objects.filter(drop_date__lt=drop_date, shared_tag__isnull=False).order_by("drop_date")
    for a, b, slug in previous.values_list("student_a_id", "student_b_id", "shared_tag__slug"):
        last_tag[a] = last_tag[b] = slug
    unmatched = set()
    last_run = DropRun.objects.filter(status=DropRun.COMPLETE, drop_date__lt=drop_date).order_by("-drop_date").first()
    if last_run:
        joined = set(WeeklyOptIn.objects.filter(drop_date=last_run.drop_date).values_list("student_id", flat=True))
        paired = {
            user for pair in last_run.matches.values_list("student_a_id", "student_b_id") for user in pair
        }
        unmatched = joined - paired

    participants = [
        engine.Participant(
            id=user_id,
            public=frozenset(public[user_id]),
            private=frozenset(private[user_id]),
            teach=frozenset(teach[user_id]),
            learn=frozenset(learn[user_id]),
            themes=dict(themes[user_id]),
            school=profiles[user_id].school if user_id in profiles else "",
            class_year=profiles[user_id].class_year if user_id in profiles else "",
            known=frozenset(known[user_id]),
            last_tag=last_tag.get(user_id),
            was_unmatched=user_id in unmatched,
        )
        for user_id in sorted(pool_ids)
        if public[user_id]  # nobody can be matched without a public tag
    ]
    return participants, tag_counts, community, theme_counts, len(pool_ids), frozenset(broad)


def run_drop(drop_date, triggered_by=None, use_llm=True):
    """Match everyone opted in to `drop_date` and publish. Returns the DropRun."""
    deadline = time.monotonic() + LLM_BUDGET_SECONDS if use_llm else time.monotonic() - 1

    run, _ = DropRun.objects.get_or_create(
        drop_date=drop_date,
        defaults={"algorithm_version": engine.ALGORITHM_VERSION, "triggered_by": triggered_by},
    )
    if run.status == DropRun.COMPLETE:
        return run

    # 1. Prepare inputs. Both steps are safe to repeat.
    resolve_known_classmates()
    if use_llm:
        pool_users = get_user_model().objects.filter(
            pk__in=WeeklyOptIn.objects.filter(drop_date=drop_date).values("student_id")
        )
        tagging.tag_pending(pool_users, deadline=deadline)

    # 2. Choose pairs once. A retry reuses what an interrupted run already chose.
    with transaction.atomic():
        run = DropRun.objects.select_for_update().get(pk=run.pk)
        if run.status == DropRun.COMPLETE:
            return run
        if not run.matches.exists():
            participants, tag_counts, community, theme_counts, pool_size, broad = build_pool(drop_date)
            pairs = engine.match_pool(
                participants, tag_counts, community,
                blocked=blocked_pairs(drop_date),
                theme_counts=theme_counts,
                theme_matching=settings.SMALL_WORLD_THEME_MATCHING,
                broad=broad,
            )
            tags = {t.slug: t for t in Tag.objects.filter(slug__in={p.tag for p in pairs if p.kind == "specific"})}
            Match.objects.bulk_create(
                Match(
                    run=run, drop_date=drop_date, student_a_id=pair.a, student_b_id=pair.b,
                    kind=pair.kind,
                    shared_tag=tags[pair.tag] if pair.kind == "specific" else None,
                    shared_theme="" if pair.kind == "specific" else pair.tag,
                    is_complementary=pair.complementary, score=pair.score,
                    score_breakdown=pair.breakdown, algorithm_version=engine.ALGORITHM_VERSION,
                )
                for pair in pairs
            )
            run.pool_size, run.eligible_count, run.pair_count = pool_size, len(participants), len(pairs)
            run.save(update_fields=["pool_size", "eligible_count", "pair_count"])

    # 3. Write hints outside the transaction, then publish everything at once.
    matches = list(run.matches.select_related("shared_tag"))
    hints.ensure_hints({m.shared_tag for m in matches if m.shared_tag_id}, deadline=deadline)
    with transaction.atomic():
        run = DropRun.objects.select_for_update().get(pk=run.pk)
        if run.status == DropRun.COMPLETE:
            return run
        now = timezone.now()
        for match in run.matches.select_related("shared_tag"):
            if match.shared_tag_id:
                tag = match.shared_tag
                match.hint, match.suggested_activity, match.hint_source = tag.hint, tag.activity, tag.hint_source
            else:
                match.hint, match.suggested_activity, match.hint_source = hints.theme_hint(
                    match.shared_theme, deadline=deadline
                )
            match.published_at = now
            match.save(update_fields=["hint", "suggested_activity", "hint_source", "published_at"])
        run.status, run.completed_at = DropRun.COMPLETE, now
        run.save(update_fields=["status", "completed_at"])
    logger.info("Drop %s published: %s pairs from %s eligible of %s opted in",
                drop_date, run.pair_count, run.eligible_count, run.pool_size)
    return run


def current_match_state(user):
    """What the signed-in user should see for their latest drop.

    Returns (state, match). State is None (not opted in anywhere), "waiting",
    "no_match", or "matched". Part 3 refines "matched" into its later states.
    """
    opt_in = WeeklyOptIn.objects.filter(student=user).order_by("-drop_date").first()
    if opt_in is None:
        return None, None
    match = (
        Match.objects.published().for_user(user).filter(drop_date=opt_in.drop_date)
        .select_related("student_a", "student_b", "shared_tag").first()
    )
    if match:
        return "matched", match
    if DropRun.objects.filter(drop_date=opt_in.drop_date, status=DropRun.COMPLETE).exists():
        return "no_match", None
    return "waiting", None
