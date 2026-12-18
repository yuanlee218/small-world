# Small World frontend: The Index preview adaptation

> This document describes the visual component and DEBUG gallery, not the
> deployed matching backend. The production matching, acceptance, skip and
> confirmation flow is documented in [the technical report](../technical.md)
> and [Sprint 4](../sprints/sprint-4.md).

Reference: [The Index by Fabricatr](https://www.framer.com/marketplace/templates/the-index/) and its [live preview](https://theindex.framer.website/). The user selected this reference and authorized adapting its preview into the existing Django project. This implementation is independently written; it does not include the paid Framer template source, logos or photographs.

## Verified visual system

On December 1, 2026, the live page's computed styles and public CSS confirmed:

| Source element | Small World implementation |
| --- | --- |
| Newsreader Variable headings, normal and italic | Locally hosted Newsreader variable font, regular editorial headings and italic emphasis |
| Manrope body and navigation | Locally hosted Manrope variable font |
| League Gothic labels, member numbers | Locally hosted League Gothic |
| Paper background | `#f0ece3` |
| Dark ink | `#11110f` |
| Card stock | `#e3ddd1` |
| Burgundy panels and member number | `#641f28` |
| Lime status dot | `#dfff4f` |
| Muted source color | `#a9a59d` |
| Fine rules | `#11110f29` |
| Source form field surface | `#fafaf7` |
| Uppercase navigation and rectangular actions | Project navigation and real form actions |
| Bordered member credential, rotated on home | Reusable connection credential for home and match states |
| Large serif application heading and ruled forms | Dashboard interest form, login and weekly registration |

Layout adapts the source to Small World's functional screens and responsive widths. The credential's name, number and status are project content; its decorative rule is not a functional barcode. It omits the source's holographic artwork rather than embedding unlicensed template imagery. Fonts are from their public Google Fonts source distributions, with licenses bundled beside each local font. This change supersedes the earlier Friendly UI approximation.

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

The gallery is a visual preview with inert action buttons by design. Production
matching, contact exchange, persisted accept/skip/confirmation and deployment
use the Django application paths documented in the linked final reports.

## Static files and deployment

WhiteNoise serves bundled CSS/fonts. `start.sh` collects static assets before migrations and Gunicorn; retain this startup command on Render. Production uses a hashed static manifest. No migration is introduced by this frontend change.

## Validation

Run `DJANGO_DEBUG=1 .venv/bin/python manage.py test accounts drops experiment` and `DJANGO_DEBUG=1 .venv/bin/python manage.py check`. The PostgreSQL concurrent-registration test is skipped with SQLite. Browser evidence and production-style asset checks are recorded in the completion notes for this change.

Validation inherited from the functional frontend on November 30, 2026 (visual refresh verification follows below):

- Django suite: 15 tests, 14 passed and 1 PostgreSQL-only test skipped; system check clean.
- Browser: login, interest save/success feedback, refresh persistence, interest anchor navigation and joining a real local weekly registration succeeded.
- Desktop 1440px and mobile 390px inspected; dashboard and all eight match previews have no horizontal overflow at 390px.
- Shared interest absent from HTML in all seven unrevealed gallery states.
- `DEBUG=False` + Gunicorn/WhiteNoise: home, hashed CSS and bundled font returned HTTP 200.
- Screenshots are local artifacts under `output/playwright/` (gitignored), not production acceptance evidence.

## The Index refresh verification — December 1, 2026

- Newsreader, Manrope and League Gothic are bundled locally with source licenses. Font families and primary palette were checked against the live preview's CSS and browser computed styles.
- Desktop and mobile screenshots inspected for home, dashboard and match card. Home, dashboard, registration and all eight match states fit a 390px viewport without horizontal overflow.
- Django: 15 tests discovered, 14 passed, one PostgreSQL-only concurrency test skipped on SQLite; system check clean. Production `collectstatic` builds the font and stylesheet manifest successfully.
- At this December 1 snapshot, the gallery was a local visual preview.
  Backend matching and interaction persistence were subsequently integrated
  into the deployed app; see the technical and Sprint 4 reports.

## Historical team contract

See [matching-v1.md](../contracts/matching-v1.md) for the archived API proposal,
viewer-specific state transitions, privacy rules and CSV examples.
