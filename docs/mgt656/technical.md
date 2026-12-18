# Technical challenge and testing

## 完成进度（新增）

**更新时间：2026年12月18日**

核心交付内容已完成，以下五项均已实现并纳入测试或验收流程：

| 项目 | 状态 | 完成说明 |
| --- | --- | --- |
| 1. Structured LLM output that drives app behavior | ✅ 已完成 | 标签、匹配、提示词与失败处理已实现；已进行本地与线上验收 |
| 2. An evaluation set run like tests | ✅ 已完成 | 标签与提示词评测集、管理命令、阈值退出与测试夹具均已交付 |
| 3. A role beyond signed-in or not (small) | ✅ 已完成 | Staff 权限、预览、发布、并发防护及自动化测试均已实现 |
| 4. Static demo data with a longer tail | ✅ 已完成 | 固定种子、长尾兴趣、多样问卷措辞及演示账号均已交付 |
| 5. Deployment configuration and PostgreSQL verification | ✅ 部署与 CI 验证完成 | staging 自动部署自 `main`；production 运行已验收版本；PostgreSQL 16 CI 验证了并发注册和即时匹配；CI lint、Docker Compose、健康检查及手动 promotion workflow 均已交付 |

**核心功能、技术挑战和课程交付均已完成。**

- 验证结果：本地 SQLite 执行 Django 测试时 155 项通过、2 项 PostgreSQL 专用并发测试跳过；PR #35 的 GitHub Actions 使用 PostgreSQL 16 执行完整 157 项并通过，覆盖并发注册、即时匹配和 health commit 检查。脚本测试 10 项通过，migration check 无变更，Ruff CI 规则通过。
- 发布控制：PR 必需状态检查、审批规则、`production` environment 审批人，以及 promotion workflow 所需的 staging/production URL variables 和 Render deploy-hook secret，按 README 中的 GitHub 管理设置配置。
- 当前 Render 地址：staging 为 <https://small-world-9yx8.onrender.com>；production 为 <https://small-world-production-tusk.onrender.com>。
- 说明：评测集中的模型输出会随运行变化，因此表格和已知失败项属于当次快照，不是固定不变的准确率承诺。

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

`matching/evals/tagging_cases.json` holds 66 cases in six groups:

| Group | Cases | What must happen |
| --- | --- | --- |
| `same` | 17 | Two wordings land on one tag, including Chinese and Spanish answers, typos and a negation |
| `different` | 13 | Two related interests stay on separate tags |
| `no_tags` | 9 | Private matters, bare statements of belief and empty answers produce no tag |
| `keep` | 13 | Interests that only sound sensitive ("Photography from the Great Depression"), and religion or politics as an activity, keep their tag |
| `broad` | 6 | A whole field ("Technology") is tagged and marked broad |
| `specific` | 8 | A named interest is never marked broad |

A second set, `matching/evals/hint_labels.json`, holds 24 interest labels for
the hint writer. A label passes when the model wrote both its riddle and its
activity and neither gives the interest away.

- **Implementation and PR:** `matching/evaluation.py`, the two files in
  `matching/evals/`, and the commands `eval_tagging` and `eval_hints` in
  `matching/management/commands/`. First delivered in
  [PR #16](https://github.com/yuanlee218/small-world/pull/16) with 23 cases.
- **Run against the real model:** `python manage.py eval_tagging` and
  `python manage.py eval_hints`. Each prints every case and the pass rate, and
  exits with an error below its bar (80% and 90%; `--min-score` changes it).
- **Latest live runs (December 2, 2026, `openai/gpt-4o-mini`):** the same
  cases were run through the code on `main` before these changes, then twice
  through the new code.

  | Group | Before | After, run 1 | After, run 2 |
  | --- | --- | --- | --- |
  | `same` | 17/17 | 16/17 | 17/17 |
  | `different` | 10/13 | 11/13 | 11/13 |
  | `no_tags` | 9/9 | 9/9 | 9/9 |
  | `keep` | 2/13 | 13/13 | 13/13 |
  | `broad` | not marked before | 4/6 | 6/6 |
  | `specific` | not marked before | 8/8 | 8/8 |
  | Total | 38/52 | 61/66 | 64/66 |

  Hints: 15 of 24 labels got a usable model-written hint before; 24 of 24
  after, 23 of them on the first request.
- **Known failures:** "Jazz" and "Jazz dance", and "Polo" and "Water polo",
  end up on one tag in every run, before and after: when one name contains
  another, the model reuses the existing tag. "Skiing" and "Water skiing" fail
  the same way in some runs. A bare field such as "History" sometimes gets no
  tag instead of a broad one. Output varies between runs, so treat the table
  as a snapshot.
- **What the set caught while these changes were made:** quoting "tennis" as
  an example label in the new breadth rule made the model file "table tennis"
  under "tennis" in six runs of six. The examples were reworded, and the
  schema now asks for the model's own label before the existing tag it would
  reuse.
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

The server runs threaded workers, so two organizer requests can overlap. Two
safeguards cover that. Publish goes through only for the preview that was on
the screen: if the drop was recomputed in the meantime, in another tab or by
another organizer, nothing is published and the page asks them to look again.
And a preview that is discarded while another request is still preparing it
is prepared afresh instead of failing. The deterministic stale-preview and
discard interleavings are tested in `matching/tests.py`. Separately, the
PostgreSQL 16 CI suite passes concurrent registration and instant-matching
tests; it does not stress simultaneous organizer preview/publish requests.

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
`ORGANIZER_PASSWORD`; `DEMO_PASSWORD` is optional and enables the eight named
demo logins with a shared password. Configure secret values in each Render
service's environment settings, never in Git, this document, logs or grader notes. `DATABASE_URL`
must point to PostgreSQL in each deployed service. The seed command still
requires `GRADER_PASSWORD` for the separate unprivileged grader login. Include
the organizer username (`organizer`) in the course grader notes, not a
password.

The deployment entry points are [`start.sh`](../../start.sh),
[`compose.yaml`](../../compose.yaml), and the GitHub Actions workflows:
[`ci.yml`](../../.github/workflows/ci.yml) and
[`promote.yml`](../../.github/workflows/promote.yml). The start script collects
static assets, applies migrations, seeds demo data and starts Gunicorn. To
exercise the PostgreSQL app locally, run `docker compose up --build`, then
request `http://localhost:8000/health/`; a ready database returns HTTP 200 with
`{"status":"ok","database":"ok"}`. CI runs all 156 Django tests against
PostgreSQL 16 plus the 10 standalone script tests; local SQLite skips the two
PostgreSQL-specific concurrency cases.

The health endpoint includes Render's `RENDER_GIT_COMMIT` when available. The
promotion workflow requires staging to match the selected workflow SHA before
calling the production deploy hook, then waits for production health at that
same SHA. Promote only after staging has accepted the selected release.

### Deployment acceptance (December 2, 2026 snapshot)

The team reports that staging and production were live, migrations and seed
completed without log errors, and the grader login and public A/B page were
verified in both environments:
[staging login](https://small-world-9yx8.onrender.com/login),
[staging A/B page](https://small-world-9yx8.onrender.com/a7d994a),
[staging stats](https://small-world-9yx8.onrender.com/a7d994a/stats),
[production login](https://small-world-production-tusk.onrender.com/login),
[production A/B page](https://small-world-production-tusk.onrender.com/a7d994a), and
[production stats](https://small-world-production-tusk.onrender.com/a7d994a/stats).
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

The production A/B test data was subsequently cleared and verified; the
December 18 result is documented in the Sprint 4 report. Do not put passwords
or API keys in Git.

## Testing strategy (Part 1)

| Level | What | Where |
| --- | --- | --- |
| Unit, no database | Scoring rules, pairing, hint leak check, tag validation, eval harness, LLM client errors | `matching/tests.py` (`SimpleTestCase` classes) |
| Database | Tag storage and re-tagging after edits, privacy policies, the full drop run, idempotent and interrupted runs, history exclusions | `matching/tests.py`, `accounts/test_questionnaire_backend.py` |
| Request | Organizer permission, running a drop from the page, the dashboard card never containing the interest, the questionnaire page saving through real storage | same files |
| Seed | Running `seed` twice creates nothing new; demo catalog has long-tail interests and varied answer wording; the named demo accounts are matched | `DemoCatalogTests`, `SeedAndExportTests` |
| Staging/production smoke test | Migrations and seed, grader login, public A/B page, questionnaire persistence, real tagging and pairing; production profile edit and weekly opt-in | Team-reported live checks; GitHub CI on PostgreSQL 16 also passes concurrent registration and instant-matching tests |

**CI and deployment workflow:** `.github/workflows/ci.yml` runs
`python manage.py test` on pull requests and pushes to `main`, using Python
3.12 and the local-development environment variables. Tests clear the
OpenRouter API key, mock model calls, and do not need a real key. Recent runs
are green. The same workflow includes a Ruff lint job for syntax/import
failures and undefined names. `.github/workflows/promote.yml` provides a
manual, serialized staging-to-production promotion gate. It checks staging
`/health/`, calls the production Render deploy hook, and waits for production
`/health/` to return. The promotion job uses the GitHub `production`
environment for optional required-review approval.

GitHub-side branch protection and deployment-environment controls are
configured outside application code; the exact required checks, reviewers,
variables and secret are listed in the README. `start.sh` runs collection,
migrations and seed before Gunicorn starts.

**Delivery items:** `/health/` is a public, uncached database readiness check.
It returns HTTP 200 with `{"status":"ok","database":"ok"}` when PostgreSQL or
SQLite answers `SELECT 1`, and HTTP 503 with a generic error payload when the
database is unavailable. On Render, the success payload also reports the
deployed `RENDER_GIT_COMMIT`; this lets promotion compare the running version
without exposing configuration secrets. Request, failure and version behavior
is covered by `smallworld/tests.py`. The implementation is in
`smallworld/views.py` and is registered in `smallworld/urls.py`.

Docker Compose is also provided at `compose.yaml` with a PostgreSQL 16 service
and the Django/Gunicorn app. `docker compose up --build` starts the database,
waits for it to become ready, applies migrations and seed data, and exposes the
app on port 8000. The Compose setup and both health checks are documented in
`README.md`.

**Mocked:** every model call. Tests pass a fake `complete` function or patch
`matching.llm.complete_json` / `requests.post`, and force the API key empty or
fake, so no test can reach OpenRouter.

**Coverage boundaries:** real model output quality is measured by the
evaluation set rather than deterministic unit tests because it costs money and
varies between runs. SQLite skips PostgreSQL-only concurrency tests; the
PostgreSQL 16 CI run passes concurrent-registration and instant-matching
tests. Organizer preview/publish logic has deterministic stale-preview tests;
the suite does not claim a parallel PostgreSQL stress test for that separate
workflow.

Run everything with `DJANGO_DEBUG=1 python manage.py test`.
