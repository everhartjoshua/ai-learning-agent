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

## Current State (Cloudflare — interview prep mode)

### Deployed architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Cloudflare Network                            │
│                                                                  │
│  ┌─────────────────┐      ┌──────────────────────────────────┐  │
│  │  Cloudflare     │─────▶│  Cloudflare Workers              │  │
│  │  Pages          │      │  (Python runtime — API handlers) │  │
│  │  (HTML/JS SPA)  │      └──────────────┬───────────────────┘  │
│  └─────────────────┘                     │                       │
│                         ┌────────────────┼──────────────┐       │
│                         ▼                ▼              ▼       │
│                    ┌─────────┐    ┌──────────┐   ┌──────────┐  │
│                    │   D1    │    │  Workers  │   │  Groq    │  │
│                    │(SQLite) │    │  Secrets  │   │  (LLM)   │  │
│                    └─────────┘    └──────────┘   └──────────┘  │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │  Terraform (Cloudflare provider): D1, R2 state backend  │    │
│  │  Wrangler CLI: Workers + Pages deploys                   │    │
│  │  GitHub Actions: CI lint/test + CD via Wrangler (46s)   │    │
│  └─────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────┘
```

**Live URL:** https://learning-agent-ui.pages.dev
**Worker URL:** https://learning-agent-api.everhartjoshua.workers.dev

### Phase status (Cloudflare migration)

| Phase | Status          | Output                                                                     |
| ----- | --------------- | -------------------------------------------------------------------------- |
| 0     | ✅ complete     | GCP teardown ✅, Wrangler installed ✅, CLAUDE.md updated ✅               |
| 1     | ✅ complete     | All route handlers ported — students, curricula, enrollment, sessions, chat, progress |
| 2     | ✅ complete     | D1 schema migration (0001_initial_schema.sql), binding wired in wrangler.toml |
| 3     | ✅ complete     | Cloudflare Pages frontend (HTML/JS SPA), live at pages.dev                 |
| 4     | ✅ complete     | Groq integration — curriculum, diagnostic, lesson, exercise, chat agents   |
| 5     | ✅ complete     | Terraform (Cloudflare provider) — D1 as IaC, R2 state backend              |
| 6     | ✅ complete     | GitHub Actions CI/CD — lint, test, wrangler deploy on merge (46s)          |
| 7     | 🟡 partial      | CI/CD observability done: D1-aware `/health`, post-deploy smoke test, failure→GitHub-issue alerting + deploy badge. App-level metrics still deferred |
| 8     | ✅ complete     | ADRs 0007–0010, interview write-up, README rewrite                         |

### Next session priorities

- UI polish on `pages/index.html` — ✅ done (enter-to-login, dashboard routing, nav menu, JD file upload, modern lesson typography). Remaining nice-to-haves: loading states/spinners, error toasts
- Interview prep Q&A — practice answering role requirements with project examples
- ✅ CI/CD observability shipped (deploy.yml smoke test + failure alerting, D1-aware `/health`, README deploy badge)
- Security review pass — repo secret hygiene, Cloudflare token scope, CORS, D1 access (in progress)
- App-level observability still open: deploy metrics/dashboards, structured logging, custom metrics

### GCP history (decommissioned)

GCP was fully provisioned through Phase 3 (nine .tf files, Cloud Run + Cloud SQL + Secret Manager + Artifact Registry + Monitoring). Decommissioned via `terraform destroy` + manual state bucket deletion. GCP ADRs (0001–0006) preserved in `docs/adr/` as historical record, superseded by Cloudflare ADRs (0007–0010).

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
- **Cloudflare API token needs Pages + D1 permissions explicitly** — "Edit Cloudflare Workers" template does not include them by default. Add manually when creating tokens for CI/CD.
- **`pyodide.ffi.to_js()` with `dict_converter=Object.fromEntries`** is required to pass Python dicts to `Response.new()` in Workers Python. Plain dict passing silently ignores headers.
- **`asyncio.gather()` with JS fetch is unreliable in Workers Python** — use sequential awaits instead.
- **Branch protection blocks direct pushes to main** — always use a feature branch even for one-line fixes.
- **Groq free tier: use `meta-llama/llama-4-scout-17b-16e-instruct`** (30K TPM) not `llama-3.1-8b-instant` (6K TPM) to avoid rate limiting during multi-section lesson generation.
- **`pages/index.html` was found truncated at 17,820 bytes** — ended mid-`renderProgress()` with no closing `</script></body></html>`. An unterminated inline `<script>` breaks every JS function in the file. Re-read the *bottom* of any single-file app and validate the inline script (`node -e 'new Function(...)'`) before declaring done.
- **The editor Write path re-truncates this folder's large files at ~17,820 bytes on save** — write big files via a shell heredoc instead, then verify byte count.
- **The sandbox blocks writes to `.git`** (lock/index/object unlinks fail with *Operation not permitted*), which can corrupt `.git/index` and leave a stale `.git/index.lock`. Recover locally from the repo root: `del .git\index.lock` + `del .git\index` + `git reset`. Commit objects themselves are unaffected.

---

## Files to maintain alongside this one

- `todos.md` — deferred items, nice-to-haves, follow-up work surfaced during sessions
- `lessons_learned.md` — issues we hit + resolutions, interview-ready phrasings
- `docs/adr/` — Architecture Decision Records
- `docs/runbooks/` — operational runbooks (Phase 7+)

---

## How to use this file at the start of a session

1. Read this file in full to refresh project context
2. Skim `todos.md` for known deferred items (