# Technical challenge and testing

Each part of the team adds its items here. The three Part 1 technical
challenges below cover structured AI output, model evaluation, and organizer
permissions. Each links to its implementation and a way to see it working.

## Technical-challenge items

### 1. Structured LLM output that drives app behavior

Free-text questionnaire answers become canonical interest tags, and those tags
decide who is matched. The model is called through OpenRouter from the server
with a strict JSON schema, and code validates everything it returns before it
is stored. Requests are routed only to endpoints with zero data retention,
because private answers are tagged too.

- **Tagging:** `matching/tagging.py`. The model receives a student's answers
  plus the existing tag list and must reuse an existing tag for a synonym
  ("Miyazaki movies" and "Studio Ghibli films" are one tag). Code rejects
  unknown question keys, duplicate tags, invented slugs and more than three
  tags per answer. The prompt tells the model to skip anything that gives
  away the person's own health, sexual orientation, immigration status or
  money situation. Religion and politics may be tagged only as something the
  person does or follows ("church choir", "campaign volunteering"), never as a
  belief or identity. Behind the prompt, code drops any tag whose wording
  names a private matter outright ("sexual orientation", "visa status",
  "credit card debt", "my political views"). That check uses whole phrases, so
  an interest that merely contains such a word ("Depression glass",
  "behavioral finance") keeps its tag.
- **Matching:** `matching/engine.py`. Pure code, no model. A pair needs one
  tag that is public for both people. The score is the rarity of that tag
  across the community, plus half credit for further shared tags, then small
  adjustments (teach/learn fit, different school, shared acquaintances,
  repeated topic, no match last time). The tagger also marks a tag that names
  a whole field ("music", "travel") as broad. Such a tag looks rare only
  because few people answer that vaguely, so it counts at 0.3 of its value
  and is the headline only when the pair shares nothing more specific. The
  whole pool is paired at once with
  maximum-weight matching so the total score is highest. The model never
  chooses who is matched.
- **Hints:** `matching/hints.py`. The model sees only the tag label, together
  with the words from it that would give the interest away, and writes one
  riddle and one suggested activity. Code checks both lines for those words. A
  line that fails is requested once more, naming the words it used. A hint that
  still fails falls back to a neutral line; a failed activity alone is replaced
  by a neutral activity and the hint is kept.
- **Failure handling:** `matching/llm.py` turns timeouts, HTTP errors and
  malformed output into one error type. A failed tagging call stores nothing
  and the answer is retried later; a failed hint call uses the neutral line
  and is retried on the next run. Saving a questionnaire and running a drop
  both succeed without the model.
- **Implementation and PR:** `matching/tagging.py`, `matching/engine.py`,
  `matching/hints.py`, `matching/llm.py`; delivered in
  [PR #16](https://github.com/yuanlee218/small-world/pull/16).
- **Checked live (December 1, 2026, local SQLite):** three new students saved
  questionnaires and were tagged in about 2 seconds each. "The films of Hayao
  Miyazaki" and "the Ghibli catalogue" both landed on the existing
  `studio-ghibli-films` tag, a new `juggling` tag was created for one student
  and reused for the next, and an answer about church produced no tag. The
  drop then paired the two jugglers (one teaches, one wants to learn) and the
  model wrote their hint without naming the interest.
- **Hints measured live (December 2, 2026):** two sets of 20 interests with
  no stored hint. Without the give-away words, 12 and 9 of 20 hints passed the
  leak check and the rest fell back to the neutral line; with them, all 20
  passed in both sets. Single runs, so a snapshot.
- **See it working:** sign in as the organizer, open `/staff/drops/`, preview
  this week's matching, then publish it. The preview lists each pair, the
  shared interest, the score parts and the hint, and for everyone without a
  match the reason why. Students see nothing until the drop is published. Sign in as `demo-alex` to see the match card
  with the hint and without the interest. To see tagging, configure
  `OPENROUTER_API_KEY`, save a new answer at `/questionnaire/`, then inspect
  its tags on the organizer drop page.

### 2. An evaluation set run like tests

`matching/evals/tagging_cases.json` holds 37 cases in four groups: two
wordings that must land on one tag, two related interests that must stay
separate, sensitive or empty answers that must produce no tag, and interests
that only sound sensitive ("Photography from the Great Depression") and must
keep their tag.

- **Implementation and PR:** `matching/evaluation.py`,
  `matching/evals/tagging_cases.json`, and
  `matching/management/commands/eval_tagging.py`, delivered in
  [PR #16](https://github.com/yuanlee218/small-world/pull/16).
- **Run against the real model:** `python manage.py eval_tagging`. It prints
  each case, the pass rate, and exits with an error below 80%
  (`--min-score` changes the bar).
- **Latest live run (December 2, 2026):** 36 of 37 cases passed with
  `openai/gpt-4o-mini`, in two runs. The one failure is a keep case the model
  itself left untagged ("The 2008 financial crisis and how it unfolded"). The
  keep group is what the set was extended for: with the earlier single-word
  filter those ten cases scored 1 of 10, and now score 9 of 10. Treat it as a
  snapshot; model output can vary between runs.
- **Harness:** `matching/evaluation.py`. The unit tests run the same harness
  with a fake model, including one that passes every case and one that fails
  in known ways, so the harness is itself tested without network access.
- **See it working:** with `OPENROUTER_API_KEY` configured, run
  `python manage.py eval_tagging` and review each case and the final pass rate.

### 3. A role beyond signed-in or not (small)

Only staff accounts can open `/staff/drops/` or run matching
(`matching/views.py:staff_only`). Students get a 403. The seed command
creates the organizer account from `ORGANIZER_PASSWORD`.

Matching is two steps for the organizer. A preview chooses the pairs and
writes the hints without publishing (`prepare_drop` in `matching/services.py`).
It shows how many answers are still untagged, which pairs would get the
generic hint, and why each person without a match has none
(`matching/diagnostics.py`): no usable answer, answers not tagged yet, only
private interests, nobody sharing an interest, only excluded classmates, or a
better fit elsewhere. The organizer can recompute, then publish
(`publish_drop`). A published drop is never changed.

- **Implementation and PR:** `matching/views.py`,
  `accounts/management/commands/seed.py`, and `matching/tests.py`, delivered
  in [PR #16](https://github.com/yuanlee218/small-world/pull/16).
- **See it working:** set `ORGANIZER_PASSWORD`, run `python manage.py seed`,
  sign in as `organizer`, and open `/staff/drops/`. A regular student account
  receives HTTP 403 there; the permission and request behavior are covered by
  `matching/tests.py`.

### 4. Static demo data with a longer tail

`matching/demo_catalog.py` contains pre-written tags, hints, activities and
answer phrasings. `matching.demo.seed_demo()` uses these values directly; seed
never calls the model. The catalog now covers familiar interests as well as
narrower activities, and common interests have several distinct phrasings.
Generated profiles and signup choices are deterministic, so repeated seeding
does not create new sample people or change the upcoming pool.

The fixed-seed profile plan has 200 fictional students and 557 answers. It uses
63 catalog interests; 14 are held by three or fewer students, and 164 answer
texts are distinct. `DemoCatalogTests` guards a minimum long-tail and wording
variety without making network calls. This remains a demo fixture, not a model
of real student behavior: with 75% synthetic signup, nearly everyone still
finds a match. Do not use that rate to predict pilot coverage.

The demo community is created once. Updating the catalog does not rewrite
existing `sw-demo-*` profiles on staging; do not delete staging data to force a
refresh. Use a fresh local or disposable database to inspect the new sample
profiles.

### 5. Deployment configuration and PostgreSQL verification

Render staging and production need `OPENROUTER_API_KEY` and
`ORGANIZER_PASSWORD`; `DEMO_PASSWORD` is optional and enables the four named
demo logins. Configure secret values in each Render service's environment
settings, never in Git, this document, logs or grader notes. `DATABASE_URL`
must point to PostgreSQL in each deployed service. The seed command still
requires `GRADER_PASSWORD` for the separate unprivileged grader login. Include
the organizer username (`organizer`) in the course grader notes, not a
password.

### Deployment acceptance (December 2, 2026)

The team reports that staging and production were live, migrations and seed
completed without log errors, and the grader login and public A/B page were
verified in both environments:
[staging login](https://small-world-staging.onrender.com/login),
[staging A/B page](https://small-world-staging.onrender.com/a7d994a),
[staging stats](https://small-world-staging.onrender.com/a7d994a/stats),
[production login](https://small-world-production.onrender.com/login),
[production A/B page](https://small-world-production.onrender.com/a7d994a), and
[production stats](https://small-world-production.onrender.com/a7d994a/stats).
The A/B page returned HTTP 200 and showed the expected single kudos/thanks
action. Private-browsing checks confirmed that refreshes and repeated clicks
did not inflate a visitor's exposure and click counts, while a new private
session counted as a new visitor; the stats page showed a preferred variant.

The team also reports that a demo questionnaire persisted after refresh in
both environments. Questionnaire saving was tested without an OpenRouter key
and succeeded; AI tagging and pairing were then verified on staging after
`OPENROUTER_API_KEY` was configured in both services. Two differently worded
answers were tagged, matched, and displayed with the partner and shared
interests. These live checks were reported by the team and were not
independently reproduced as part of this documentation change.

Do not put passwords or API keys in Git. Before Sprint 4's bot run, clear the
production A/B exposure and click test data, verify `/a7d994a/stats`, and
coordinate with the team so nobody adds new test traffic after cleanup.

## Testing strategy (Part 1)

| Level | What | Where |
| --- | --- | --- |
| Unit, no database | Scoring rules, pairing, hint leak check, tag validation, eval harness, LLM client errors | `matching/tests.py` (`SimpleTestCase` classes) |
| Database | Tag storage and re-tagging after edits, privacy policies, the full drop run, idempotent and interrupted runs, history exclusions | `matching/tests.py`, `accounts/test_questionnaire_backend.py` |
| Request | Organizer permission, running a drop from the page, the dashboard card never containing the interest, the questionnaire page saving through real storage | same files |
| Seed | Running `seed` twice creates nothing new; demo catalog has long-tail interests and varied answer wording; the named demo accounts are matched | `DemoCatalogTests`, `SeedAndExportTests` |
| Staging smoke test | Migrations and seed, grader login, public A/B page, questionnaire persistence, real tagging and pairing | Team-reported live checks; PostgreSQL concurrent-run behavior remains unverified |

**CI:** `.github/workflows/ci.yml` runs `python manage.py test` on pull requests
and pushes to `main`, using Python 3.12 and the local-development environment
variables. Tests clear the OpenRouter API key, mock model calls, and do not
need a real key. The repository has no `runtime.txt`, Render configuration, or
other Python version pin, so matching the CI version to Render is not verified.
The workflow reports check results; whether branch protection requires a
passing check has not been verified.

**Mocked:** every model call. Tests pass a fake `complete` function or patch
`matching.llm.complete_json` / `requests.post`, and force the API key empty or
fake, so no test can reach OpenRouter.

**Not tested automatically, and why:** the quality of real model output is
measured by the evaluation set, not by unit tests, because it costs money and
varies between runs. Concurrent double-clicks on "run matching" rely on a
database row lock that SQLite does not exercise; this needs a check on
PostgreSQL. Accept, skip and meeting confirmation belong to Part 3.

Run everything with `DJANGO_DEBUG=1 python manage.py test`.
