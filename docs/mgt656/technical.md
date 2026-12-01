# Technical challenge and testing

Each part of the team adds its items here. The entries below cover Part 1
(interest tags and matching).

## Technical-challenge items

### 1. Structured LLM output that drives app behavior

Free-text questionnaire answers become canonical interest tags, and those tags
decide who is matched. The model is called through OpenRouter from the server
with a strict JSON schema, and code validates everything it returns before it
is stored.

- **Tagging:** `matching/tagging.py`. The model receives a student's answers
  plus the existing tag list and must reuse an existing tag for a synonym
  ("Miyazaki movies" and "Studio Ghibli films" are one tag). Code rejects
  unknown question keys, duplicate tags, invented slugs, more than three tags
  per answer, and anything about religion, politics, health or similar topics.
- **Matching:** `matching/engine.py`. Pure code, no model. A pair needs one
  tag that is public for both people. The score is the rarity of that tag
  across the community, plus half credit for further shared tags, then small
  adjustments (teach/learn fit, different school, shared acquaintances,
  repeated topic, no match last time). The whole pool is paired at once with
  maximum-weight matching so the total score is highest. The model never
  chooses who is matched.
- **Hints:** `matching/hints.py`. The model sees only the tag label and writes
  one riddle and one suggested activity. Code rejects a hint that contains a
  telling word from the label and falls back to a neutral line.
- **Failure handling:** `matching/llm.py` turns timeouts, HTTP errors and
  malformed output into one error type. A failed tagging call stores nothing
  and the answer is retried later; a failed hint call uses the neutral line
  and is retried on the next run. Saving a questionnaire and running a drop
  both succeed without the model.
- **Checked live (December 1, 2026, local SQLite):** three new students saved
  questionnaires and were tagged in about 2 seconds each. "The films of Hayao
  Miyazaki" and "the Ghibli catalogue" both landed on the existing
  `studio-ghibli-films` tag, a new `juggling` tag was created for one student
  and reused for the next, and an answer about church produced no tag. The
  drop then paired the two jugglers (one teaches, one wants to learn) and the
  model wrote their hint without naming the interest.
- **See it working:** sign in as the organizer, open `/staff/drops/`, and run
  this week's matching. The detail page lists each pair, the shared interest,
  the score parts and the hint. Sign in as `demo-alex` to see the match card
  with the hint and without the interest.

### 2. An evaluation set run like tests

`matching/evals/tagging_cases.json` holds 23 cases in three groups: two
wordings that must land on one tag, two related interests that must stay
separate, and sensitive or empty answers that must produce no tag.

- **Run against the real model:** `python manage.py eval_tagging`. It prints
  each case, the pass rate, and exits with an error below 80%
  (`--min-score` changes the bar).
- **Latest live run (December 1, 2026):** 23 of 23 cases passed with
  `openai/gpt-4o-mini` in about 47 seconds. One run, so treat it as a
  snapshot; model output can vary between runs.
- **Harness:** `matching/evaluation.py`. The unit tests run the same harness
  with a fake model, including one that passes every case and one that fails
  in known ways, so the harness is itself tested without network access.

### 3. A role beyond signed-in or not (small)

Only staff accounts can open `/staff/drops/` or run matching
(`matching/views.py:staff_only`). Students get a 403. The seed command
creates the organizer account from `ORGANIZER_PASSWORD`.

## Testing strategy (Part 1)

| Level | What | Where |
| --- | --- | --- |
| Unit, no database | Scoring rules, pairing, hint leak check, tag validation, eval harness, LLM client errors | `matching/tests.py` (`SimpleTestCase` classes) |
| Database | Tag storage and re-tagging after edits, privacy policies, the full drop run, idempotent and interrupted runs, history exclusions | `matching/tests.py`, `accounts/test_questionnaire_backend.py` |
| Request | Organizer permission, running a drop from the page, the dashboard card never containing the interest, the questionnaire page saving through real storage | same files |
| Seed | Running `seed` twice creates nothing new; the two demo accounts are matched | `SeedAndExportTests` |

**Mocked:** every model call. Tests pass a fake `complete` function or patch
`matching.llm.complete_json` / `requests.post`, and force the API key empty or
fake, so no test can reach OpenRouter.

**Not tested automatically, and why:** the quality of real model output is
measured by the evaluation set, not by unit tests, because it costs money and
varies between runs. Concurrent double-clicks on "run matching" rely on a
database row lock that SQLite does not exercise; this needs a check on
PostgreSQL. Accept, skip and meeting confirmation belong to Part 3.

Run everything with `DJANGO_DEBUG=1 python manage.py test`.
