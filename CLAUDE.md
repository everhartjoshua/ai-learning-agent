# CLAUDE.md — Session Context

Pre-load this file at the start of every session to skip the cold-start cost of re-deriving project context. Maintain it at the end of every session.

---

## Project

**AI Learning Agent → Cloudflare Migration.** A personalized-learning application originally built as Streamlit + FastAPI + Postgres, first migrated to GCP (Phases 0–3, now decommissioned), and now being re-platformed onto Cloudflare — using Cloudflare Workers (Python runtime), Cloudflare Pages, D1 (SQLite), Workers Secrets, Terraform (Cloudflare provider), Wrangler CLI, and GitHub Actions CI/CD. Explicitly a learning project and interview portfolio piece for the **IT Infrastructure Engineer II** role.

The application logic itself (lesson generation, exercise evaluation, Socratic chatbot) is stable. The *infrastructure*, *deployment pipeline*, and *platform migration story* are the focus.

---

## User Context

- **Name:** Joshua Everhart
- **Email:** everhart.joshua@gmail.com
- **Background:** 15+ years of enterprise infrastructure experience. **CI/CD, GitHub Actions, and Terraform are new** — treat as a first-time learner for those specifically.
- **Target role:** IT Infrastructure Engineer II (JD shared in conversation; covers GitHub administration, GitHub Actions CI/CD, IaC, AI-augmented engineering, Vercel/GCP deployment).
- **Local environment:** Windows 11 + PowerShell + WSL2 (Ubuntu) + Docker Desktop + git + Terraform + Wrangler 4.95.0.
- **GCP project:** `ai-learning-agent-496621` — **fully decommissioned** (terraform destroy complete, state bucket deleted).
- **Cloudflare account:** everhart.joshua@gmail.com — free tier. Wrangler authenticated.
- **GitHub:** `everhartjoshua/ai-learning-agent` (public repo, branch protection on `main`, squash-merge workflow).

---

## Working Style Preferences

- **Pacing pattern:** concept → hands-on → quiz. User explicitly chose this in Phase 0 and again at Phase 3 start.
- **Explanations:** ground every concept in interview-relevant framing. User saves phrases for interview conversations.
- **Prose over bullets.** User prefers explanations in prose; lists OK for genuine enumerations (commands, options).
- **Workflow discipline:** every change goes through a feature branch + PR + squash-merge + delete branch. Even solo. The discipline is the point.
- **Tone:** treat as a peer; honest critique with empathetic framing; no condescension, no over-praise.
- **Review style:** when user posts work for review, do it like a senior engineer reviewing a teammate's PR — specific, line-numbered, with both affirmations and refinements.

---

## Current State (Cloudflare — Phase 3 next)

### Target architecture (Cloudflare)

```
┌─────────────────────────────────────────────────────────────────┐
│                    Cloudflare Network                            │
│                                                                  │
│  ┌─────────────────┐      ┌──────────────────────────────────┐  │
│  │  Cloudflare     │─────▶│  Cloudflare Workers              │  │
│  │  Pages          │      │  (Python runtime — API handlers) │  │
│  │  (Frontend UI)  │      └──────────────┬───────────────────┘  │
│  └─────────────────┘                     │                       │
│                         ┌────────────────┼──────────────┐       │
│                         ▼                ▼              ▼       │
│                    ┌─────────┐    ┌──────────┐   ┌──────────┐  │
│                    │   D1    │    │  Workers  │   │  Groq    │  │
│                    │(SQLite) │    │  Secrets  │   │  (ext.)  │  │
│                    └─────────┘    └──────────┘   └──────────┘  │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │  Terraform (Cloudflare provider): DNS, D1, KV, routes   │    │
│  │  Wrangler CLI: Workers + Pages deploys                   │    │
│  │  GitHub Actions: CI lint/test + CD via Wrangler          │    │
│  └─────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────┘
```

### Phase status (Cloudflare migration)

| Phase | Status          | Output                                                                     |
| ----- | --------------- | -------------------------------------------------------------------------- |
| 0     | ✅ complete     | GCP teardown ✅, Wrangler installed ✅, CLAUDE.md updated ✅               |
| 1     | ✅ complete     | All route handlers ported — students, curricula, enrollment, sessions, chat, progress |
| 2     | ✅ complete     | D1 schema migration (0001_initial_schema.sql), binding wired in wrangler.toml |
| 3     | ⚪ next         | Cloudflare Pages frontend — rewrite Streamlit UI as HTML/JS                |
| 4     | ⚪ pending      | Secrets, environment bindings, Groq integration end-to-end (replaces stubs)|
| 0     | ✅ complete     | GCP teardown ✅, Wrangler installed ✅, CLAUDE.md updated ✅               |
| 1     | ✅ complete     | All route handlers ported — students, curricula, enrollment, sessions, chat, progress |
| 2     | ✅ complete     | D1 schema migration (0001_initial_schema.sql), binding wired in wrangler.toml |
| 3     | 🔄 next         | Cloudflare Pages frontend — rewrite Streamlit UI as HTML/JS                |
| 4     | ⚪ pending      | Secrets, environment bindings, Groq integration end-to-end (replaces stubs)|
| 5     | ⚪ pending      | Terraform (Cloudflare provider) — DNS, D1, KV, Worker routes as IaC       |
| 6     | ⚪ pending      | GitHub Actions CI/CD — lint, test, `wrangler deploy` on merge              |
| 7     | ⚪ pending      | Observability — Cloudflare Analytics, Logpush, tail Workers logs           |
| 8     | ⚪ pending      | ADR catalog update, architecture diagram, interview write-up               |

### GCP history (decommissioned)

GCP was fully provisioned through Phase 3 (nine .tf files, Cloud Run + Cloud SQL + Secret Manager + Artifact Registry + Monitoring). Decommissioned via `terraform destroy` + manual state bucket deletion. The GCP ADRs (0001–0006) remain in `docs/adr/` as historical record — they will be superseded by new Cloudflare ADRs.

### Application code in `backend/` and `frontend/`

Python codebase. Backend is FastAPI; frontend is Streamlit (to be replaced with HTML/JS on Cloudflare Pages). Runs locally via `docker compose up`. SQLite locally; Cloud SQL Postgres was production DB (now gone — D1 will replace it).

---

## Key Conventions Established

### Repo / git hygiene

- `main` is protected — every change goes through a PR
- Squash-merge for PR closure (clean history at cost of feature-branch ancestry)
- `.terraform.lock.hcl` **is committed** (was wrongly in `.gitignore` initially; corrected)
- `.env` is **never** committed; `.env.example` is the template
- `data/`, `__pycache__/`, `.venv/`, `.terraform/` are gitignored
- Feature branch naming: `feat/short-description`, `fix/short-description`, `docs/short-description`

### Terraform discipline

- One concern per file (artifact_registry.tf, secret_manager.tf, etc.)
- `prevent_destroy = true` on state-bearing or critical-path resources
- `for_each` over a map for sets of similar resources (never `count` for distinct things)
- IAM via `_iam_member` (additive); never `_iam_binding` unless deliberately taking exclusive role ownership
- Resource-level IAM scopes wherever the provider supports it
- Terraform manages secret *containers*, never *values* (one exception: Terraform-generated passwords)
- To remove `prevent_destroy`, explicitly set `deletion_protection = false` AND remove the lifecycle block — omitting `deletion_protection` is not the same as setting it to false (provider defaults to true)

### Wrangler discipline (Cloudflare — being established)

- `wrangler.toml` is the config file for Workers and Pages projects
- Secrets set via `wrangler secret put <KEY>` — never in `wrangler.toml`
- `wrangler d1 migrations apply` runs schema migrations against D1
- Wrangler deploys from source — no Docker images, no container registry

### Workers Python conventions (established last session)

- Always use `request.text()` + `json.loads()` for request bodies — `request.json()` returns a JS object, not a Python dict
- D1 query results are JS objects — access by attribute (`result.id`) not by key (`result["id"]`)
- `Response.new()` takes init options as a positional dict, not keyword args: `Response.new(body, {"status": 200, "headers": {...}})`
- Stubs follow consistent pattern: correct DB writes + placeholder content + comment marking Phase 4 replacement point
- `wrangler d1 execute --file` is broken on Windows paths — use WSL python3 + sqlite3 for local DB edits

### ADR format

- Title, Status, Date, Context, Options Considered, Decision, Consequences (Positive/Negative/Trade-offs), References
- Active voice + present tense in Decision section
- Production gotcha named in Negative section using the four-part structure: *what fails / why / how we prevent it / broader lesson*
- Immutable once Accepted — supersede with a new ADR, never edit

### PR descriptions

Substantive, three sections roughly: *what changed*, *why the choices*, *what's known to be out-of-scope / deferred*. The PR description itself becomes the audit-trail artifact an interviewer can read later.

---

## Workers Python conventions (established this session)

- Always use `request.text()` + `json.loads()` for request bodies — `request.json()` returns a JS object, not a Python dict
- D1 query results are JS objects — access by attribute (`result.id`) not by key (`result["id"]`)
- `Response.new()` takes init options as a positional dict, not keyword args: `Response.new(body, {"status": 200, "headers": {...}})`
- Stubs follow consistent pattern: correct DB writes + placeholder content + comment marking Phase 4 replacement point
- `wrangler d1 execute --file` is broken on Windows paths — use WSL python3 + sqlite3 for local DB edits

## Active Reminders / Pitfalls

- **Always `git status` and `git branch` before `git commit`.** Catches "I'm on main" and "the lock file is floating" simultaneously.
- **Re-read the top of any document before declaring it done.** Titles, filenames, dates, status fields are the most-forgotten because attention is on the body.
- **PowerShell `curl` is an alias for `Invoke-WebRequest`** — use `curl.exe` for Unix-style invocation.
- **PowerShell line continuation is backtick** (`` ` ``); cmd.exe uses `^`. Single-line commands work in both.
- **When `terraform init` modifies the lock file, commit it in the same PR** as the change that caused it.
- **GCS bucket names are globally unique** across all of Google Cloud, not project-scoped.
- **Cloud Run + Cloud SQL volume_mounts** drift detection: declare `volume_mounts { name = "cloudsql"; mount_path = "/cloudsql" }` explicitly in the container to match Cloud Run's auto-created mount, otherwise plan keeps proposing removal.
- **Don't pre-flip ADR status to `Accepted`** — wait for review approval. Same with merging PRs that have unresolved feedback.

---

## Files to maintain alongside this one

- `todos.md` — deferred items, nice-to-haves, follow-up work surfaced during sessions
- `lessons_learned.md` — issues we hit + resolutions, interview-ready phrasings
- `docs/adr/` — Architecture Decision Records
- `docs/runbooks/` — operational runbooks (Phase 7+)

---

## How to use this file at the start of a session

1. Read this file in full to refresh project context
2. Skim `todos.md` for known deferred items (in case the user wants to address one)
3. Skim recent `lessons_learned.md` entries to recall conventions
4. Check current phase status in the table above

## How to maintain this file at the end of a session

1. Update the Phase status table
2. Update the Architecture section if anything material changed
3. Add to Active Reminders if a new pitfall emerged
4. Update Key Conventions if a new pattern was established
