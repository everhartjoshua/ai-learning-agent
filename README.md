# AI Learning Agent

[![Deploy to Cloudflare](https://github.com/everhartjoshua/ai-learning-agent/actions/workflows/deploy.yml/badge.svg)](https://github.com/everhartjoshua/ai-learning-agent/actions/workflows/deploy.yml)

A personalized learning application that builds a custom curriculum from a job description, assesses the student's existing knowledge, generates ground-up lessons tied to practice exercises, and adaptively re-teaches concepts when the student struggles. Includes an in-lesson chatbot that answers questions about the material and gives Socratic hints during practice without revealing answers.

**Live application:** https://learning-agent-ui.pages.dev

---

## Architecture

The application runs entirely on Cloudflare's edge network:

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
│  │  GitHub Actions: CI lint/test + CD via Wrangler          │    │
│  └─────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────┘
```

---

## Repository structure

```
ai-learning-agent/
├── worker/               # Cloudflare Worker — Python runtime API
│   ├── src/
│   │   ├── index.py      # Fetch handler and route dispatcher
│   │   ├── agents.py     # Curriculum, assessment, and tutor agents
│   │   └── llm.py        # Groq API client (fetch-based, no SDK)
│   ├── migrations/       # D1 schema migrations (Wrangler)
│   └── wrangler.toml     # Worker and D1 binding configuration
├── pages/                # Cloudflare Pages — HTML/JS single-page app
│   └── index.html
├── infra-cloudflare/     # Terraform — Cloudflare provider + R2 state backend
├── infra/                # Terraform — GCP (decommissioned, preserved as record)
├── backend/              # Original FastAPI backend (pre-migration, not deployed)
├── frontend/             # Original Streamlit frontend (pre-migration, not deployed)
├── docs/
│   ├── adr/              # Architecture Decision Records (ADR-0001 through ADR-0010)
│   ├── runbooks/         # Operational runbooks
│   └── interview-prep.md # Project portfolio overview mapped to role requirements
├── .github/
│   └── workflows/
│       ├── deploy.yml    # CD: deploy Worker + Pages on merge to main
│       ├── ci-lint.yml   # CI: ruff linting on PR
│       └── ci-test.yml   # CI: pytest on PR
└── CLAUDE.md             # Session context for AI-assisted development
```

---

## Platform history

This application was originally built on GCP (Cloud Run, Cloud SQL, Artifact Registry, Secret Manager, Workload Identity Federation, Cloud Monitoring) and managed via Terraform. After feedback from a hiring interview requesting Cloudflare experience, the entire stack was re-platformed onto Cloudflare — Workers, Pages, D1 — in under two weeks.

The GCP Terraform configuration (`infra/`) and ADRs (0001–0006) are preserved as a historical record of that phase. ADR-0007 documents the migration decision.

See `docs/interview-prep.md` for a full mapping of the project to the role requirements.

---

## Deployment

Every merge to `main` triggers the GitHub Actions deployment pipeline:

1. `deploy-worker` — runs `wrangler deploy` from `worker/`
2. `deploy-pages` — runs `wrangler pages deploy pages/` (after Worker succeeds)

Authentication uses a scoped `CLOUDFLARE_API_TOKEN` stored in GitHub Secrets.

Infrastructure is managed via Terraform in `infra-cloudflare/`, with state stored in Cloudflare R2.

---

## ADR catalog

| ADR | Decision |
|-----|----------|
| 0001 | Use Cloud Run as deployment target (GCP — superseded) |
| 0002 | Use Cloud SQL for PostgreSQL (GCP — superseded) |
| 0003 | Secrets management via Secret Manager (GCP — superseded) |
| 0004 | Container image registry layout (GCP — superseded) |
| 0005 | Workload Identity Federation for CI/CD (GCP — superseded) |
| 0006 | Monitoring, logging, and alerting stack (GCP — superseded) |
| 0007 | Platform migration from GCP to Cloudflare |
| 0008 | Cloudflare Workers (Python runtime) as compute layer |
| 0009 | D1 (SQLite) as the database layer |
| 0010