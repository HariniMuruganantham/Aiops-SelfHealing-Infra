terraform {
  required_version = ">= 1.5.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    tls = {
      source  = "hashicorp/tls"
      version = "~> 4.0"
    }
  }
}

# All requests are routed to LocalStack instead of real AWS. This mirrors
# scripts/init-aws.sh, but as declarative, idempotent, plan-able state
# instead of a shell script full of `|| true` guards against re-runs.
provider "aws" {
  region                      = var.aws_region
  access_key                  = "test"
  secret_key                  = "test"
  skip_credentials_validation = true
  skip_metadata_api_check     = true
  skip_requesting_account_id  = true

  endpoints {
    ec2        = var.localstack_endpoint
    sns        = var.localstack_endpoint
    cloudwatch = var.localstack_endpoint
  }
}

# Generated on every apply — this is LocalStack-only, throwaway
# infrastructure, so there's no real key material to protect and no need
# for the user to hand-supply a public key file.
resource "tls_private_key" "aiops" {
  algorithm = "RSA"
  rsa_bits  = 2048
}

resource "aws_key_pair" "aiops" {
  key_name   = "aiops-key"
  public_key = tls_private_key.aiops.public_key_openssh
}

resource "aws_instance" "service" {
  for_each      = var.services
  ami           = var.ami_id
  instance_type = var.instance_type
  key_name      = aws_key_pair.aiops.key_name

  tags = {
    Name    = each.key
    Service = each.value
  }
}

resource "aws_sns_topic" "aiops_alerts" {
  name = "aiops-alerts"
}

resource "aws_cloudwatch_metric_alarm" "auth_high_latency" {
  alarm_name          = "auth-svc-high-latency"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 1
  metric_name         = "Latency"
  namespace           = "AIOps/Services"
  period              = 60
  statistic           = "Average"
  threshold           = 1000
  alarm_actions       = [aws_sns_topic.aiops_alerts.arn]
}
