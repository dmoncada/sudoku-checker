terraform {
  required_version = ">= 1.8, < 2.0"

  required_providers {
    cloudflare = {
      source  = "cloudflare/cloudflare"
      version = "~> 5.0"
    }
    google = {
      source  = "hashicorp/google"
      version = "~> 7.0"
    }
  }

  backend "gcs" {}
}

provider "google" {
  project = var.project_id
  region  = var.region
}

resource "google_project_service" "artifact_registry" {
  service            = "artifactregistry.googleapis.com"
  disable_on_destroy = false
}

resource "google_project_service" "cloud_run" {
  service            = "run.googleapis.com"
  disable_on_destroy = false
}

resource "google_project_service" "iam" {
  service            = "iam.googleapis.com"
  disable_on_destroy = false
}

resource "google_artifact_registry_repository" "app" {
  location      = var.region
  repository_id = "sudoku"
  description   = "Sudoku Checker container images"
  format        = "DOCKER"

  depends_on = [google_project_service.artifact_registry]
}

locals {
  image_repository = "${google_artifact_registry_repository.app.location}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.app.repository_id}/sudoku-checker"
}

resource "google_service_account" "runtime" {
  account_id   = "sudoku-run"
  display_name = "Sudoku Checker Cloud Run runtime"

  depends_on = [google_project_service.iam]
}

resource "google_cloud_run_v2_service" "app" {
  name                 = "sudoku-checker"
  location             = var.region
  ingress              = "INGRESS_TRAFFIC_ALL"
  invoker_iam_disabled = var.public_access
  deletion_protection  = var.deletion_protection

  scaling {
    min_instance_count = 0
    max_instance_count = 3
  }

  template {
    service_account                  = google_service_account.runtime.email
    max_instance_request_concurrency = 4
    timeout                          = "60s"

    containers {
      image = "${local.image_repository}@${var.image_digest}"

      ports {
        container_port = 8080
      }

      resources {
        limits = {
          cpu    = "1"
          memory = "1Gi"
        }
      }

      startup_probe {
        timeout_seconds   = 2
        period_seconds    = 5
        failure_threshold = 12

        http_get {
          path = "/api/health"
          port = 8080
        }
      }
    }
  }

  lifecycle {
    precondition {
      condition     = var.image_digest != ""
      error_message = "Push an image and set image_digest before planning the Cloud Run service."
    }
  }

  depends_on = [google_project_service.cloud_run]
}
