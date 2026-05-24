# Serverless E-Commerce API

Production-ready serverless e-commerce API built with AWS API Gateway, Lambda and DynamoDB.

## Endpoints
- GET /products — list all products
- POST /orders — create a new order
- GET /orders — list all orders

## What it does
- Serves product catalogue from DynamoDB
- Accepts and processes customer orders simultaneously
- Sends order confirmation emails via SES
- Scales automatically with zero server management
- Cleans up resources automatically after run

## AWS Services Used
- API Gateway for REST API
- Lambda for business logic
- DynamoDB for data storage
- SES for email notifications
- boto3

## Part of my 30 cloud projects series
Follow along: https://www.linkedin.com/in/aishatolatunji/
