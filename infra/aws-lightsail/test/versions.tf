terraform {
  required_version = ">= 1.6, < 2.0"
  # Supply an absolute path outside the checkout with init -backend-config.
  # Backend settings never contain credentials; see the trial operator guide.
  backend "local" {}
  required_providers {
    aws = { source = "hashicorp/aws", version = "= 5.100.0" }
  }
}

provider "aws" {
  region              = "us-east-1"
  allowed_account_ids = ["592016371171"]
  default_tags {
    tags = {
      Project = "CyberSim", Environment = "lightsail-test", ManagedBy = "Terraform"
    }
  }
}
