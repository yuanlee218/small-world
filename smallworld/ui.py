"""Presentational match states; matching and persistence belong to the backend.

Only call make_match_card after checking the current user's match membership.
The backend must derive state from persisted decisions, never from query input.
"""

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.http import require_GET


MATCH_STATES = {
    "waiting": ("In the pool", "Waiting for your match", "You’re signed up. Check back for your connection."),
    "matched": ("New match", "Meet your classmate", "A little hint to get the conversation started."),
    "intent_waiting": ("Waiting for a reply", "You’re up for meeting", "Your classmate hasn’t accepted yet. There’s nothing else you need to do right now."),
    "mutual": ("Both interested", "You’re both up for meeting", "Arrange a time together. Confirm below only after you’ve actually met."),
    "meeting_waiting": ("One confirmation left", "You’ve confirmed your meeting", "Your shared interest will appear after your classmate confirms too."),
    "revealed": ("Connection discovered", "Here’s your common ground", "You both confirmed that you met. The mystery is yours to keep exploring."),
    "expired": ("Expired", "This match has ended", "The next drop has started. You can join another drop."),
    "skipped": ("Skipped", "This match is closed", "No problem. You can choose to join a future drop."),
    "interest_unavailable": ("Unavailable", "Shared interest unavailable", "The answers behind this match are no longer available to share."),
    "no_match": ("No match this time", "No connection for this drop", "Not every drop finds a match. You can try again in a future drop."),
}


def make_match_card(state, *, partner_name="", hint="", shared_interest="", action_url=""):
    """Return a minimal UI payload, excluding unrevealed interests entirely.

action_url must be the team's reversed, authorized POST endpoint. Empty means
read-only: controls render disabled. That endpoint must enforce membership,
valid transitions, CSRF and two persisted meeting confirmations before reveal.
"""
    if state not in MATCH_STATES:
        raise ValueError(f"Unknown match state: {state}")
    badge, title, description = MATCH_STATES[state]
    card = {"state": state, "badge": badge, "title": title, "description": description,
            "action_url": action_url}
    if state in {"matched", "intent_waiting", "mutual", "meeting_waiting", "revealed"}:
        card.update(partner_name=partner_name, hint=hint)
    if state == "revealed":
        card["shared_interest"] = shared_interest
    actions = {
        "matched": [("accept", "I’d like to meet", True), ("skip", "Skip this match", False)],
        "mutual": [("confirm_meeting", "We’ve met — confirm", True)],
    }
    card["actions"] = [dict(value=value, label=label, primary=primary)
                       for value, label, primary in actions.get(state, [])]
    return card


@login_required
@require_GET
def ui_preview(request):
    """Local development gallery only. Never mutates real registrations/matches."""
    if not settings.DEBUG:
        raise Http404
    state = request.GET.get("state", "matched")
    if state not in MATCH_STATES:
        raise Http404
    return render(request, "ui_preview.html", {
        "state": state,
        "states": MATCH_STATES,
        "match": make_match_card(
            state, partner_name="Alex Chen",
            hint="You both enjoy keeping something from the past alive.",
            shared_interest="Repairing vintage film cameras",
        ),
    })
