# Small World frontend: Friendly UI preview adaptation

The visual reference is [Friendly UI kit by Victor Allegret](https://www.figma.com/community/file/1173905012746425347/friendly-ui), specifically the [author's component preview](https://dribbble.com/shots/19911085-Friendly-UI-kit). This implementation adapts its light theme to Small World. The user explicitly approved estimating parameters from the preview. No original Figma components or design tokens were extracted; this is **not an exact source-token implementation**. The earlier cream/green/serif concept is not used.

## Visual mapping

| Preview feature | Implementation estimate |
| --- | --- |
| Clean sans-serif typography | Locally hosted Open Sans, 400–700; font family is an estimate |
| Pale gray canvas, white cards | `#f7f9fb`, `#ffffff` |
| Bright blue primary buttons and selected borders | `#064bff`, subtle gradient ending `#0841df` |
| Dark text, muted secondary copy | `#0b1530`, `#52617b` |
| Fine cool gray borders | `#e3e8ef` |
| Rounded cards, tighter controls | 12px cards, 4px controls |
| Light card elevation | `0 1px 2px #13244214` |
| Small blue status chips / initial avatars | Shared `.badge` / `.avatar` classes |
| Selected plan card | Blue-bordered registration and new-match cards |
| Two-button dialog action row | Accept/skip and meeting-confirmation controls |

Tokens live at the top of `smallworld/static/smallworld/ui.css`. Open Sans is distributed under the bundled SIL Open Font License. The reference preview is not shipped as a UI image. No third-party design library is misrepresented as Friendly UI.

## Run and inspect

```sh
python -m venv .venv
.venv/bin/pip install -r requirements.txt
export DJANGO_DEBUG=1
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py runserver
```

Log in with your local account. Visit `/dashboard` and `/weekly-drop/` for real profile persistence and registration. Visit `/dev/ui/?state=matched` for the component gallery. The gallery requires login and `DEBUG=True`, uses fictional data, has disabled mutation buttons, and returns 404 in production. It does not write match data.

## Existing working journey

- Login, interest entry/editing and privacy control, save feedback, current registration shown on dashboard.
- Join, withdraw, refresh persistence and stale-week protection use the existing backend.
- Shared navigation, date card, action styles, validation feedback, desktop/mobile layout, local fonts.
- Registration remains independent of profile completeness, preserving the team's current behavior.

## Match component handoff

`smallworld.ui.make_match_card()` creates the payload for `components/match_card.html`. Supply it as the dashboard's `match` context variable after the matching/interaction backend is ready.

States: `waiting`, `matched`, `intent_waiting`, `mutual`, `meeting_waiting`, `revealed`, `skipped`, `no_match`.

```python
# In the authorized backend view, after deriving state from persisted data:
context['match'] = make_match_card(
    persisted_state,
    partner_name=partner_display_name,
    hint=public_answer_hint,
    shared_interest=authorized_shared_interest,
    action_url=reverse('your-real-match-action', args=[match_id]),
)
```

The endpoint name above is illustrative; no matching endpoint is invented by this PR. An empty `action_url` disables all action buttons. When wired, the component sends CSRF-protected POSTs with `action=accept`, `skip` or `confirm_meeting`. The backend must validate match membership and transitions, prevent duplicate actions, and derive state from persisted decisions. Agreeing to meet is **not** proof of meeting. Both persisted meeting confirmations are required before `revealed`. Never trust a requested state or CSS visibility for authorization. `make_match_card` excludes `shared_interest` from every unrevealed payload; templates also restrict rendering to `revealed`. Private answers must never be used for hints or matching.

The frontend does not implement matching, contact exchange, persisted acceptance/skip/confirmation, or production deployment. Those remain team integration tasks.

## Static files and deployment

WhiteNoise serves bundled CSS/fonts. `start.sh` collects static assets before migrations and Gunicorn; retain this startup command on Render. Production uses a hashed static manifest. No migration is introduced by this frontend change.

## Validation

Run `DJANGO_DEBUG=1 .venv/bin/python manage.py test accounts drops experiment` and `DJANGO_DEBUG=1 .venv/bin/python manage.py check`. The PostgreSQL concurrent-registration test is skipped with SQLite. Browser evidence and production-style asset checks are recorded in the completion notes for this change.

Verified locally on November 30, 2026:

- Django suite: 15 tests, 14 passed and 1 PostgreSQL-only test skipped; system check clean.
- Browser: login, interest save/success feedback, refresh persistence, interest anchor navigation and joining a real local weekly registration succeeded.
- Desktop 1440px and mobile 390px inspected; dashboard and all eight match previews have no horizontal overflow at 390px.
- Shared interest absent from HTML in all seven unrevealed gallery states.
- `DEBUG=False` + Gunicorn/WhiteNoise: home, hashed CSS and bundled font returned HTTP 200.
- Screenshots are local artifacts under `output/playwright/` (gitignored), not production acceptance evidence.
