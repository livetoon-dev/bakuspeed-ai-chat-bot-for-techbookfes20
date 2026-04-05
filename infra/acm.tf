resource "aws_acm_certificate" "alb" {
  domain_name       = var.hostname
  validation_method = "DNS"

  lifecycle {
    create_before_destroy = true
  }

  tags = merge(local.common_tags, {
    Name = "${local.name_prefix}-alb-cert"
  })
}

resource "aws_acm_certificate_validation" "alb" {
  certificate_arn = aws_acm_certificate.alb.arn
  validation_record_fqdns = [
    for option in aws_acm_certificate.alb.domain_validation_options : option.resource_record_name
  ]

  timeouts {
    create = "45m"
  }
}
