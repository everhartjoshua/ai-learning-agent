# ──────────────────────────────────────────────────────────────────
# versions.tf — Terraform version + Cloudflare provider + R2 backend
# ──────────────────────────────────────────────────────────────────
# State lives in Cloudflare R2 (S3-compatible object storage).
# The bucket is created manually — same chicken-and-egg bootstrap
# as the GCS bucket in the GCP phase. Bucket name:
#   ai-learning-agent-tfstate
#
# Required environment variables before terraform init:
#   AWS_ACCESS_KEY_ID     — R2 API token Access Key ID
#   AWS_SECRET_ACCESS_KEY — R2 API token Secret Access Key
#   TF_VAR_cloudflare_api_token — Cloudflare API token

terraform {
  required_version = ">= 1.5"

  required_providers {
    cloudflare = {
      source  = "cloudflare/cloudflare"
      version = "~> 4.0"
    }
  }

  backend "s3" {
    bucket   = "ai-learning-agent-tfstate"
    key      = "infra-cloudflare/terraform.tfstate"
    region   = "auto"

    # Cloudflare R2 S3-compatible endpoint.
    # Replace <ACCOUNT_ID> with your Cloudflare account ID.
    endpoints = {
      s3 = "https://2040141b40e12ecb3906e1116145f099.r2.cloudflarestorage.com"
    }

    # R2 doesn't use AWS regions or checksums — disable these.
    skip_credentials_validation  = true
    skip_metadata_api_check      = true
    skip_region_validation       = true
    skip_requesting_account_id   = true
    use_path_style               = true
  }
}
