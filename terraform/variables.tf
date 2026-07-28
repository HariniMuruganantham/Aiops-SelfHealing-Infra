variable "localstack_endpoint" {
  description = "LocalStack gateway endpoint (all services multiplexed through one port in modern LocalStack)"
  type        = string
  default     = "http://localhost:4566"
}

variable "aws_region" {
  description = "Region to report to the AWS SDK — LocalStack doesn't care which region, but the SDK requires one"
  type        = string
  default     = "us-east-1"
}

variable "ami_id" {
  description = "Mock AMI id — LocalStack doesn't validate this against a real image"
  type        = string
  default     = "ami-0abcdef1234567890"
}

variable "instance_type" {
  description = "Instance type used for all three simulated service hosts"
  type        = string
  default     = "t2.micro"
}

variable "services" {
  description = "Map of EC2 tag Name -> Service tag value, one per monitored microservice"
  type        = map(string)
  default = {
    "auth-svc"      = "auth-service"
    "payment-svc"   = "payment-service"
    "inventory-svc" = "inventory-service"
  }
}
