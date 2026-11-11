# Sprint 1 — Walking skeleton

The goal is to take Small World from a repository to a public staging app with a database, a seeded grader account, and the course's A/B test.

The current code includes the public homepage, framework login and logout, a signed-in welcome page, and a repeatable grader seed. The A/B page stores a visitor's assigned variant and records one impression and at most one click. Its public stats endpoint compares click rates from the database.

**Shipped work and staging:** Add the closed issue and merged PR links after review. Record the staging URL and the results of signing in and checking A/B counts against PostgreSQL.

**Working with agents:** The coding agent used a dedicated visitor record with an atomic update for the first click. Review this behavior with a fresh visitor, a refresh, and a repeated click before reporting it as verified on staging.

**Next sprint:** Prioritize profiles, private answers, known-classmate exclusions, and weekly opt-in, and bring up the production environment.
