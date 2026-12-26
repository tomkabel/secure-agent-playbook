terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.60"
    }
  }
}

variable "vpc_id" { type = string }
variable "app_subnet_cidr" { type = string }
variable "db_password" {
  type      = string
  sensitive = true
}

resource "aws_security_group" "db" {
  name   = "orders-db"
  vpc_id = var.vpc_id

  ingress {
    description = "postgres"
    from_port   = 5432
    to_port     = 5432
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = [var.app_subnet_cidr]
  }
}

resource "aws_db_instance" "orders" {
  identifier              = "orders"
  engine                  = "postgres"
  engine_version          = "16.4"
  instance_class          = "db.t4g.medium"
  allocated_storage       = 100
  username                = "orders_app"
  password                = var.db_password
  vpc_security_group_ids  = [aws_security_group.db.id]
  publicly_accessible     = true
  backup_retention_period = 14
  deletion_protection     = true
  storage_encrypted       = false
}

resource "aws_cloudwatch_log_group" "orders" {
  name              = "/orders/db"
  retention_in_days = 90
}
