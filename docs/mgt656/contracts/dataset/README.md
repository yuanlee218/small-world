# Matching dataset handoff v1

`templates/` contains header-only CSVs ready to fill. `examples/` contains a complete fictional dataset. All names and external IDs are invented. Treat the examples as local fixtures, not existing database records.

Start with `students`, `interest_answers`, `canonical_tags`, `answer_tags` and `weekly_opt_ins`. Then use exclusions/history to remove ineligible pairs. Part 1 generates `matches_output`. Part 3 creates and updates `match_participants`; Part 1 should not invent user decisions or meeting confirmations.

The sample has two differently worded answers mapped to `film-camera-repair`, one successful pair, one unpaired public-interest student and one private-answer student with no derived tags. Do not send the private example to OpenRouter. Adding a directed exclusion from either matched student to the other, removing either opt-in or adding a prior revealed pair must invalidate the proposed match.

CSV rules: UTF-8, exact snake_case headers, ISO dates, UTC timestamps ending `Z`, booleans `true` / `false`, empty cell for nullable timestamps, one value per cell. IDs are strings. `drop_date` is the Wednesday date in America/New_York, not the UTC date of the 8pm cutoff. Importers must map external student/answer/match IDs to real database keys explicitly; never assume these are Django primary keys. Do not include passwords, API keys, email addresses or phone numbers.

All CSVs are backend datasets. Never serve raw answers, tag mappings, exclusions, history or `shared_tag_id` as a public download. Before reveal, expose only the authorized public response in `../matching-v1.md`.

See `../matching-v1.md` for column definitions, endpoint contract, transition rules, validation and acceptance cases. `../match-response-examples.json` contains both viewers' expected API responses at each stage; it is synthetic contract data, not a deployed endpoint.
