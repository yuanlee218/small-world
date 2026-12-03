"""Build the signed-in participant's dashboard card."""

from django.urls import reverse

from smallworld.ui import make_match_card

from .interactions import interaction_state
from .services import current_match_state


def match_card_for(user):
    state, match = current_match_state(user)
    if match is None:
        return make_match_card(state) if state else None
    return match_card(match, user)


def match_card(match, user):
    state = interaction_state(match, user)
    available = state not in {"skipped", "expired"} and match.shared_interest_available()
    if not available and state in {"mutual", "meeting_waiting", "revealed"}:
        state = "interest_unavailable"
    partner = match.partner_of(user)
    hint = match.hint if available and state != "revealed" else ""
    if hint and match.suggested_activity:
        hint = f"{hint} Idea: {match.suggested_activity}"
    return make_match_card(
        state,
        partner_name=partner.first_name or partner.username,
        hint=hint,
        shared_interest=match.reveal_text() if available and state == "revealed" else "",
        action_url=reverse("match-interact", args=[match.public_id]),
    )
