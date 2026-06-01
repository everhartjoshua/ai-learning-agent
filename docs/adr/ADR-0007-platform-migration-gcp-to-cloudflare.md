# ADR-0007: Platform Migration from GCP to Cloudflare

**Status:** Accepted
**Date:** 2026-05-31
**Supersedes:** ADR-0001 (Cloud Run), ADR-0002 (Cloud SQL), ADR-0003 (Secret Manager), ADR-0004 (Artifact Registry), ADR-0005 (Workload Identity Federation), ADR-0006 (Monitoring)

---

## Context

The AI Learning Agent was initially migrated to GCP using Cloud Run, Cloud SQL, Artifact Registry, Secret Manager, and Cloud Monitoring — all managed via Terraform and deployed through a GitHub Actions CI/CD pipeline. That infrastructure was fully operational.

After a first-round interview with the target employer (Commerce / BigCommerce), the hiring team specifically requested Cloudflare experience as a prerequisite for the next interview round. The job description explicitly requires: *"Experience configuring and managing deployments on Cloudflare, including environment management and build configuration"* and calls out deployment to *"Cloudflare or GCP"* as the target delivery surface.

This created a binary decision: extend the GCP implementation into later phases (monitoring, runbooks, interview write-up) or pivot the entire platform to Cloudflare and rebuild the infrastructure story around the hiring team's actual requirements.

---

## Options Considered

**Option A: Keep GCP, add Cloudflare as a network layer.**
Use Cloudflare Tunnel to proxy traffic from GCP Cloud Run through Cloudflare's network. This would add CDN, DDoS protection, and WAF without a full migration. It would not demonstrate Cloudflare Workers, D1, or Pages — the platform-native products the hiring team cares about.

**Option B: Full migration to Cloudflare (Path A).**
Decommission GCP entirely. Rewrite the FastAPI backend as Cloudflare Workers (Python runtime), replace Streamlit with an HTML/JS SPA on Cloudflare Pages, replace Cloud SQL with D1 (SQLite), replace Secret Manager with Workers Secrets, manage infrastructure with the Cloudflare Terraform provider and Wrangler CLI, and deploy via GitHub Actions.

**Option C: Keep GCP running, build Cloudflare in parallel.**
Maintain both environments during the migration. Rejected due to cost and complexity — running two full stacks during a job search has no practical benefit.

---

## Decision

We chose **Option B: full migration to Cloudflare**.

The decision is straightforward: the hiring team told us what they need to see. Delivering a live application running on Workers + Pages + D1 with a working GitHub Actions deployment pipeline is a more direct answer to their requirements than a GCP implementation with a Cloudflare network overlay.

The migration also produces a better portfolio story. The arc — *"I built it on GCP, then the company I was interviewing with asked for Cloudflare experience, so I re-platformed it in a week"* — demonstrates adaptability, platform breadth, and the ability to execute a significant architectural change under deadline pressure. Those are exactly the qualities this role requires.

---

## Consequences

**Positive:**
- Live application running on Cloudflare Workers, Pages, and D1 — directly demonstrating the skills the JD requires.
- Zero cold-start latency on Workers (V8 isolates vs. container startup).
- No container registry, no Docker images, no build/push pipeline — the operational surface is significantly smaller than GCP.
- Wrangler deploys from source in seconds; GitHub Actions pipeline is 46 seconds end-to-end.
- Free tier covers the entire project — no ongoing cloud spend.
- GCP experience is preserved and documented as a "Nice to Have" the JD explicitly lists: Cloud Run, IAM, Cloud Storage, Terraform.

**Negative:**
- Streamlit cannot run as a serverless function — the frontend required a full rewrite as HTML/JS. This added significant scope to the migration.
- Workers Python (Pyodide) has package constraints: the OpenAI SDK and SQLAlchemy both have native extensions that don't run in the Workers runtime. Both required custom replacements (direct Groq API calls via `fetch`, raw D1 SQL instead of ORM).
- `asyncio.gather()` with JavaScript `fetch` calls is unreliable in Workers Python — parallel LLM calls had to be rewritten as sequential with delays to avoid Groq's free-tier rate limits.
- Groq's free-tier token limit (6,000 TPM for `llama-3.1-8b-instant`) caused rate limiting during multi-section lesson generation. Resolved by switching to `meta-llama/llama-4-scout-17b-16e-instruct` (30,000 TPM).

**Trade-offs:**
- The GCP ADRs (0001–0006) are preserved as historical record and continue to demonstrate Terraform, WIF, IAM, Cloud Run, and Cloud SQL experience — all listed as "Nice to Have" in the JD.
- The migration story is itself a portfolio artifact: it demonstrates the ability to evaluate platform options against business requirements and execute a re-platforming decision.

---

## References

- [GCP Phase PRs #1–#17](https://github.com/everhartjoshua/ai-learning-agent/pulls?q=is%3Apr+is%3Aclosed)
- [Cloudflare Phase PRs #18–#33](https://github.com/everhartjoshua/ai-learning-agent/pulls?q=is%3Apr+is%3Aclosed)
- ADR-0001 through ADR-0006 (GCP decisions, preserved in `docs/adr/`)
- Commerce / BigCommerce IT Infrastructure Engineer II job description
