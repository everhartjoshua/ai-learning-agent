# ──────────────────────────────────────────────────────────────────
# cloudflare.tf — Cloudflare infrastructure resources
# ──────────────────────────────────────────────────────────────────
# Terraform manages the infrastructure layer:
#   - D1 database (schema migrations run via Wrangler, not Terraform)
#   - Workers script registration
#   - Pages project
#
# Wrangler manages the deployment layer:
#   - Worker source code deploys
#   - Pages site deploys
#   - D1 migration application
#
# This boundary mirrors the GCP pattern: Terraform owned the Cloud
# Run service definition; Wrangler/CD owned the running image.

# ── D1 Database ───────────────────────────────────────────────────
# Declares the D1 database as infrastructure. The actual schema
# (0001_initial_schema.sql) is applied separately via:
#   wrangler d1 migrations apply learning-agent-db --remote

resource "cloudflare_d1_database" "learning_agent" {
  account_id = var.cloudflare_account_id
  name       = "learning-agent-db"

  lifecycle {
    # Prevent accidental destruction of the database.
    # To delete: remove this block, then terraform destroy.
    prevent_destroy = true
  }
}

# ── Outputs ───────────────────────────────────────────────────────

output "d1_database_id" {
  description = "D1 database ID — used in wrangler.toml binding."
  value       = cloudflare_d1_database.learning_agent.id
}
