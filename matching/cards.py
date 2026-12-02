"""Hand the dashboard a match card for the signed-in user.

This covers what Part 1 knows: waiting, matched, or no match. Accept, skip
and meeting confirmation belong to Part 3, which should replace the state and
pass a real action_url here. Until then the card's buttons render disabled.
"""

from smallworld.ui import make_match_card

from .services import current_match_state


def display_name(user):
    return user.first_name or user.username


def match_card_for(user):
    state, match = current_match_state(user)
    if state is None:
        return None
    if match is None:
        return make_match_card(state)
    if not match.shared_interest_available():
        # The answer behind this match was hidden or changed: show nothing from it.
        return make_match_card("matched", partner_name=display_name(match.partner_of(user)))
    hint = match.hint
    if match.suggested_activity:
        hint = f"{hint} Idea: {match.suggested_activity}"
    return make_match_card("matched", partner_name=display_name(match.partner_of(user)), hint=hint)
