# Sprint 1 — Walking skeleton

The sprint goal was to get Small World running on a public staging URL with a real database, a seeded grader account, and the course A/B test.

The team deployed Django to [Render staging](https://small-world-staging.onrender.com/) with Neon PostgreSQL. The start command applies migrations and runs the repeatable grader seed. The [grader login page](https://small-world-staging.onrender.com/login) responds publicly, and deployment logs confirm the grader account was seeded. See [grader access](https://github.com/yuanlee218/small-world/issues/1).

The public [A/B page](https://small-world-staging.onrender.com/a7d994a) assigns each visitor a stable variant. A staging check confirmed that refreshing preserves the variant and that two clicks from one visitor produce one impression and one click in the [live stats](https://small-world-staging.onrender.com/a7d994a/stats). See the [A/B story](https://github.com/yuanlee218/small-world/issues/2).

The coding agent implemented the first-click update as a single conditional database operation. We checked the behavior through the public site by clicking twice and comparing live counts before and after.

For Sprint 2, the [team backlog](https://github.com/users/yuanlee218/projects/1) prioritizes profiles and weekly opt-in. The next deployment milestone is a separate production environment.
