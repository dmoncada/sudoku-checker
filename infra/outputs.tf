output "image_repository" {
  description = "Artifact Registry image name before the tag or digest."
  value       = local.image_repository
}

output "service_url" {
  description = "Cloud Run HTTPS endpoint."
  value       = google_cloud_run_v2_service.app.uri
}

output "custom_domain_url" {
  description = "Custom HTTPS URL when a Cloudflare zone is configured."
  value       = var.cloudflare_zone_id != null && var.custom_domain != null ? "https://${var.custom_domain}" : null
}
