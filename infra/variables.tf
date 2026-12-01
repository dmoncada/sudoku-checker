variable "project_id" {
  description = "ID of a Google Cloud project with billing enabled."
  type        = string
}

variable "region" {
  description = "Region for Cloud Run and Artifact Registry."
  type        = string
  default     = "us-central1"
}

variable "image_digest" {
  description = "Artifact Registry manifest digest. Leave empty only for the initial registry bootstrap."
  type        = string
  default     = ""

  validation {
    condition     = var.image_digest == "" || can(regex("^sha256:[0-9a-f]{64}$", var.image_digest))
    error_message = "image_digest must be a sha256 digest."
  }
}

variable "public_access" {
  description = "Allow unauthenticated access from a browser."
  type        = bool
  default     = true
}

variable "deletion_protection" {
  description = "Protect the Cloud Run service from OpenTofu deletion."
  type        = bool
  default     = true
}

variable "custom_domain" {
  description = "Custom hostname for Cloud Run, such as sudoku.example.com. Required when cloudflare_zone_id is set."
  type        = string
  default     = null
}

variable "cloudflare_zone_id" {
  description = "Cloudflare zone ID for the custom hostname. Leave unset to use only the Cloud Run URL."
  type        = string
  default     = null

  validation {
    condition     = var.cloudflare_zone_id == null ? true : can(regex("^[a-f0-9]{32}$", var.cloudflare_zone_id))
    error_message = "cloudflare_zone_id must be a 32-character hexadecimal zone ID."
  }
}
