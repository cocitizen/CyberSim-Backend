variable "ssh_public_key" {
  description = "Existing operator public key only; never provide a private key."
  type        = string
  validation {
    condition     = can(regex("^(ssh-ed25519|ssh-rsa|ecdsa-sha2-nistp256) [A-Za-z0-9+/=]+", var.ssh_public_key))
    error_message = "Provide an OpenSSH public key."
  }
}

variable "ssh_source_cidrs" {
  description = "Approved administrator IPv4 CIDRs, /24 or narrower. No browser-SSH alias."
  type        = set(string)
  validation {
    condition = length(var.ssh_source_cidrs) > 0 && alltrue([
      for cidr in var.ssh_source_cidrs : can(cidrnetmask(cidr)) && try(tonumber(split("/", cidr)[1]) >= 24, false)
    ])
    error_message = "At least one valid IPv4 CIDR, /24 or narrower, is required."
  }
}

variable "host_generation" {
  description = "Increment intentionally for replacement; a distinct name permits create-before-destroy."
  type        = string
  default     = "01"
  validation {
    condition     = can(regex("^[0-9]{2,4}$", var.host_generation))
    error_message = "Use a short numeric generation, such as 01."
  }
}

variable "api_hostname" {
  type        = string
  default     = "api-lightsail.cybersim.app"
  description = "Test API DNS name only; DNS creation is a separate reviewed action."
  validation {
    condition     = var.api_hostname == "api-lightsail.cybersim.app"
    error_message = "This root is restricted to the reviewed test API hostname."
  }
}

variable "final_snapshot_suffix" {
  type        = string
  default     = "review-before-teardown"
  description = "Choose a fresh suffix during the explicit test teardown review."
}
