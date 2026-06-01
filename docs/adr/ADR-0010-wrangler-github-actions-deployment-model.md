# ADR-0010: Wrangler + GitHub Actions as the Deployment Model

**Status:** Accepted
**Date:** 2026-05-31
**Supersedes:** ADR-0005 (Workload Identity Federation for CI/CD authentication)

---

## Context

The application requires an automated deployment pipeline that ships Worker and Pages changes to production on every merge to `main`. On GCP, this involved building Docker images, pushing to Artifact Registry, and deploying to Cloud Run — authenticated via Workload Identity Federation. The migration to Cloudflare required a new deployment model.

Cloudflare's deployment model is fundamentally different from GCP's: there are no containers to build, no registry to push to, and no orchestration layer to update. Workers and Pages deploy from source. The entire deployment surface collapses to a single CLI tool: Wrangler.

---

## Options Considered

**Option A: Wrangler CLI in GitHub Actions (source-based deploy).**
A GitHub Actions workflow runs `wrangler deploy` (for the Worker) and `wrangler pages deploy` (for the Pages site) on every push to `main`. Authentication via a `CLOUDFLARE_API_TOKEN` stored in GitHub Secrets. No Docker, no image registry.

**Option B: Cloudflare's native GitHub integration.**
Cloudflare Pages has a built-in GitHub integration that auto-deploys on push. Simple to configure; zero pipeline code. Does not cover the Worker deploy, and removes the GitHub Actions artifact that demonstrates CI/CD pipeline authorship.

**Option C: Terraform-managed deployments.**
Manage Worker script content and Pages deployments through the Cloudflare Terraform provider. Rejected — Terraform is an infrastructure provisioning tool, not a deployment tool. Mixing application deployment into Terraform creates the same anti-pattern we avoided on GCP: `lifecycle.ignore_changes` on the running image. Infrastructure and deployment have different lifecycle units and should be managed by different tools.

---

## Decision

We chose **Option A: Wrangler CLI in GitHub Actions**.

Wrangler is Cloudflare's purpose-built deployment CLI. Using it in GitHub Actions produces a deployment pipeline that is simple, explicit, and directly demonstrable — the workflow file is source-controlled, the deploy steps are readable, and the pipeline execution is visible in the GitHub Actions tab.

The two-job structure (`deploy-worker` → `deploy-pages` with `needs: deploy-worker`) enforces backend-first deployment ordering. If a PR contains both API and frontend changes, the Worker deploys and is live before the Pages site updates. This prevents the frontend from calling an API endpoint that doesn't exist yet — the same concern that motivated Terraform's `lifecycle.ignore_changes` pattern on Cloud Run on GCP.

Cloudflare's token-based authentication is simpler than GCP's Workload Identity Federation. WIF requires an OIDC provider, attribute mappings, and `principalSet://` IAM bindings — powerful, but complex. Cloudflare's model is: create a scoped API token, store it in GitHub Secrets, Wrangler reads it from the environment. Two steps instead of eight, with the same security property: no static credentials in version control, short-lived access scoped to the minimum necessary permissions.

---

## Consequences

**Positive:**
- End-to-end deployment in 46 seconds (18s Worker + 21s Pages + overhead). Faster than the GCP pipeline which required a Docker build and push before the Cloud Run deploy.
- The deployment pipeline is fully auditable — every deploy is a GitHub Actions run with logs, triggered by a specific commit, visible to anyone with repo access.
- `workflow_dispatch` trigger allows manual re-runs from the GitHub Actions UI without requiring a commit.
- No Docker daemon, no container registry credentials, no image tagging strategy. The operational surface is dramatically smaller than the GCP equivalent.
- The PR process is the deployment gate. Branch protection on `main` requires a PR and passing CI checks before any code reaches the deployment pipeline.

**Negative:**
- Wrangler must be installed in the CI runner on every pipeline run (`npm install -g wrangler`). This adds ~6 seconds and a network dependency. Mitigated by pinning to the Wrangler version used locally.
- Cloudflare API token permissions must be carefully scoped. The "Edit Cloudflare Workers" template does not include D1 or Pages by default — both required manual addition, discovered during pipeline debugging.
- `wrangler pages project create` must run before `wrangler pages deploy` if the project doesn't exist in the account. The workflow includes a `|| true` guard to make the create step idempotent.
- GitHub Actions runner deprecation: Node 20 actions are deprecated in favor of Node 24 (effective September 2026). The `actions/checkout@v4` and `actions/setup-node@v4` actions will need version bumps before that date.

**Terraform / Wrangler boundary:**
Terraform manages the existence and configuration of infrastructure resources (D1 database, account-level settings). Wrangler manages deployments (Worker source, Pages builds, D1 schema migrations). This boundary is explicit and enforced: the Cloudflare Terraform provider does not deploy Worker code or run migrations. This mirrors the GCP pattern where Terraform owned the Cloud Run service definition but `lifecycle.ignore_changes` kept it from touching the running image.

---

## References

- `.github/workflows/deploy.yml` — CI/CD pipeline
- `worker/wrangler.toml` — Worker configuration
- `infra-cloudflare/` — Terraform configuration for Cloudflare infrastructure
- ADR-0005 (superseded) — GCP Workload Identity Federation
- [Wrangler CLI documentation](https://developers.cloudflare.com/workers/wrangler/)
- [GitHub Actions documentation](https://docs.github.com/en/actions)
