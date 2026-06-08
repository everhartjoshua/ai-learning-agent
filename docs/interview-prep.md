# AI Learning Agent — Project Portfolio Overview

This document maps the AI Learning Agent project to the requirements of the
IT Infrastructure Engineer II role at Commerce (BigCommerce / Feedonomics / Makeswift).
Each section links to the specific PRs, files, and ADRs that demonstrate the capability.

---

## Project Summary

The AI Learning Agent is a personalized learning application that generates custom
curricula from job descriptions, assesses student knowledge via diagnostic quizzes,
and delivers AI-generated lessons, exercises, and in-lesson tutoring. The application
was first built on GCP, then fully re-platformed onto Cloudflare — Workers (Python
runtime), Pages, D1, and Workers Secrets — managed via Terraform and deployed
automatically through a GitHub Actions CI/CD pipeline.

**Live application:** https://learning-agent-ui.pages.dev
**Repository:** https://github.com/everhartjoshua/ai-learning-agent

---

## Requirement: GitHub Actions CI/CD Pipelines

> *"Design, build, and maintain GitHub Actions workflows for continuous integration
> and delivery"*
> *"Proven experience building and maintaining GitHub Actions CI/CD pipelines"*

**What was built:**

A four-job GitHub Actions deployment pipeline (`.github/workflows/deploy.yml`) that
triggers on every merge to `main`. The `deploy-worker` job deploys the Cloudflare
Worker from source using Wrangler CLI. The `deploy-pages` job (`needs: deploy-worker`)
deploys the Pages frontend — enforcing backend-first ordering so the API is live
before the frontend updates.

**Pipeline observability (Phase 7):** Two further jobs turn "the deploy command
exited 0" into "the live system actually works." A `smoke-test` job runs after both
deploys and probes the live Worker `/health` and Pages URL with retries; the
`/health` route is a *readiness* check that queries D1 and returns 503 if the
database binding is unreachable, so a Worker that deploys but cannot reach its data
layer fails the run. An `alert-on-failure` job (`if: failure()`) opens — or comments
on, de-duplicated by a `deploy-failure` label — a GitHub issue with the commit, run
link, and actor; issue activity also emails repo watchers. The whole alerting path
is self-contained (built-in `GITHUB_TOKEN`, `permissions: issues: write`) with no
external service or secret. A deploy status badge on the README surfaces pipeline
health at a glance.

An existing CI pipeline (`ci-lint.yml`, `ci-test.yml`) runs `ruff` linting and `pytest`
on every pull request, gating merges on passing checks.

Authentication uses a scoped `CLOUDFLARE_API_TOKEN` stored in GitHub Secrets —
no static credentials in version control.

End-to-end deployment time: **46 seconds** (18s Worker + 21s Pages + overhead),
plus the post-deploy health check.

**Talking points:**
- *Liveness vs. readiness:* "My health check does not just confirm the process is up —
  it verifies the D1 binding is reachable, so the smoke test catches a deploy that
  succeeded but cannot serve data."
- *Fail loud, self-contained:* "Any deploy or health-check failure auto-files a
  deduplicated tracking issue and emails me — no Slack/PagerDuty dependency, just the
  built-in GITHUB_TOKEN with a narrowly-scoped issues:write permission."
- *Do not trust exit codes:* "A zero exit from Wrangler means the command ran, not that
  the site works. The post-deploy smoke test against live URLs is what closes that gap."

**Where to find it:**
- `.github/workflows/deploy.yml` — deployment pipeline + post-deploy smoke test + failure alerting
- `worker/src/index.py` — `handle_health()` D1-aware readiness check
- `.github/workflows/ci-lint.yml`, `ci-test.yml` — PR quality gates
- `README.md` — deploy status badge
- PR #30: initial pipeline implementation
- PR #33: Pages project creation fix
- `feat/cicd-observability`: post-deploy health check + failure alerting
- ADR-0010: deployment model decision and rationale

---

## Requirement: Cloudflare Deployments and Build Configuration

> *"Experience configuring and managing deployments on Cloudflare, including
> environment management and build configuration"*
> *"Guide stakeholders through the AI development workflow... through pull request,
> pipeline execution, and deployment to Cloudflare or GCP"*

**What was built:**

The full Cloudflare stack:

- **Workers (Python runtime):** REST API with 12 route handlers covering students,
  curricula, enrollment, diagnostic assessment, learning sessions, in-lesson chat,
  and progress reporting. Configured via `worker/wrangler.toml`. Deployed via
  `wrangler deploy` in CI.

- **Cloudflare Pages:** Single-page HTML/JS frontend (login → curriculum → diagnostic
  → lesson → exercises → chat → progress). Deployed via `wrangler pages deploy`.
  Live at `https://learning-agent-ui.pages.dev`.

- **D1 (SQLite):** Six-table relational database. Schema managed via Wrangler
  migrations (`worker/migrations/0001_initial_schema.sql`). Applied to remote with
  `wrangler d1 migrations apply --remote`.

- **Workers Secrets:** `GROQ_API_KEY` injected into the Worker isolate at runtime
  via `wrangler secret put`. Accessed in code as `env.GROQ_API_KEY` — never in
  `wrangler.toml`, never in version control.

- **Terraform (Cloudflare provider):** D1 database declared as IaC in
  `infra-cloudflare/cloudflare.tf`. State stored in Cloudflare R2 (S3-compatible
  object storage) — keeping the entire stack on one platform with zero egress fees.

**Environment management & build configuration (JD phrasing — say it precisely):**

- *Build configuration* = `wrangler.toml`: entry point (`main`), runtime selection via
  `compatibility_date` + `compatibility_flags = ["python_workers"]`, and the D1 binding —
  plus the build/deploy steps codified in `deploy.yml`. Pages adds its output/branch
  settings. **Talking point:** "Build config isn't a GUI setting — it's declarative in
  `wrangler.toml` and the workflow, so it's version-controlled and reviewable."

- *Environment management* = config and secrets injected per environment (Workers Secrets
  for `GROQ_API_KEY`, GitHub Secrets for `CLOUDFLARE_API_TOKEN` — never in code), a real
  dev/prod boundary via Wrangler `--local` (emulated D1) vs `--remote` (live D1), and the
  environment itself defined as code in Terraform. **Talking point:** "Secrets and config
  are injected at the environment boundary, not baked into the build."

- *Honest gap to get ahead of —* "Do you run multiple environments?": Currently local-dev
  against an emulated D1 plus a single production environment; `wrangler.toml` has no
  `[env.*]` blocks yet. **Model answer:** "Today it's local dev and one prod environment.
  The next step is a staging environment via Wrangler `[env.staging]` blocks with its own
  D1 database and a GitHub Actions environment protection rule to gate promotion — the
  config pattern is already in place, it just isn't split yet." Naming the gap + the exact
  mechanism reads more senior than overclaiming a staging pipeline.

**Where to find it:**
- `worker/src/index.py` — fetch handler and route dispatcher
- `worker/wrangler.toml` — Worker and D1 binding configuration
- `pages/index.html` — frontend SPA
- `infra-cloudflare/` — Terraform configuration
- ADR-0007: platform migration decision
- ADR-0008: Workers Python vs containers
- ADR-0009: D1 vs Cloud SQL
- ADR-0010: Wrangler + GitHub Actions deployment model

---

## Requirement: AI Tools as Daily Workflow

> *"Demonstrated use of AI tools (such as Claude, Copilot, or similar) as a core
> part of your engineering workflow, not just familiarity, but active, daily use"*
> *"Actively use AI tools — including Claude — as part of your daily workflow:
> generating boilerplate, drafting IaC configurations, debugging pipelines, and
> accelerating documentation"*

**What was built:**

This project was built using Claude as a collaborative engineering tool — an
AI pair programmer used daily throughout the project. The workflow was consistent:
architecture decisions, code, infrastructure, and documentation were all produced
through an iterative loop of human judgment and AI assistance. Claude did not drive
the project; it accelerated execution of decisions that were made by the engineer.

Specific examples of AI-augmented engineering on this project:

- **IaC generation:** Terraform files for both GCP and Cloudflare were drafted with
  Claude, then reviewed, corrected, and applied by the engineer. Several GCP ADRs
  were written independently by the engineer and reviewed by Claude for format and
  completeness — the same peer-review dynamic used for PR descriptions.
- **Pipeline debugging:** The CORS issue in Workers Python (`Response.new()` ignoring
  header dicts) was diagnosed through iterative debugging — the engineer identified
  that something was wrong, Claude proposed fixes, and the engineer tested and
  validated each approach until the correct solution (`pyodide.ffi.to_js()` with
  `dict_converter=Object.fromEntries`) was confirmed working.
- **Documentation:** ADRs, PR descriptions, and runbooks were a mix — some written
  by the engineer and reviewed by Claude, some drafted by Claude and revised by the
  engineer. Every piece of documentation reflects the engineer's understanding and
  was approved before being committed.
- **Architecture decisions:** The platform pivot from GCP to Cloudflare was the
  engineer's call based on direct feedback from the hiring team. Claude provided
  analysis of the tradeoffs; the decision and its timing were the engineer's.

The `CLAUDE.md` file at the repo root is a session context file the engineer
maintains to give Claude project context at the start of each working session —
treating the AI's context as a managed engineering artifact, not an afterthought.

**Where to find it:**
- `CLAUDE.md` — AI session context management
- PR descriptions and ADRs throughout the repository — a mix of engineer-authored
  and AI-assisted, all reviewed and approved before merge
- ADRs 0001–0010 — decisions made by the engineer, documented in collaboration

---

## Requirement: Infrastructure as Code

> *"Participate in infrastructure provisioning and lifecycle management using
> infrastructure-as-code practices"*
> *"Experience with Terraform for infrastructure provisioning and state management"* (Nice to Have)

**What was built:**

Two complete Terraform implementations:

**GCP (decommissioned, preserved as record):** Nine `.tf` files in `infra/` covering
Cloud Run (backend + frontend), Cloud SQL Postgres, Artifact Registry, Secret Manager,
four service accounts with per-resource IAM, Workload Identity Federation for CI/CD
authentication, and a Cloud Monitoring stack with five alert policies. State stored in
GCS with versioning. All resources managed declaratively; destroyed cleanly via
`terraform destroy` when the platform pivot was executed.

**Cloudflare (active):** Four `.tf` files in `infra-cloudflare/` covering the D1
database resource (with `prevent_destroy = true`) and provider configuration. State
stored in Cloudflare R2 using the S3 backend — keeping state on the same platform as
the infrastructure it tracks. The Cloudflare Terraform provider authenticates via a
scoped API token passed as `TF_VAR_cloudflare_api_token`.

The boundary between Terraform and Wrangler is explicit: Terraform manages resource
existence and configuration; Wrangler manages application deployments and database
migrations. This separation prevents the anti-pattern of Terraform attempting to manage
application source code.

**Where to find it:**
- `infra/` — GCP Terraform (nine files, preserved as historical record)
- `infra-cloudflare/` — Cloudflare Terraform
- ADR-0005 (GCP): Workload Identity Federation
- ADR-0009 (Cloudflare): D1 database IaC decision
- ADR-0010 (Cloudflare): Terraform/Wrangler boundary

---

## Requirement: Documentation and Runbooks

> *"Document runbooks, architecture decisions, and pipeline configurations"*
> *"Strong written communication skills; comfortable writing documentation and runbooks"*

**What was built:**

- **10 Architecture Decision Records** (`docs/adr/`) covering every major decision
  from GCP through the Cloudflare migration. Each ADR follows a consistent format:
  Context, Options Considered, Decision, Consequences (Positive/Negative/Trade-offs),
  References.
- **`CLAUDE.md`** — living session context document maintained at the end of every
  working session. Tracks phase status, conventions established, active reminders,
  and pitfalls discovered.
- **`lessons_learned.md`** — issues encountered, resolutions, and interview-ready
  phrasings. Organized by domain (Git, GCP, Docker, Terraform, Cloudflare Workers).
- **`todos.md`** — deferred items with context on why they were deferred and what
  would need to happen to address them.
- **`docs/runbooks/git-workflow.md`** — git workflow cheat sheet covering branching,
  PRs, merge, cleanup, and recovery procedures.
- **PR descriptions** — every PR has a substantive description covering what changed,
  why the choices were made, and what was deliberately deferred. These function as
  an audit trail an interviewer can read to understand the project's evolution.

---

## Requirement: GCP Experience

> *"Familiarity with Google Cloud Platform (GCP) Cloud Run, IAM, Cloud Storage,
> or networking"* (Nice to Have)

**What was built:**

A complete GCP environment provisioned via Terraform, fully operational, and then
deliberately decommissioned as part of the Cloudflare migration:

- **Cloud Run:** Backend (FastAPI) and frontend (Streamlit) services with
  IAM-authenticated service-to-service calls via Google ID tokens.
- **Cloud SQL:** Postgres instance (db-f1-micro, ZONAL) with two-layer deletion
  protection (`deletion_protection = true` + `prevent_destroy = true`).
- **Artifact Registry:** Two Docker repositories with cleanup policies.
- **Secret Manager:** `GROQ_API_KEY` and `DATABASE_URL` as secret containers,
  values managed out-of-band.
- **IAM:** Four service accounts (ci-build, ci-deploy, backend-runtime,
  frontend-runtime) with per-resource bindings using `_iam_member` (additive).
- **Workload Identity Federation:** OIDC provider with `attribute_condition`
  restricting token exchange to the specific GitHub repository.
- **Cloud Monitoring:** Dashboard + five alert policies + notification channel.

The teardown sequence — removing `prevent_destroy`, setting
`deletion_protection = false`, running `terraform apply -target` before
`terraform destroy`, manually emptying and deleting the GCS state bucket — is
documented in ADR-0007 and the commit history.

**Where to find it:**
- `infra/` — nine GCP Terraform files (preserved)
- ADRs 0001–0006 — GCP decisions
- PR #17–#20 — teardown PRs

---

## The Migration Story

The most distinctive aspect of this project is not any individual component — it is
the end-to-end journey: *build it on GCP, get feedback from a real hiring team,
pivot to Cloudflare, re-platform the entire stack in under two weeks*.

That sequence demonstrates:
- The ability to evaluate platform options against business requirements
- The discipline to execute a significant architectural change cleanly (clean teardown,
  preserved ADRs, new ADRs explaining every decision)
- The speed that comes from AI-augmented engineering — a pl