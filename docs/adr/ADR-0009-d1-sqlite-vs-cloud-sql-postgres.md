# ADR-0009: D1 (SQLite) as the Database Layer

**Status:** Accepted
**Date:** 2026-05-31
**Supersedes:** ADR-0002 (Use Cloud SQL for PostgreSQL)

---

## Context

The application requires a relational database for six tables: students, curricula, enrollments, learning sessions, exercise attempts, and chat messages. On GCP, this was Cloud SQL Postgres (db-f1-micro, single-zone, 10GB SSD). The migration to Cloudflare required selecting a new database.

The data model is straightforward: foreign key relationships, JSON columns for structured data (modules, mastery scores, exercises), simple queries with at most one or two joins. No Postgres-specific features (arrays, JSONB, full-text search, window functions) were in active use.

---

## Options Considered

**Option A: Cloudflare D1 (SQLite).**
Cloudflare's serverless SQLite database. Runs at the edge, accessed via the `env.DB` binding in Workers. No connection strings, no connection pooling, no separate database server. Managed via Wrangler migrations.

**Option B: External Postgres (PlanetScale, Neon, Supabase).**
Keep Postgres, move to a serverless-friendly managed provider. Preserves the SQL dialect; avoids schema changes. Adds an external dependency and a network hop from the Worker to the database. Increases cost and operational complexity.

**Option C: Cloudflare KV (key-value store).**
Cloudflare's globally replicated key-value store. Eventually consistent; not relational. Unsuitable for a data model with foreign keys and multi-table queries.

---

## Decision

We chose **Option A: Cloudflare D1**.

D1 is the natural database for Workers — it's accessed via a binding (same as Secrets and KV), runs within Cloudflare's network with no external network hop, and requires no connection pool management. For a data model that doesn't use Postgres-specific features, the SQLite dialect difference is small: `SERIAL` becomes `INTEGER PRIMARY KEY AUTOINCREMENT`, `BOOLEAN` becomes `INTEGER` (0/1), and `DATETIME` becomes `TEXT` with `datetime('now')` defaults. JSON columns carry over unchanged as `TEXT` with application-layer serialization — D1 has no native JSON column type, but this matches the original SQLAlchemy implementation which serialized JSON to text anyway.

The external Postgres option adds operational complexity (another vendor, another credential, another network hop) that isn't justified by the scale of this application or the requirements of the portfolio piece. The JD asks for Cloudflare experience specifically — using D1 demonstrates deeper platform knowledge than bolting on an external database.

---

## Consequences

**Positive:**
- Zero network latency to the database — D1 runs within the same Cloudflare network as the Worker.
- No connection pool to manage — each Worker request gets a direct binding call.
- Schema migrations managed by Wrangler (`wrangler d1 migrations apply`) with numbered SQL files, the same pattern as Alembic or Flyway.
- D1 free tier: 5GB storage, 5M reads/day, 100K writes/day — sufficient for portfolio use with no cost.
- `prevent_destroy = true` lifecycle protection declared in Terraform (`infra-cloudflare/cloudflare.tf`) — accidental destruction requires two deliberate steps.

**Negative:**
- SQLAlchemy does not run in Workers Python — all queries are raw SQL via the D1 binding API (`env.DB.prepare().bind().first()` / `.all()`). The query surface for this application is simple enough that an ORM adds no value, but the absence means no automatic query building or relationship loading.
- D1 result objects are JavaScript objects, not Python dicts — accessed by attribute (`result.id`), not by key (`result["id"]`).
- `wrangler d1 execute --file` is broken on Windows paths — local database edits during development required using WSL Python + sqlite3 directly against the local `.wrangler/state/v3/d1/` SQLite file.
- Local dev and remote D1 are separate — `--local` flag targets Wrangler's local emulator; `--remote` targets the live Cloudflare database. A schema change must be applied to both.

**Production gotcha — D1 result attribute access:**
What fails: `result["id"]` raises `TypeError` because D1 results are JS objects. Why: the Workers Python runtime returns D1 query results as Pyodide-wrapped JavaScript objects, not Python dicts. How we prevent it: consistent use of attribute access (`result.id`) enforced as a codebase convention, documented in CLAUDE.md. Broader lesson: in any ORM-free query layer, the result object type is determined by the driver, not the query — read the driver docs before assuming dict-like access.

---

## References

- `worker/migrations/0001_initial_schema.sql` — full schema
- `worker/wrangler.toml` — D1 binding configuration
- `infra-cloudflare/cloudflare.tf` — D1 database Terraform resource
- [Cloudflare D1 documentation](https://developers.cloudflare.com/d1/)
