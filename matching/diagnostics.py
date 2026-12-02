"""Explain a drop to the organizer before it is published.

Two questions: which answers are still waiting for tags, and why does each
person without a match have none. Read-only, and computed from the database
as it is now, so it describes a preview that was just made. It is not shown
for drops published earlier, whose answers may have changed since.
"""

from collections import defaultdict

from django.conf import settings
from django.contrib.auth import get_user_model

from accounts.models import ProfileAnswer
from accounts.questionnaire import question_bank
from drops.models import WeeklyOptIn

from . import engine, tagging
from .models import eligible_answer_tags
from .services import blocked_pairs, build_pool

REASONS = {
    "no_answers": "Has no answer the matching may use yet.",
    "not_tagged": "Their answers are not tagged yet: the model was unavailable or ran out of time.",
    "no_interest": "The tagger found no interest it could use in their answers.",
    "private_only": "All of their tagged answers are private. A match needs one interest that is public for both people.",
    "no_overlap": "Nobody else in this drop shares a public interest with them.",
    "only_excluded": "The only people who share an interest are classmates they already know or were matched with before.",
    "outcompeted": "Shares an interest with someone here, but each possible partner was a better fit with another person.",
}


def pending_summary(user_ids):
    """How much is still waiting for tags. Returns (answers, people)."""
    pending = tagging.pending_answers(user_ids)
    return len(pending), len({answer.user_id for answer in pending})


def explain_unmatched(drop_date, paired_ids):
    """Why each signed-up person outside `paired_ids` has no match.

    Returns [{"user", "reason", "text"}] ordered by username. `reason` is a
    key of REASONS.
    """
    pool_ids = set(WeeklyOptIn.objects.filter(drop_date=drop_date).values_list("student_id", flat=True))
    left = pool_ids - set(paired_ids)
    if not left:
        return []

    participants, tag_counts, community, theme_counts, _, broad = build_pool(drop_date)
    by_id = {p.id: p for p in participants}
    blocked = blocked_pairs(drop_date)

    # What each remaining person has given the matching to work with.
    keys = [key for key, _, _ in question_bank()]
    usable, current = defaultdict(int), defaultdict(int)
    answers = (
        ProfileAnswer.objects.eligible_for_tagging()
        .filter(user_id__in=left, question_key__in=keys)
        .select_related("tagging")
    )
    for answer in answers:
        if answer.answer.strip():
            usable[answer.user_id] += 1
            current[answer.user_id] += hasattr(answer, "tagging") and answer.tagging.is_current()
    has_tags = {
        row.answer.user_id
        for row in eligible_answer_tags().filter(answer__user_id__in=left)
        if hasattr(row.answer, "tagging") and row.answer.tagging.is_current()
    }

    def reason_for(user_id):
        me = by_id.get(user_id)
        if me is None:  # no public tag, so never a candidate
            if not usable[user_id]:
                return "no_answers"
            if user_id in has_tags:
                return "private_only"
            return "not_tagged" if current[user_id] < usable[user_id] else "no_interest"
        others = [p for p in participants if p.id != user_id]
        possible = [
            p for p in others
            if frozenset((user_id, p.id)) not in blocked and engine.score_pair(
                me, p, tag_counts, community, theme_counts=theme_counts,
                theme_matching=settings.SMALL_WORLD_THEME_MATCHING, broad=broad,
            ) is not None
        ]
        if possible:
            return "outcompeted"
        return "only_excluded" if any(me.public & p.public for p in others) else "no_overlap"

    users = get_user_model().objects.filter(pk__in=left).order_by("username")
    return [{"user": user, "reason": reason, "text": REASONS[reason]}
            for user in users for reason in [reason_for(user.pk)]]
