output "deployment" {
  description = "Public trial metadata for the operator scripts; no secret values."
  value = {
    environment            = "test"
    account_id             = "592016371171"
    region                 = "us-east-1"
    host                   = aws_lightsail_static_ip.backend.ip_address
    instance               = aws_lightsail_instance.backend.name
    private_ip             = aws_lightsail_instance.backend.private_ip_address
    management_transport   = "ssm"
    ssm_role_name          = aws_iam_role.ssm_hybrid.name
    ssm_console_enrollment = var.ssm_console_enrollment
    api_hostname           = var.api_hostname
    database_host          = aws_db_instance.trial.address
    database_name          = aws_db_instance.trial.db_name
    ui_origins             = local.ui_origins
    amplify_app_id         = aws_amplify_app.trial.id
    amplify_branch         = aws_amplify_branch.trial.branch_name
    amplify_url            = "https://${aws_amplify_branch.trial.branch_name}.${aws_amplify_app.trial.default_domain}"
  }
}

output "test_master_secret_arn" {
  description = "ARN only. An authenticated operator retrieves the value privately after approval; never add a secret-value data source."
  value       = aws_db_instance.trial.master_user_secret[0].secret_arn
}
