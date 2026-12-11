"""Explicit single-browser simulation for trusted fictional classmates only."""
from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404

from .interactions import apply_action, interaction_state
from .models import Match

DEMO_GROUP = "small-world-fictional-demo"


def is_demo_user(user):
    # A username prefix is a display hint, never authorization to act for someone.
    return user.groups.filter(name=DEMO_GROUP).exists()


def partner_display_name(user):
    name = user.first_name or user.username
    if is_demo_user(user) and name.lower().endswith(" (demo)"):
        name = name[:-7].rstrip()
    return name or "Classmate"


def demo_enabled_for(match, user):
    return (settings.SMALL_WORLD_DEMO_INTERACTIONS and match.involves(user)
            and is_demo_user(match.partner_of(user)))



@transaction.atomic
def apply_action_with_demo(public_id, user, action):
    """Persist the user's decision and a permitted fictional response atomically."""
    match = get_object_or_404(
        Match.objects.published().for_user(user).select_for_update(), public_id=public_id
    )
    changed = apply_action(public_id, user, action)
    match.refresh_from_db()
    if not demo_enabled_for(match, user) or not match.shared_interest_available():
        return changed
    state = interaction_state(match, user)
    if ((action == "accept" and state == "intent_waiting")
            or (action == "confirm_meeting" and state == "meeting_waiting")):
        return apply_action(public_id, match.partner_of(user), action) or changed
    return changed
