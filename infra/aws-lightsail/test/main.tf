locals {
  name = "cybersim-lightsail-test"
  ui_origins = join(",", [
    "https://lightsail.cybersim.app",
    "https://${aws_amplify_branch.trial.branch_name}.${aws_amplify_app.trial.default_domain}"
  ])
}

data "aws_vpc" "default" {
  default = true
  lifecycle {
    postcondition {
      condition     = self.id == "vpc-a4de9ade"
      error_message = "Unexpected default VPC; stop and review."
    }
  }
}

data "aws_subnets" "default" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }
  filter {
    name   = "default-for-az"
    values = ["true"]
  }
}

resource "aws_lightsail_key_pair" "operator" {
  name       = "${local.name}-operator"
  public_key = var.ssh_public_key
}

# Hybrid managed-node identity, not an EC2 instance profile. Activation values
# are created by the operator outside Terraform and never enter state/user data.
resource "aws_iam_role" "ssm_hybrid" {
  name = "${local.name}-ssm"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "ssm.amazonaws.com" }
      Condition = {
        StringEquals = { "aws:SourceAccount" = "592016371171" }
        ArnLike      = { "aws:SourceArn" = "arn:aws:ssm:us-east-1:592016371171:*" }
      }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "ssm_core" {
  role       = aws_iam_role.ssm_hybrid.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_role_policy" "ssm_no_parameters" {
  name = "deny-application-parameter-reads"
  role = aws_iam_role.ssm_hybrid.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Deny"
      Action   = ["ssm:GetParameter", "ssm:GetParameters", "ssm:GetParametersByPath"]
      Resource = "*"
    }]
  })
}

resource "aws_lightsail_instance" "backend" {
  name              = "${local.name}-${var.host_generation}"
  availability_zone = "us-east-1a"
  blueprint_id      = "ubuntu_24_04"
  bundle_id         = "small_3_0"
  ip_address_type   = "ipv4"
  key_pair_name     = aws_lightsail_key_pair.operator.name
  # Lightsail launch scripts use a single line. The inspected, versioned script
  # is encoded here without any secrets, then executed on the new host.
  user_data = "echo '${base64gzip(templatefile("${path.module}/../runtime/bootstrap.sh.tftpl", {
    compose_text  = file("${path.module}/../runtime/compose.yaml")
    caddy_text    = file("${path.module}/../runtime/Caddyfile")
    release_text  = file("${path.module}/../runtime/release.sh")
    secrets_text  = file("${path.module}/../runtime/check-secrets.py")
    roles_text    = file("${path.module}/../runtime/test-role.sql")
    enroll_text   = file("${path.module}/../runtime/enroll-ssm.py")
    ssm_key_text  = file("${path.module}/../runtime/ssm-setup-public.asc")
    instance_name = "${local.name}-${var.host_generation}"
    api_hostname  = var.api_hostname
    ui_origins    = local.ui_origins
    database_host = aws_db_instance.trial.address
    ca_sha256     = trimspace(file("${path.module}/../runtime/rds-ca.sha256"))
  }))}' | base64 -d | gzip -d > /root/cybersim-bootstrap.sh && bash /root/cybersim-bootstrap.sh"
  # Launch content is immutable. Bump host_generation to roll a new host;
  # repairing the current host must not make firewall updates replace it.
  lifecycle {
    create_before_destroy = true
    ignore_changes        = [user_data]
  }
}

resource "aws_lightsail_instance_public_ports" "backend" {
  instance_name = aws_lightsail_instance.backend.name
  port_info {
    protocol          = "tcp"
    from_port         = 80
    to_port           = 80
    cidrs             = ["0.0.0.0/0"]
    ipv6_cidrs        = []
    cidr_list_aliases = []
  }
  port_info {
    protocol          = "tcp"
    from_port         = 443
    to_port           = 443
    cidrs             = ["0.0.0.0/0"]
    ipv6_cidrs        = []
    cidr_list_aliases = []
  }
  dynamic "port_info" {
    for_each = var.ssm_console_enrollment ? [true] : []
    content {
      protocol          = "tcp"
      from_port         = 22
      to_port           = 22
      cidrs             = []
      ipv6_cidrs        = []
      cidr_list_aliases = ["lightsail-connect"]
    }
  }
}

resource "aws_lightsail_static_ip" "backend" {
  name = "${local.name}-ip"
}

resource "aws_lightsail_static_ip_attachment" "backend" {
  static_ip_name = aws_lightsail_static_ip.backend.name
  instance_name  = aws_lightsail_instance.backend.name
}

resource "aws_db_subnet_group" "trial" {
  name       = local.name
  subnet_ids = data.aws_subnets.default.ids
}

resource "aws_security_group" "database" {
  name        = "${local.name}-db"
  description = "Only the trial Lightsail private address may reach test PostgreSQL."
  vpc_id      = data.aws_vpc.default.id
}

resource "aws_vpc_security_group_ingress_rule" "postgres" {
  security_group_id = aws_security_group.database.id
  description       = "Trial host only; updated when its private address changes."
  ip_protocol       = "tcp"
  from_port         = 5432
  to_port           = 5432
  cidr_ipv4         = "${aws_lightsail_instance.backend.private_ip_address}/32"
  lifecycle { create_before_destroy = true }
}

resource "aws_db_instance" "trial" {
  identifier                  = local.name
  engine                      = "postgres"
  engine_version              = "17.9"
  instance_class              = "db.t4g.micro"
  allocated_storage           = 20
  storage_type                = "gp3"
  storage_encrypted           = true
  db_name                     = "cybersim_lightsail_test"
  username                    = "cybersim_owner"
  manage_master_user_password = true
  db_subnet_group_name        = aws_db_subnet_group.trial.name
  vpc_security_group_ids      = [aws_security_group.database.id]
  publicly_accessible         = false
  multi_az                    = false
  backup_retention_period     = 1
  auto_minor_version_upgrade  = true
  deletion_protection         = true
  skip_final_snapshot         = false
  final_snapshot_identifier   = "${local.name}-${var.final_snapshot_suffix}"
  copy_tags_to_snapshot       = true
  lifecycle { prevent_destroy = true }
}

# A dedicated static-hosting app with manual releases: no repository token,
# shared production settings, auto-build, or push-triggered deployment.
resource "aws_amplify_app" "trial" {
  name                        = local.name
  platform                    = "WEB"
  enable_auto_branch_creation = false
  environment_variables       = { REACT_APP_API_URL = "https://${var.api_hostname}" }
  custom_rule {
    source = "</^[^.]+$|\\.(?!(css|gif|ico|jpg|js|png|txt|svg|woff|woff2|ttf|map|json)$)([^.]+$)/>"
    target = "/index.html"
    status = "200"
  }
}

resource "aws_amplify_branch" "trial" {
  app_id            = aws_amplify_app.trial.id
  branch_name       = "lightsail"
  stage             = "DEVELOPMENT"
  enable_auto_build = false
  framework         = "React"
}
