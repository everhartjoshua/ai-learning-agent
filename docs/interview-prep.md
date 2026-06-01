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

A two-job GitHub Actions deployment pipeline (`.github/workflows/deploy.yml`) that
triggers on every merge to `main`. The `deploy-worker` job deploys the Cloudflare
Worker from source using Wrangler CLI. The `deploy-pages` job deploys the Pages
frontend. The Pages job declares `needs: deploy-worker` — enforcing backend-first
deployment ordering so the API is live before the frontend updates.

An existing CI pipeline (`ci-lint.yml`, `ci-test.yml`) runs `ruff` linting and `pytest`
on every pull request, gating merges on passing checks.

Authentication uses a scoped `CLOUDFLARE_API_TOKEN` stored in GitHub Secrets —
no static credentials in version control.

End-to-end deployment time: **46 seconds** (18s Worker + 21s Pages + overhead).

**Where to find it:**
- `.github/workflows/deploy.yml` — deployment pipeline
- `.github/workflows/ci-lint.yml`, `ci-test.yml` — PR quality gates
- PR #30: initial pipeline implementation
- PR #33: Pages project creation fix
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

This entire project was built using Claude as the primary engineering tool. Every
phase — GCP infrastructure, Cloudflare migration, Workers Python backend, D1 schema,
GitHub Actions pipeline, Terraform configuration, and this documentation — was
developed in an extended pair-programming workflow with Claude.

Specific examples of AI-augmented engineering on this project:

- **IaC generation:** Terraform files for both GCP (nine `.tf` files) and Cloudflare
  (Cloudflare provider, R2 backend) were drafted with Claude and then reviewed,
  refined, and applied.
- **Pipeline debugging:** The CORS issue in Workers Python (`Response.new()` ignoring
  header dicts) was diagnosed and resolved through iterative debugging with Claude,
  leading to the discovery that `pyodide.ffi.to_js()` with `dict_converter=Object.fromEntries`
  is required for Python dicts to cross the JS bridge correctly.
- **Documentation:** All ADRs (0001–0010), PR descriptions, runbooks, and this
  document were written in collaboration with Claude.
- **Architecture decisions:** The platform pivot from GCP to Cloudflare, the Workers
  Python runtime selection, the D1 schema design, and the Terraform/Wrangler boundary
  were all evaluated with Claude as a sounding board.

The `CLAUDE.md` file at the repo root is the session context file maintained across
every working session — it documents the project state, conventions, and active
reminders so that the AI assistant has full context at the start of each session
without re-deriving it from scratch. This is itself an example of AI workflow
engineering: treating the AI's context as a managed artifact.

**Where to find it:**
- `CLAUDE.md` — session context management
- Every PR description in the repository — all written with Claude
- ADRs 0001–0010 — all drafted with Claude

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
- The speed that comes from AI-augmented engineering — a platform migration of this
  scope would typically take weeks; it was completed in days using Claude as a
  continuous pair programmer
- The judgment to know what to keep (the application logic, the git workflow discipline,
  the ADR format, the PR description standard) and what to replace (the infrastructure,
  the database, the deployment model)

This is the workflow the role describes: *"from prompt-to-code generation through
pull request, pipeline execution, and deployment to Cloudflare or GCP."*
