# Small World: a more playful social experience

December 11, 2026. Branch: `shawy/playful-social-ui`, based on `main` at `fef8121`.

The previous editorial layout put account actions in the header and presented the questionnaire as a long sequence of ruled fields. This version gives Small World a campus-club identity and a more focused onboarding journey.

## References and interpretation

These live sites were researched and visually inspected, rather than copying a template:

- [Partiful](https://partiful.com/): a direct social invitation, expressive type and tangible objects. [Studio Kaki's case study](https://studiokaki.co/partiful) describes its typography, festive palette and graphic vocabulary; [Aither's case study](https://aither.co/projects/partiful) describes its product and motion design work.
- [Buttermax](https://buttermax.net/): bold composition and playful physical objects that respond to interaction.
- [Cosmos](https://www.cosmos.so/): discovery organized around interests and specific objects.

The homepage typography revision also references [FlowFest 2025 by Dennis Snellenberg](https://webflow.com/made-in-webflow/website/flowfest-2025) (the creator's archived preview was inspected; the live site was unavailable) and [Koto's Yubo identity](https://www.creativeboom.com/inspiration/kotos-positive-and-energetic-identity-for-yubo-a-video-live-streaming-app-for-teens/). These inform the centered poster composition and relationship between lettering and objects, rather than a split-column landing-page template. The headline uses [Fraunces by Undercase Type](https://fraunces.undercase.xyz/), bundled under its OFL license, with different roman/italic weights and gently offset baselines.

The resulting artwork, layout and code are original to this project. No reference-site logos, proprietary fonts, illustrations or code were copied. The record, camera, book, cup and paired characters are CSS illustrations. Bricolage Grotesque is bundled from [Google Fonts](https://github.com/google/fonts/tree/main/ofl/bricolagegrotesque) with its OFL license; the existing Manrope body font remains self-hosted.

## User experience

- Repeated outline containers were removed from dashboard, weekly signup, match views and account pages. The drop is an open invitation with a large date; spacing and typography provide grouping. Form inputs retain an underline and visible focus. Prompt selectors and school choices no longer sit in repeated outline boxes.
- Public header contains branding and an explanatory link. Signup is the main invitation in the page body; login is beside it. Login/signup switch inside the account panel.
- Homepage explains interest-based weekly matching and has an interactive, explicitly illustrative overlap demo. It does not imply example people are actual members.
- Questionnaire starts with a prompt picker. Only the chosen editor is shown, while every answer and privacy value remains in the form. At least two answers lead to the campus step.
- School choices are searchable buttons generated from the server-rendered select; year choices use the same source. The original selects remain the submitted values. Classmate exclusions are optional and expandable.
- Server errors open the appropriate step; entered answers remain intact. A private-answer toggle retains the existing meaning. Private interests are not exposed in match cards.
- Dashboard, weekly signup, match history, hints, acceptance, skipping, meeting confirmation and reveal reuse existing routes and backend actions. Old credential/barcode styling becomes a simpler introduction card.

## Motion

Motion follows an action: pointer tilt on illustrated objects, short card-entry transitions when changing prompts, and two example notes moving together when requesting another overlap. On account pages the illustrated pair looks away when a password field receives focus. There is no autoplay carousel, continuous floating, sound, scroll hijacking or animation dependency. `prefers-reduced-motion` suppresses CSS and JavaScript motion. The overlap demo still updates its text.

## Accessibility and resilience

Text uses dark green on light surfaces, with a darker secondary text token to pass contrast on lilac. Focus remains visible. Prompt buttons expose expanded/answered states; choices expose selected state. Selecting a prompt by keyboard focuses its editor. On mobile the editor is scrolled into view. Controls work without JavaScript through the complete native Django form.

No analytics, new model fields, migrations, auth rules, AI calls or external runtime libraries were added. Assets are served locally. Browser validation used local-only fictitious data and `SMALL_WORLD_TAG_ON_SAVE=0`.

## Validation

- Django full suite: 128 tests, 126 passed, 1 skipped (PostgreSQL-only), 1 pre-existing failure in `matching.tests.RunDropTests.test_dashboard_shows_hint_but_never_the_interest`.
- The same failure was reproduced against untouched `main` at `fef8121` in a separate worktree. Its fixed November drop is expired at the current date; the existing [PR #31](https://github.com/yuanlee218/small-world/pull/31) addresses this. This UI branch does not change that test or matching behavior.
- Browser flow: create account, choose two prompts, toggle privacy, filter/select school and year, save, reload and verify persisted answers/privacy. Invalid classmate email returns to the campus step with input retained; correction saves successfully.
- Keyboard activation, reduced motion, overlap-demo updates and saving with JavaScript disabled checked in Chromium.
- axe-core 4.10.3: 36 route/state/viewport combinations across 1280, 390 and 320 px; no reported WCAG A/AA violations after fixes. Automated contrast checks cover 1,200 text-node instances (repeated views included). Decorated/overlapping text receives manual review; this is not a claim of full WCAG conformance.
- No horizontal overflow in the final 36 audited views. The earlier decorative dashboard-character overflow was fixed.
- After the open-layout revision, the 36-test signup/questionnaire/frontend/drop/interaction selection passed (35 passed, 1 PostgreSQL-only skip). JavaScript syntax and Django static collection checked.

Local screenshots and audit JSON are in ignored `output/playwright/`. Preview: `DJANGO_DEBUG=1 SMALL_WORLD_TAG_ON_SAVE=0 python manage.py runserver 127.0.0.1:8014`. Use a local database and fictitious accounts, never production data.

## Immediate connection flow (December 11 follow-up)

- Saving a valid questionnaire redirects to Weekly Drop. Both the editor and campus step expose save actions; fewer than two answers or missing school/year stays in the form with guidance. Saving alone does not opt in.
- Joining now calls `matching.instant.find_match_now`. It scores the joining student against currently opted-in, active, unassigned candidates using the existing rarity and exclusion logic. A shared **public tag** is required; private-only or theme-only overlap cannot create an instant match.
- The chosen pair is persisted and published immediately, then the browser opens its authorized match route. Subsequent join requests reuse that pair. Later arrivals can be added without rearranging earlier matches. This deliberately changes the student flow from batch-only to best-available-at-join-time; it is not global maximum-weight matching of all future entrants.
- The weekly run row serializes assignment and withdrawal on PostgreSQL, using the same lock as the organizer tools. Existing unpublished organizer previews are not changed. Complete runs may receive new instant pairs; run counts update. Already assigned participants cannot withdraw and silently free themselves for another pair.
- Fresh tags normally come from questionnaire save. Join retries the requesting student's pending tags with short API timeouts; it never calls AI for the entire pool. Hints reuse cached tag hints or the safe existing fallback. No fake success timer or fabricated interest is used.
- Both participants must accept before account-email contact links appear. No messages are sent by the app and this is not an in-app chat service. Fictional demo accounts have email links disabled. Private answers remain hidden. Both meeting confirmations are still required for reveal.
- Match pages check authenticated status every five seconds while active and visible, updating on a state change. The status response contains only the state. Normal forms and refresh links work without JavaScript.
- Text is at least 14 px for supporting labels and 16 px for body/input content; radial star ornaments were replaced with the existing two-character motif. Instructions were shortened across home, questionnaire, drop, dashboard and match states. Detailed privacy rules remain available in the expandable section.

### Verification for this follow-up

- GitHub `main` versions of `matching/demo.py`, `matching/demo_catalog.py` and the seed command matched local blob hashes. The existing dataset was loaded into the local preview only: 200 generated fictional students, 8 named demo accounts; 168 registrations including the existing local user, 164 eligible profiles.
- Chromium: editor save, fewer-than-two guard, first-save school/year guidance, persistence and private checkbox retained, redirect to Weekly Drop. Two isolated demo sessions: Alex matched Sam through the actual join POST, both accepted, one confirmation stayed unrevealed, the second revealed the interest, and the other browser updated automatically.
- 36 desktop/mobile route/state combinations (1280/390/320 px): zero axe A/AA violations reported and no horizontal overflow. Manual screenshots inspected. Automated checks are not full accessibility certification.
- The final 58-test targeted run passed (56 passed, 2 PostgreSQL-only skips). The instant-matching concurrency test is included for deployment CI; SQLite cannot validate row-lock concurrency.
- The 138-test full run had 136 passes, 1 skip and the same previously reproduced date-dependent baseline failure noted above. No new full-suite failure was introduced.
- The initial preview lacked OpenRouter configuration; this was resolved in the live acceptance run below. The earlier seeded run remains separate evidence.


### Live OpenRouter acceptance (December 11)

The local server was restarted with tagging on save enabled after the user configured the key. Two new accounts registered through the browser and saved fresh text, rather than reusing seeded answers:

- A: “Building hand-cranked mechanical orreries that model the solar system.”
- B: “Making hand-cranked orrery models of the solar system from brass gears.”

Both generated the canonical public tag `mechanical-orreries`. Their separate private map-collecting answers generated `old-subway-maps`. All four persisted tagging records were current, `source=llm`, model `openai/gpt-4o-mini`.

A joined first and correctly received no eligible overlap yet. After B saved and joined, the actual join POST paired B with A and opened the match page. B's save (including tagging) took 2.422 seconds, and its join-to-match navigation took 0.109 seconds in this local sample, not a latency guarantee. New-tag hints used the existing generic fallback; this run does not claim live AI hint generation.

Two independent browser sessions then verified both acceptances, account-email links appearing only after mutual acceptance, no reveal after one meeting confirmation, public-interest reveal after both confirmations, automatic page updates and persistence after reload. Private map answers/tags never appeared on the match page. No email was sent; the two meeting confirmations were simulated with fictitious QA accounts.

Evidence: ignored `output/playwright/live-ai-flow.json`, `live-ai-mutual.png`, and `live-ai-revealed.png`. The key is in the ignored local `.env` with mode 0600, and is absent from the report. This was the local acceptance snapshot; later staging and production acceptance is recorded in the Sprint 4 report.

### Local walkthrough for the signed-in user

The user's public answers produced only `hainan`; the pre-existing pool had no public overlap. At the user's request to complete the match walkthrough, a local-only, explicitly fictional `demo-lin-local` account (displayed as `Lin (Demo)`) was added with a public Hainan answer and a second film answer. Live tagging produced `hainan` and `studio-ghibli-films`. The standard instant matcher then persisted a published pair with the user. Neither acceptance nor meeting confirmation was simulated for this pair. The user's answers and existing assignments were unchanged. This curated demo addition is not evidence of guaranteed matching for arbitrary inputs and is not part of the production seed catalog.

### Single-browser fictional-partner walkthrough

Added explicit simulator buttons for a trusted fictional partner, gated by
`SMALL_WORLD_DEMO_INTERACTIONS` (local DEBUG default only) and a dedicated
server-managed group. A demo-looking username alone cannot authorize it.
Existing seed profiles are upgraded only when their stored answer taggings are
all current and seed-sourced. The local Lin fixture was explicitly marked.

Flow: own accept → simulate partner acceptance → own demo meeting confirmation
→ simulate partner confirmation → reveal. Each click uses the normal backend
transition under the match row lock. Hidden/changed interests cannot reveal;
retries do not replace timestamps. Outsiders, non-demo partners, disabled mode,
CSRF failures, expired and skipped matches cannot use the simulation.

Chromium verified the entire flow with an isolated QA pair and reload
persistence. The actual user's Lin pair remains at `intent_waiting`, with the
simulation acceptance button now available; no user decisions were changed.
1280/390/320 px checks reported no axe A/AA violations or horizontal overflow.
Screenshots: ignored `output/playwright/demo-accept-mobile.png` and
`demo-revealed-mobile.png`. This is local implementation, not a deployment.

Regression selection: 34 tests, 33 passed and 1 PostgreSQL-only skip, including
simulator authorization/transitions, real-user interactions, instant matching,
frontend behavior and seed/export compatibility. Simulator actions are placed
immediately below status text so they do not get buried under the hint.


### Automatic demo and chat revision (supersedes manual simulator buttons)

The user requested automatic fictional responses. `apply_action_with_demo` now
persists the user's action and eligible partner response under the match row lock.
Acceptance never confirms a meeting. The user's meeting confirmation triggers
only the fictional counterpart's confirmation. Existing waiting demos can resume
through an automatic CSRF-protected POST; GET itself does not mutate decisions.
A revealed demo redirects into the new conversation screen. Real-user matches
retain independent decisions and the existing email contact flow.

The conversation design uses existing cream, ink, lilac and lime colors, Fraunces
and Bricolage display type, the two-character motif, a prominent revealed-interest
label, readable chat bubbles, draft starter buttons and a round send control.
Automated status is explicit throughout. Desktop and 390/320 px layouts were
visually checked; no horizontal overflow or automated axe A/AA violations remained.

Demo messages persist in a new table via migration `0004_demo_chat_messages`.
The browser posts messages without navigating away, preserves a draft on failure,
shows reply progress and reloads stored messages. Enter sends; Shift+Enter adds a
line. Server-side message tokens and one reply per message make retries idempotent.
The AI receives only the revealed public interest and up to eight recent messages,
not questionnaire-private data. A labelled fallback handles AI outages.

Browser acceptance with an isolated QA match verified two-click automatic response,
chat redirect, a real OpenRouter Chinese reply, and message persistence after
reload. Stored reply provenance is `source=llm`; no actual user's chat was sent.
Screenshots: ignored `output/playwright/chat-final-1280.png`, `chat-final-390.png`,
`chat-final-320.png`. This remains a local change; no deployment is implied.
