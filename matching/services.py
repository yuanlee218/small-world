"""Run one weekly drop: read the pool from the database, match it, publish.

Choosing the pairs (prepare_drop) and showing them to students (publish_drop)
are separate steps, so an organizer can look at a preview first. `run_drop`
does both. All of it is safe to call again for the same week: a published
drop is never recomputed, and pairs chosen earlier are kept until they are
published or deliberately discarded.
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
from .interactions import next_drop_cutoff
from .models import DropRun, Match, Tag, eligible_answer_tags

logger = logging.getLogger(__name__)

# Keep a web-triggered run inside the server's request timeout.
LLM_BUDGET_SECONDS = 45

# The server handles several requests at once, so one request can discard a
# preview while another is still working on it. The loser starts over; this is
# how many times before giving up.
ATTEMPTS = 3


def blocked_pairs(before_date):
    """Keep historical pairs blocked unless both accepted and neither met by cutoff."""
    older_matches = Match.objects.filter(drop_date__lt=before_date)
    now = timezone.now()
    rows = older_matches.values_list(
        "student_a_id", "student_b_id", "drop_date", "published_at",
        "accepted_a_at", "accepted_b_at", "met_a_at", "met_b_at",
        "skipped_a_at", "skipped_b_at",
    )
    blocked = set()
    for a, b, date, published, accepted_a, accepted_b, met_a, met_b, skipped_a, skipped_b in rows:
        cutoff = next_drop_cutoff(date)
        can_rematch = (
            published and accepted_a and accepted_b
            and not (met_a or met_b or skipped_a or skipped_b)
            and cutoff.date() <= before_date
            and now >= cutoff
        )
        if not can_rematch:
            blocked.add(frozenset((a, b)))
    return blocked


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


def prepare_drop(drop_date, triggered_by=None, use_llm=True, deadline=None):
    """Choose the pairs for `drop_date` and write their hints, without publishing.

    Students see nothing until publish_drop runs. Safe to repeat: pairs that
    were already chosen are kept, and a published drop is returned untouched.
    If another request discards the preview while this one is at work, this
    one starts over instead of failing.
    """
    if deadline is None:
        deadline = time.monotonic() + LLM_BUDGET_SECONDS if use_llm else time.monotonic() - 1
    for _ in range(ATTEMPTS):
        run = _prepare_once(drop_date, triggered_by, use_llm, deadline)
        if run is not None:
            return run
    raise RuntimeError(f"The drop of {drop_date} kept being recomputed by other requests.")


def _prepare_once(drop_date, triggered_by, use_llm, deadline):
    """One attempt at prepare_drop. Returns None if the run was discarded meanwhile."""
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

    # 2. Choose pairs once. A retry reuses what an earlier attempt already chose.
    with transaction.atomic():
        run = DropRun.objects.select_for_update().filter(pk=run.pk).first()
        if run is None:
            return None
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

    # 3. Write hints outside the transaction. They are stored on the tags.
    matches = list(run.matches.select_related("shared_tag"))
    hints.ensure_hints({m.shared_tag for m in matches if m.shared_tag_id}, deadline=deadline)
    return run


def publish_drop(run, deadline=None, expected_pairs=None):
    """Make the chosen pairs of `run` visible to students, all at once.

    Returns the published run. Returns None, publishing nothing, when this
    preview no longer exists because it was discarded, or when it no longer
    holds `expected_pairs` pairs: an organizer must only ever publish what was
    on the screen. Safe to repeat: a published drop is returned untouched.
    """
    if deadline is None:
        deadline = time.monotonic() + LLM_BUDGET_SECONDS
    with transaction.atomic():
        run = DropRun.objects.select_for_update().filter(pk=run.pk).first()
        if run is None:
            return None
        if run.status == DropRun.COMPLETE:
            return run
        matches = list(run.matches.select_related("shared_tag"))
        if expected_pairs is not None and len(matches) != expected_pairs:
            return None
        now = timezone.now()
        for match in matches:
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
                run.drop_date, run.pair_count, run.eligible_count, run.pool_size)
    return run


def discard_preview(drop_date):
    """Throw away the unpublished pairs of a drop so they are chosen afresh.

    Returns True if there was something to discard. A published drop is never
    touched. The run row goes too, so the next preview is a new run with a new
    id: that id is how a Publish click is tied to the preview it came from.
    """
    with transaction.atomic():
        run = DropRun.objects.select_for_update().filter(drop_date=drop_date).first()
        if run is None or run.status == DropRun.COMPLETE:
            return False
        run.delete()  # takes its unpublished matches with it
        return True


def run_drop(drop_date, triggered_by=None, use_llm=True):
    """Match everyone opted in to `drop_date` and publish in one go. Returns the DropRun."""
    deadline = time.monotonic() + LLM_BUDGET_SECONDS if use_llm else time.monotonic() - 1
    for _ in range(ATTEMPTS):
        run = prepare_drop(drop_date, triggered_by=triggered_by, use_llm=use_llm, deadline=deadline)
        published = publish_drop(run, deadline=deadline)
        if published is not None:
            return published
    raise RuntimeError(f"The drop of {drop_date} kept being recomputed by other requests.")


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
