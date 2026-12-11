"""Build the signed-in participant's dashboard card."""

from django.urls import reverse

from smallworld.ui import make_match_card

from .interactions import interaction_state
from .demo_interactions import demo_enabled_for, is_demo_user, partner_display_name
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
    card = make_match_card(
        state,
        partner_name=partner_display_name(partner),
        hint=hint,
        shared_interest=match.reveal_text() if available and state == "revealed" else "",
        action_url=reverse("match-interact", args=[match.public_id]),
    )

    if available and state != "revealed":
        card["suggested_activity"] = match.suggested_activity
    if state in {"mutual", "meeting_waiting", "revealed"} and partner.email:
        from urllib.parse import quote
        card["contact_url"] = "mailto:" + quote(partner.email, safe="@.") + "?subject=Small%20World%20%E2%80%94%20let%E2%80%99s%20meet"
    card["demo_partner"] = is_demo_user(partner) or partner.username.startswith(("demo-", "sw-demo-"))
    card["demo_mode"] = demo_enabled_for(match, user)
    if card["demo_mode"]:
        descriptions = {
            "matched": "Start by accepting this fictional connection.",
            "intent_waiting": "Your classmate is accepting…",
            "mutual": "They accepted. Confirm a simulated meeting to reveal your connection.",
            "meeting_waiting": "Your classmate is confirming…",
            "revealed": "Connection discovered. Your conversation is ready.",
        }
        card["description"] = descriptions.get(state, card["description"])
        for action in card["actions"]:
            if action["value"] == "confirm_meeting":
                action["label"] = "Confirm meeting"
    if card["demo_mode"] and state == "revealed":
        card["chat_url"] = reverse("demo-chat", args=[match.public_id])
    if card["demo_mode"] and available and state in {"intent_waiting", "meeting_waiting"}:
        card["auto_action"] = "accept" if state == "intent_waiting" else "confirm_meeting"
    return card
