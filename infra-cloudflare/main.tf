# ──────────────────────────────────────────────────────────────────
# main.tf — Cloudflare provider configuration
# ──────────────────────────────────────────────────────────────────
# API token is passed via TF_VAR_cloudflare_api_token environment
# variable — never hardcoded here. Same pattern as GCP: Terraform
# manages infrastructure, credentials stay out of version control.

provider "cloudflare" {
  api_token = var.cloudflare_api_token
}
