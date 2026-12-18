# Retrospective

## What went well

The team shipped Small World as a public Django application with PostgreSQL,
server-side OpenRouter integration, repeatable demo data, automated tests, and
staging and production deployments. The AI, matching, and role-based organizer
work came together as one user journey rather than separate demos. The evaluation
sets and live model snapshots made model quality observable, and public A/B
counting was tested with stable browser visitors.

## What we would do differently

We would put CI branch protection, production-environment approvals and a
deployment-promotion workflow in place at project kickoff, so test results and
production changes are governed from the beginning. The project now includes
lint CI and a manual promotion workflow, with the required repository settings
documented alongside it. The team confirmed staging auto-deployment from
`main` and the accepted production release for final submission.
We would also treat deployed smoke tests as first-class acceptance checks,
including PostgreSQL-specific concurrency, and keep live verification dates
close to each sprint report. Some fixed-date tests were also discovered too late;
deterministic clock controls should be included whenever match or cutoff
behavior depends on the calendar.

## How working with AI agents changed

AI agents worked best when stories had precise acceptance criteria and a
bounded implementation scope. They were especially useful for generating tests,
reviewing privacy and matching edge cases, and producing first passes of Django
views and migrations. We changed or rejected agent output when live behavior or
reviewed requirements differed from the implementation, and kept secrets,
database commands, and deployed verification under team control.
