# Haunted Halls Engine

## Project Status

Canonical project status for the two-repo system lives in:

- `docs/project-status.md`

Keep this document updated as engine changes affect architecture, behavior, roadmap, or phase completion.

## Local Runtime Configuration

- Copy `.env.example` to `.env` and fill in local values; `.env` is git-ignored and excluded from the Docker image.
- `.env` is read from the host at runtime, including by the sibling `haunted-halls` Docker Compose stack via `env_file`.
- Application startup requires a non-empty `OPENAI_API_KEY`. Runtime agents always use the configured provider; a missing key is a configuration error, and startup does not make a provider request.
- `AI_ENABLED` is reserved for the evaluation runner's explicit live-eval opt-in; it does not select an alternate application runtime.
- Tests use explicit provider doubles or mocked HTTP and never require a real key or make live OpenAI requests.
- Under Compose, `DATABASE_URL` and `INTERNAL_ENGINE_SERVICE_TOKEN` are set explicitly by the Compose file and override values from this `.env`.

### Usage Limits

The engine defaults to these testing-budget limits (#101):

| Setting | Default |
| --- | ---: |
| `MAX_DAILY_PLAYER_TOKENS` | 300,000 |
| `MAX_DAILY_PLAYER_REQUESTS` | 100 |
| `MAX_DAILY_PROJECT_TOKENS` | 1,000,000 |
| `MAX_DAILY_PROJECT_REQUESTS` | 1,000 |
| `MAX_TURNS_PER_CAMPAIGN` | 20 |

Daily counters reset at midnight UTC. A *request* is one logical player action
(a chat turn or a campaign creation); player and project request caps both count
the durable `usage_requests` ledger, so deleting a campaign never refunds allowance
and a turn's several model calls count once. Failed paid requests count too, and a retry that
re-executes after a failed or expired attempt counts as another request (it is a
second paid run); a replay of an already completed idempotent request,
in-progress 503s and validation rejections do not count. Token limits are hard against
estimates: every model call reserves its estimated input plus its maximum output
tokens under a global budget lock before it runs, and the reservation is
finalized with actual usage afterwards (overshoot is bounded by concurrent
in-flight input under-estimates and does not accumulate). HTTP 429
error contracts are unchanged. See `docs/architecture.md` ("Transactions, durable
usage and concurrency"). Environment variables (or local `.env` values) can
override these defaults.

Production/staging Cloud Run services and the canonical deployment workflows and
Terraform configuration in `jtesolin/haunted-halls` were checked for quota overrides:
none were found. The per-PR preview Terraform configuration also has no quota
overrides; no preview services were deployed at the time of verification.
The new defaults take effect when the updated engine image is deployed/promoted.
Project counters are scoped to each environment's database, so isolated preview
databases each have their own allowance, not a shared preview-wide budget.
The token allowance is a testing-budget approximation, not a hard dollar cap.
Quota-accounting redesign (#102) and campaign title generation (#103) are out of scope.

## Models and estimated cost

Every model-backed operation uses `gpt-6-luna` (`app/guardrails/model_policy.py`).
`gpt-5-nano` was shut down on 2026-12-11 and `gpt-5.4-nano` shuts down on 2027-04-01.

| Operation | Reasoning effort | Max output tokens |
|---|---|---:|
| Narrator | `medium` | 500 |
| Action Parser | `none` | 320 |
| Starter Ability | `none` | 1600 |
| Summarizer | `none` | 180 |
| Campaign Title | `none` | 64 |
| Director | `none` | 128 |
| Memory Reflection | `none` | 180 |

Text retries use `none`. `minimal` is not supported by this model.

Standard rates per 1M tokens, checked 2026-12-25, for requests up to 272,000 input
tokens: $0.10 uncached input, $0.01 cached input, $0.125 cache write (30 minutes)
and $0.50 output. Cache-write tokens are part of input tokens and are billed at the
write rate instead of the uncached rate. Reasoning tokens are part of output tokens.
See the [pricing page](https://developers.openai.com/api/docs/pricing).

Estimate spend from the usage ledger (PostgreSQL or SQLite):

```sql
SELECT SUM(
  (actual_input_tokens - COALESCE(cached_input_tokens, 0)
     - COALESCE(cache_write_input_tokens, 0)) * 0.10
  + COALESCE(cached_input_tokens, 0) * 0.01
  + COALESCE(cache_write_input_tokens, 0) * 0.125
  + actual_output_tokens * 0.50
) / 1000000.0 AS estimated_usd
FROM model_requests
WHERE model = 'gpt-6-luna'
  AND actual_input_tokens IS NOT NULL AND actual_output_tokens IS NOT NULL;
```

Rows without recorded usage are excluded, so their cost is unknown, not zero. The
model filter keeps these rates off rows for earlier models. The ledger's
`cost_estimate` column is not populated.

## Database Migrations

SQLAlchemy Core is the engine persistence layer. SQLite remains the default lightweight local database for direct development and testing. PostgreSQL is now a supported backend and is the database used by the Docker Compose stack.

For a fresh local database, run:

```bash
make db-upgrade
```

For the Docker Compose stack, migrations are applied automatically by the one-shot `migrate` service defined in the sibling `haunted-halls` repository's Compose stack before the engine starts. PostgreSQL data is stored in a Compose-managed volume, persists across normal `docker compose down` / `docker compose up` cycles, and is removed only by `docker compose down -v` (or `make docker-reset-db` from `../haunted-halls`).

The underlying commands are `alembic upgrade head`, `alembic current`, and `alembic history`. To use another local database, set `DATABASE_URL` before invoking them. For a PostgreSQL-backed test run, set `TEST_DATABASE_URL` before invoking pytest.

**Compose stack startup order:**
1. PostgreSQL service starts and becomes healthy (`pg_isready`)
2. Migration service runs `alembic upgrade head` and exits successfully
3. FastAPI engine starts and depends on migration success
4. Frontend starts and depends on engine health

### Direct Local SQLite Development

For direct development without Compose (the default):

```bash
make db-upgrade
make dev
```

This applies all pending migrations to the local SQLite database (`data/haunted_halls.db`), then starts the FastAPI server. The migration step is explicit; application startup does not automatically run migrations.

If you delete the SQLite database, repeat the `make db-upgrade` step to recreate it with the current schema.

### Migration Workflows

**After pulling new migrations:**

- If using direct SQLite: `make db-upgrade` then `make dev`
- If using Compose: `make docker-up` (migrations run automatically)
- If Compose stack is already running: `make docker-migrate` to run migrations explicitly

**When creating a new migration:**

1. Modify SQLAlchemy schema metadata in the engine
2. Generate the migration: `alembic revision --autogenerate -m "description of change"`
3. Review the generated `alembic/versions/*.py` file — Alembic autogenerate output should not be blindly accepted
4. Apply locally: `make db-upgrade`
5. Run tests and verify behavior
6. Commit metadata changes and migration together

**Never commit SQLAlchemy schema changes without the corresponding migration.**

### Migration Safety Expectations

- Prefer additive / backward-compatible schema changes when practical
- Avoid destructive changes in the same deployment that switches application code
- Do not assume database schema downgrade (`alembic downgrade`) is safe during application rollback; instead, revert the application revision and use expand/contract patterns for risky changes
- Migrations are production code; review and test them as carefully as application code

### Deployment Migration Contract

The intended production deployment pattern is:

```
build immutable application image
    ↓
run that image as a one-shot migration job
    ↓
alembic upgrade head
    ↓
migration succeeds?
    ├─ no  → deployment stops, application does not start
    └─ yes → deploy/start new application revision
```

The same engine image/version that is being deployed must contain and execute its matching Alembic migrations. Application startup **must remain independent** of migration execution — do not configure the entrypoint or application startup to run Alembic.

If migrations fail during the deployment migration step, the new application revision must not be deployed or started. This separation between migration job and application process is intentional and critical to safe deployment ordering.

## Container Debugging

- The sibling `haunted-halls` repository owns the Compose stack; start the debug stack there with `make debug-up`.
- The Dockerfile `debug` stage installs `requirements-dev.txt` (adds `debugpy`) and starts Uvicorn under `debugpy --listen 0.0.0.0:5678`; the production `runner` stage is unchanged and remains the default build target.
- `debugpy` does not wait for a client, so the container starts and passes its health check whether or not a debugger is attached.
- Attach with the `Attach: Haunted Halls Engine (Docker)` configuration in `.vscode/launch.json`; the existing `Python Debugger: FastAPI (dev)` launch configuration for non-container debugging still applies.
- Uvicorn reload is intentionally disabled in the debug container because subprocess reloading breaks breakpoint attachment; restart the engine container after Python changes.
- For local (non-container) development with debug tooling, use `make install-dev`.

## Local Service Authentication

- Generate the shared service token with `openssl rand -hex 32`.
- Set `INTERNAL_ENGINE_SERVICE_TOKEN` in this repo's `.env` file and in the Next.js BFF environment to the exact same value.
- Restart both services after changing the token.
- The FastAPI engine is intended to have no public ingress; Next.js is the only public application service.
- Network isolation and service authentication are complementary controls.
- A direct unauthenticated engine request should return `401`; the same request through Next.js should succeed.

## Internal User Resolution

- Google OIDC authentication is handled by Next.js/Auth.js; the engine does not authenticate browser users directly.
- Next.js resolves authenticated identities through the private endpoint `POST /internal/auth/users/resolve`.
- This endpoint is protected by the same internal service bearer credential used for other private BFF-to-engine calls.
- Internal users are keyed by canonical OIDC issuer + provider subject.
- Email is mutable profile data and is not used as an identity key.
- Resolution occurs during initial sign-in, updates profile fields + `last_login_at`, and returns only `user_id`.
- Development sessions created before Phase 1C may require signing out and signing back in.
- Email remains mutable profile data only; it never becomes an authorization key or fallback identity path.

## Campaign Ownership

- Campaigns now persist an internal ownership relationship through `campaigns.owner_user_id -> internal_users.user_id`.
- Campaign ownership is derived from the trusted authenticated user context propagated by the BFF and is persisted at campaign creation time.
- The browser never supplies campaign ownership; request bodies and query parameters cannot override it.
- FastAPI is the domain authorization boundary. Campaign ownership is enforced using the Phase 1D authenticated internal user. All user-facing campaign operations require `campaigns.owner_user_id == authenticated_user.id`.
- Child resources (turns, events, memories, summaries) inherit authorization through campaign ownership — no redundant owner columns are added to child tables.
- Cross-user access and nonexistent resources both return `404`. The response does not reveal whether a resource exists, who owns it, or whether it is unowned.
- Legacy campaigns with null `owner_user_id` are excluded from all normal user-facing APIs (list, get, update, delete, chat). They remain in the database and are not automatically claimed.
- Local developers may delete and recreate legacy campaigns to associate them with their authenticated account.
- Browser-facing contracts use authenticated session context only.

## Service And User Context

- FastAPI uses a two-step trust model for user-scoped endpoints: authenticate the calling service, then validate propagated user context.
- Next.js sends user context through `X-Haunted-Halls-User-Id` on user-scoped requests while continuing to use `Authorization: Bearer <internal-service-token>` for service authentication.
- The user ID header is trusted only when service authentication succeeds; missing, empty, malformed, unknown, or conflicting values are rejected with a generic auth error.
- User-scoped endpoints require both service auth and validated internal user context.
- Service-only endpoints, including `POST /internal/auth/users/resolve`, require service authentication but do not require the user-context header.
- Public liveness endpoints remain intentionally unauthenticated.
- Browser-controlled identity values such as `user_id`, `owner_user_id`, `player_id`, email, provider claims, or user-context headers never override the authenticated internal user.
- Campaign ownership is the domain authorization boundary for campaigns and all child resources. Missing, cross-user, and legacy unowned resources return the same `404`.
- Chat authorization and quota checks complete before turns, events, memories, summaries, state changes, or model-usage records are persisted.
- Memory retrieval and semantic search remain campaign-scoped before results enter model context.

## CI

GitHub Actions runs the engine validation workflow on pull requests targeting `main`, on pushes to `main`, and manually via `workflow_dispatch`.

The workflow validates the repository's existing Python checks:

- `python -m ruff check .`
- `python -m pyright`
- `python -m pytest`

CI also builds the engine Docker image as `Engine / Docker Build`; it does not push the image.

## Staging Deployment / D5B

`Engine CI` behavior remains unchanged. After a successful `Engine CI` push to
`main`, the engine staging deployment workflow runs automatically. A
`workflow_dispatch` run supports manual staging redeployment, but only from
`main`.

The staging workflow uses GitHub OIDC and Google Workload Identity Federation,
with no service account key or static credential. Docker BuildKit uses a GitHub
Actions cache with a dedicated engine scope. It builds and pushes an immutable
engine image, tags it with the deployment commit SHA, and deploys that exact
digest to `haunted-halls-engine-staging`.

Before the staging engine is updated, `haunted-halls-migrate-staging` is
configured with the same immutable digest and runs `alembic upgrade head`
against the staging database. Migration failure stops the workflow before the
engine update. Staging deployments are serialized so an in-progress migration
or rollout is not canceled by a newer merge. Terraform remains the authority
for all non-image configuration.

This repository's staging workflow does not automatically deploy production.
Production promotion is a separate manual cross-repository release operation
owned by `jtesolin/haunted-halls#32`. That promotion reuses the exact immutable
engine digest already tested in staging; it does not rebuild the image.

Rollback remains image-based: manually redeploy the recorded previous staging
engine image or another known-good digest. Schema downgrade is not part of
rollback; application rollback and database downgrade remain separate under the
expand/contract migration model. Automatic rollback may be considered after
normal CD is verified.

## Local Docker Stack

Run the full local stack from the sibling frontend repository:

```bash
cd ../haunted-halls
docker compose build
docker compose up -d
```

The engine is reachable from the frontend as `http://engine:8000` and is not published directly to the host. View logs with `docker compose logs -f engine`, stop with `docker compose down`, and rebuild after changes with `docker compose up -d --build engine`.

The PostgreSQL database uses a Compose-managed volume, so stopping, recreating, or rebuilding the engine preserves local data. To intentionally reset it, run `docker compose down -v` from `../haunted-halls`.

This mirrors the repo-defined Python 3.14 development setup and runs on the standard GitHub-hosted Linux runner.

## Local Security Verification

- `.venv/bin/python -m pytest tests/test_internal_service_auth.py tests/test_authorization.py tests/test_chat.py`
- `.venv/bin/python -m pytest`
- `make lint`
- `.venv/bin/python -c "import app.main"`