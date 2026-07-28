output "instance_ids" {
  description = "Map of service name -> EC2 instance id, for wiring into the backend's instance registry"
  value       = { for name, inst in aws_instance.service : name => inst.id }
}

output "sns_topic_arn" {
  value = aws_sns_topic.aiops_alerts.arn
}

output "cloudwatch_alarm_name" {
  value = aws_cloudwatch_metric_alarm.auth_high_latency.alarm_name
}
