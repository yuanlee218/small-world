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
