# Small World matching and interaction contract v1

Questionnaire v2 follow-up: see [the new school-based questionnaire and policy handoff](questionnaire-v2/README.md). V1 stays active until the v2 backend is implemented and users save under the new policy.

Status: **proposed integration contract**, prepared by Part 2 on December 1, 2026. The routes, importers, matching job and persistence below are **not implemented by this document**. Existing working routes remain `/dashboard` and `/weekly-drop/`. Existing frontend adapter: `smallworld/ui.py`; component: `smallworld/templates/components/match_card.html`.

## Ownership and order of work

| Owner | Produces | Consumes |
| --- | --- | --- |
| Part 1 — tags + matching | Public-answer tags, canonical tags, eligible pairs, one selected shared tag and safe hint per pair | Current opt-ins, public answers, directed exclusions and prior revealed pairs |
| Part 2 — frontend | State-based component, button names, request/response contract and CSV templates | The current viewer's authorized state and allowed actions |
| Part 3 — interaction backend | Authenticated read/action routes, two participant records, transactions and reveal authorization | Published matches from Part 1; current user from Django session |
| Part 4 — integration | Staging deployment, two-account acceptance, sprint report and technical documentation | Merged contributions and repeatable demo data |

Part 1 can prepare inputs and output pairs immediately. Part 3 imports a published pair and initializes two `pending` participant records exactly once; rerunning matching/import must not reset decisions or confirmations. The existing `ProfileAnswer` supports one answer per user. Do not change it to multiple answers just to fill these CSVs. Existing opt-ins are database rows whose deletion means withdrawal.

## Dataset files and exact headers

Download/copy header-only files in [dataset/templates](dataset/templates) or start from [fictional examples](dataset/examples). These files describe logical tables, not a required database schema or automatic import format. External IDs must be explicitly mapped to database IDs by the importer. Strings are opaque; they are not email addresses, passwords or necessarily Django primary keys.

| File | Exact header | Owner / field meaning |
| --- | --- | --- |
| `students.csv` | `student_id,display_name` | Part 1 seed roster. Stable external ID and safe display name. Existing auth database remains authoritative. |
| `interest_answers.csv` | `answer_id,student_id,answer_text,is_private,updated_at_utc` | Existing profile export / synthetic input. One answer per student; text 1–500 non-whitespace characters. Boolean `true`/`false`; UTC edit time used to invalidate stale tags. Private answers are excluded **before** any AI call. |
| `canonical_tags.csv` | `canonical_tag_id,canonical_label` | Part 1. Stable canonical ID and specific human-readable interest label, e.g. `film-camera-repair`, `Repairing vintage film cameras`. |
| `answer_tags.csv` | `answer_id,raw_tag,canonical_tag_id` | Part 1 AI extraction + synonym normalization. One row per raw tag, referencing an eligible current answer and canonical tag. Raw tags may differ while canonical IDs match. No tags for private/blank answers. |
| `weekly_opt_ins.csv` | `drop_date,student_id` | Current active registrations only. Unique per week/student. Wednesday date in New York time, e.g. `2026-12-02`. Recheck live opt-in at pool close; do not trust a stale CSV export. |
| `known_classmate_exclusions.csv` | `student_id,excluded_student_id` | Directed exclusion input. A blocks B **or** B blocks A makes that pair ineligible. No self-exclusions. An empty file still contains its header. |
| `revealed_match_history.csv` | `match_id,student_a_id,student_b_id,revealed_at_utc` | Existing backend history; Part 1 reads it. A prior reveal excludes this unordered pair from future matching. Only actually revealed matches belong here. |
| `matches_output.csv` | `match_id,drop_date,student_a_id,student_b_id,shared_tag_id,hint,published_at_utc,algorithm_version` | **Part 1's primary deliverable.** Exactly two different students, a shared canonical tag proven by both eligible answers, safe hint, actual publication time and reproducible algorithm version. Pending publication may leave the timestamp blank; the backend must not expose such rows. This is a private backend file. |
| `match_participants.csv` | `match_id,student_id,decision,accepted_at_utc,skipped_at_utc,meeting_confirmed_at_utc` | Part 3's persisted state / seed fixture. Exactly two rows per match, one per member. `decision`: `pending`, `accepted`, `skipped`. Start pending with all timestamps empty; actual user actions set timestamps. Part 1 should not fabricate interaction events. |

UTF-8 CSV, quoted fields when text contains commas, one value per cell, UTC timestamps as ISO 8601 ending `Z`, and empty cells for nullable timestamps. Store two participants as two rows, never comma-separated lists in one field. The sample's static numbers are synthetic fixture IDs, not authoritative registration counts.

### Constraints before accepting Part 1 output

1. All foreign keys resolve; no duplicate primary IDs, answer/student pairs, opt-ins or participant records. Current one-answer model means at most one answer per student. Keep each answer's tags tied to its edit version; re-tag changed answers and recheck privacy before publishing.
2. Each pair has two distinct current opt-ins for the same `drop_date`. Each user appears in **at most one match per week across either student column**, including skipped matches. Skipping does not immediately rematch a student that week.
3. Either directed exclusion or any prior revealed pairing disqualifies the pair; compare history without regard to A/B ordering. Revalidate immediately before publication. After publication, keep the pair immutable for that drop.
4. `shared_tag_id` must appear in **both** students' current public-answer tag sets. Selecting a broad inferred topic is insufficient: retain a concrete canonical interest. The sample maps “repair old film cameras” and “restore vintage analog cameras” to the same specific tag.
5. A hint must not contain the canonical label, raw answer, raw tags or an equivalent explicit reveal. Review representative semantic hints; substring checks alone do not establish safety. Private text must never enter the prompt. If AI output is invalid, times out or is unsafe, withhold the hint / retry server-side; do not substitute invented interests.
6. Part 1 must mark the drop run `pending` or `complete` separately. Absence of a match while a run is pending means `waiting`, not `no_match`. A complete run plus no pair means `no_match`. A student without an eligible public interest can opt in under current behavior but must receive no ineligible pair.
7. UTC `2026-12-03T01:00:00Z` is Wednesday December 2 at 8pm New York time. Compute scheduling using `America/New_York`, not a fixed UTC offset year-round. Do not infer publish permission from client time.

Part 3 must enforce uniqueness in the database (a unique drop/student participant constraint can cover both sides) and publish a run atomically. Matching retries must preserve match IDs and skip existing assignments rather than silently overwrite them. If a source answer becomes private after publication, stop using it for future hints/reveals: suppress existing hint and shared interest, return `409 interest_unavailable` on reveal attempts and arrange cancellation/review. Any newly added exclusions affecting active matches also require cancellation/review before further disclosure. The minimal UI can show a generic unavailable notice; do not coerce invalid records into a normal revealed state. Already viewed information cannot be withdrawn.

## Viewer-specific states

`decision` is per student; `state` is derived by the server **for the logged-in viewer**. Do not persist `intent_waiting` as one global pair status.

| Stored facts | Viewer state | Allowed actions |
| --- | --- | --- |
| Not opted in | no match card; show registration CTA | None |
| Opted in, run not complete / no published pair yet | `waiting` | None |
| Opted in, run complete, no pair | `no_match` | None |
| Viewer pending, other pending or accepted | `matched` | `accept`, `skip` |
| Viewer accepted, other pending | `intent_waiting` | None |
| Both accepted, viewer has not confirmed meeting (even if partner has) | `mutual` | `confirm_meeting` |
| Both accepted, viewer confirmed, partner has not | `meeting_waiting` | None |
| Both accepted and both confirmed | `revealed` | None |
| Either participant skipped | `skipped` for both | None |

V1 policy: accepting or skipping is a final decision for that drop; no revoke/undo endpoint. Accepting means willing to meet, not a claim that a meeting happened. The pending participant may skip after the other accepts; both then see `skipped`. Once both accept, neither can skip through this v1 API. This matches the current component's action availability. Extending cancellation is a separate agreed change.

## Proposed HTTP endpoints

The initial frontend is server-rendered Django; a JSON endpoint is an optional read interface for team integration. Implement both read serialization and dashboard context from the same authorized service.

| Method / route | Purpose |
| --- | --- |
| `GET /api/v1/drops/{drop_date}/my-match/` | Read the authenticated student's assignment and current personal state for one explicit week. |
| `POST /api/v1/matches/{match_id}/actions/` | Apply exactly one action by the session's current user. Accept form encoding for the existing component, and optionally JSON for clients. |

The proposed `match_id` is a server-assigned opaque string, URL-safe and at most 80 characters. IDs in fixture CSVs are mapped during import. Always reverse the real URL into the component's `action_url`; do not hard-code a sample ID. `GET` must never create registrations, matches or confirmations. Never accept a client-supplied student ID, pair state, tag, partner decision or confirmation timestamp.

Django session auth required. Use `Cache-Control: private, no-store` for reads and action responses; authorize membership and publication time before serializing. Do not include answers, raw/canonical tag IDs, exclusion/history data, private contact details or `shared_interest` in unrevealed responses. Hidden HTML inputs and CSS visibility are not access controls.

### Read response: published match, viewer pending

```json
{
  "drop_date": "2026-12-02",
  "enrolled": true,
  "matching_status": "complete",
  "match": {
    "id": "match-demo-001",
    "state": "matched",
    "partner": {"display_name": "Sam Rivera"},
    "hint": "You both enjoy bringing something from the past back to life.",
    "my_decision": "pending",
    "partner_decision": "pending",
    "my_meeting_confirmed": false,
    "partner_meeting_confirmed": false,
    "allowed_actions": ["accept", "skip"],
    "action_url": "/api/v1/matches/match-demo-001/actions/"
  }
}
```

No pair: return `match: null`, plus top-level `state: waiting` or `no_match`. Not enrolled: `enrolled: false`, `matching_status: not_enrolled`, `state: null`, `match: null`. Render the existing registration CTA instead of calling the match-card adapter. For unpublished pairs, return no partner, hint, ID or action URL. For skipped pairs, return only `id`, `state: skipped`, `allowed_actions: []` inside `match` (suppress partner/hint). Full synthetic responses for both viewers are in [match-response-examples.json](match-response-examples.json).

Only after two persisted confirmations, add:

```json
{"shared_interest": "Repairing vintage film cameras"}
```

This is a human-readable string on `match`; the canonical ID remains backend-only. Empty or unsafe hints may be omitted. Part 2 reads only permitted fields through `make_match_card`; Part 3 remains responsible for authorization and correct derivation of `revealed`.

### Action request and response

Current HTML form submits `application/x-www-form-urlencoded`:

```text
action=accept&csrfmiddlewaretoken=<Django token>
```

Other action values: `skip`, `confirm_meeting`. A JSON client may submit `{"action":"accept"}` with the same session and `X-CSRFToken` header. JSON requests must use `Content-Type: application/json`, valid JSON and exactly the supported action. Form CSRF fields are framework metadata. Reject other business fields, unknown action values and oversized bodies.

- `accept`: viewer must be `pending`, pair must not be skipped, both current members must be valid and assignment must be published. Set only the viewer's decision and `accepted_at_utc` using server time.
- `skip`: viewer must be `pending`, no meeting may be confirmed. Set only their decision and `skipped_at_utc`; close the pair to further actions. Do not delete match history or put either participant into another pair that week.
- `confirm_meeting`: both decisions must be `accepted`, no skip, membership valid. Set only viewer's `meeting_confirmed_at_utc`. One confirmation never reveals. Second confirmation triggers authoritative reveal/history once; no client parameter can force it.

For existing HTML form submissions, success redirects with HTTP 303 to the server-chosen dashboard and displays feedback; refresh after redirect must not repeat the POST. On errors, redirect with a generic explanatory message and refreshed state (login redirect for missing auth); never redirect to a client-supplied URL. JSON requests with `Accept: application/json` receive HTTP 200 and the same viewer response shape as GET. An already-applied identical action is a successful no-op, preserving its original timestamp; return the **current** state, never a stale snapshot. E.g. a repeated accept after the partner skipped returns 409, not an apparent success. Two accepts and two confirmations must be safe under concurrent requests.

Use a database transaction and row locks over the match plus participants (or equivalent transactional protection). Check publication, membership, privacy/exclusions, transition and duplicate-action status inside that transaction. Write the second confirmation and unique revealed history entry together. Do not reveal before the transaction commits. A guessed match ID must not expose another pair's existence or contents.

### JSON errors

```json
{"error": {"code": "invalid_transition", "message": "This match has changed. Refresh to see its current status."}}
```

| HTTP | Code | Condition |
| --- | --- | --- |
| 400 | `invalid_action` / `invalid_payload` / `invalid_drop_date` | Invalid action, shape, date or parse error; no changes |
| 401 | `authentication_required` | No valid session for JSON client |
| 403 | `csrf_failed` | Django CSRF failure; no changes. Its default HTML error is acceptable unless a JSON handler is configured. |
| 404 | `match_not_found` | Unknown, not-yet-published or non-member match; same public response |
| 409 | `invalid_transition` | Skip after acceptance, accept after skip, confirmation before mutual acceptance, closed assignment |
| 409 | `interest_unavailable` | Previously used interest is no longer eligible; suppress hint/reveal and request review |
| 503 | `temporarily_unavailable` | Temporary server failure; no success message; retry reads before resubmitting |

Disable buttons while submitting, restore them after failure, and refresh server-derived state after success. Keep waiting states reloadable; no polling or WebSocket dependency is required for this sprint.

## Required backend acceptance cases

1. Two differently phrased public answers normalize to the same concrete tag and produce a valid match/hint.
2. Private answer, non-opt-in, either-direction exclusion, prior revealed pair and duplicate-per-week assignment are each rejected.
3. Both initially see `matched`. After A accepts, A sees `intent_waiting`, B still sees `matched`. After B accepts, both see `mutual`.
4. After only A confirms, A sees `meeting_waiting`, B sees `mutual`. Neither response nor HTML contains the shared label or canonical ID. After B confirms, both see `revealed` and one history row exists.
5. B skips while A waits; both see `skipped`. Confirm/accept afterwards is rejected; repeated skip preserves the first timestamp.
6. Repeat clicks, concurrent accepts and concurrent confirmations do not duplicate records or overwrite original timestamps. GET/reload never mutates state.
7. A third account receives the same 404 as an unknown match; missing CSRF is rejected; JSON cannot impersonate the partner or force `revealed`.
8. Pair before publication stays hidden; incomplete run gives waiting, completed unpaired run gives no_match; private-answer changes suppress further hint/reveal access.
9. Two real staging accounts complete the flow through the existing component on desktop and phone. Local fixtures alone do not count as this acceptance.

## Team decisions to carry into implementation

The v1 policies above are concrete defaults: one pair per person/week, final accept/skip decisions, no same-week rematch, both actual-meeting confirmations before reveal, and a JSON read/action contract compatible with HTML forms. Teammates should review these choices in the PR before implementing. This design does not expand Sprint 3's grading deadline or claim the Sprint 4 meeting-confirmation story is already shipped.
