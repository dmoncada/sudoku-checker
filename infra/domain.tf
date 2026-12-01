resource "google_cloud_run_domain_mapping" "sudoku" {
  count    = var.cloudflare_zone_id == null ? 0 : 1
  name     = var.custom_domain
  location = google_cloud_run_v2_service.app.location

  metadata {
    namespace = var.project_id
  }

  spec {
    route_name = google_cloud_run_v2_service.app.name
  }

  lifecycle {
    precondition {
      condition     = var.custom_domain == null ? false : trimspace(var.custom_domain) != ""
      error_message = "Set custom_domain to your full hostname when cloudflare_zone_id is configured."
    }
  }
}

resource "cloudflare_dns_record" "sudoku" {
  count   = var.cloudflare_zone_id == null ? 0 : 1
  zone_id = var.cloudflare_zone_id
  name    = var.custom_domain
  type    = "CNAME"
  ttl     = 300
  proxied = false

  content = one([
    for record in google_cloud_run_domain_mapping.sudoku[count.index].status[0].resource_records :
    trimsuffix(record.rrdata, ".") if record.type == "CNAME"
  ])
}
