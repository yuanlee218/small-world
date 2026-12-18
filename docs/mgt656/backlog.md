# Archived story drafts

These initial drafts were filed as GitHub user-story issues and tracked in the
team Project. The team confirmed the board for final submission; the completed
grader-access, A/B-test and production-handoff issues are closed. The live
GitHub Project is the source of truth for current iterations and status.

## Sprint 1 — Grader access

As a grader, I want to log in using a demo account so that I can inspect Small World on staging.

- The app is public over HTTPS and uses PostgreSQL.
- Running the seed twice produces one dedicated demo user.
- The demo user can log in and reach the welcome page, then log out.

## Sprint 1 — Course A/B test

As a visitor, I want to view the public team page and click its button so that the course can compare responses to the two labels.

- The route matches the SHA-1 prefix of the official team nickname and lists the team members.
- The server renders one `abtest` button using a random, stable visitor variant.
- Repeated views and clicks do not inflate counts, and stats reports the variant with the higher click rate.

## Sprint 2 — Profile

As a student, I want to answer playful profile prompts so that Small World can find interesting overlaps.

- A signed-in student can save and edit their own answers.
- Private answers are excluded from matching and hint generation.

## Sprint 2 — Weekly opt-in

As a student, I want to opt into a specific weekly drop so that I only participate when available.

- A student can join at most once per week and can withdraw before the cutoff.
- A student who has not opted in cannot enter that week's matching pool.

## Sprint 3 — Match assignment

As a participant, I want an introduction based on an uncommon shared interest so that I can meet someone new.

- Either student's known-classmate exclusion and any prior revealed match rule out the pair.
- Each participant receives at most one match per week.
- Every matched pair shares an eligible interest and can view a hint at drop time.

## Sprint 4 — Meeting confirmation

As a matched student, I want to unlock the interest after we both confirm we met so that the mystery lasts through the meeting.

- One confirmation keeps the interest hidden.
- Two confirmations unlock it for both participants.
