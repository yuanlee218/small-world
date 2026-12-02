from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .models import Match


def interaction_state(match, user):
    if match.skipped_a_at or match.skipped_b_at:
        return "skipped"
    if match.met_a_at and match.met_b_at:
        return "revealed"
    side = "a" if user.pk == match.student_a_id else "b"
    if match.accepted_a_at and match.accepted_b_at:
        return "meeting_waiting" if getattr(match, f"met_{side}_at") else "mutual"
    return "intent_waiting" if getattr(match, f"accepted_{side}_at") else "matched"


@transaction.atomic
def apply_action(public_id, user, action):
    match = get_object_or_404(
        Match.objects.published().for_user(user).select_for_update(), public_id=public_id
    )
    now = timezone.now()
    state = interaction_state(match, user)
    side = "a" if user.pk == match.student_a_id else "b"
    if action == "accept" and state == "matched":
        field = f"accepted_{side}_at"
    elif action == "skip" and state == "matched":
        field = f"skipped_{side}_at"
    elif action == "confirm_meeting" and state == "mutual":
        if not match.shared_interest_available():
            return False
        field = f"met_{side}_at"
    else:
        return False
    setattr(match, field, now)
    match.save(update_fields=[field])
    return True
