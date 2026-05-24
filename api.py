import boto3
import json
import os
import uuid
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

lambda_client = boto3.client('lambda', region_name='us-east-1')
apigateway = boto3.client('apigateway', region_name='us-east-1')
dynamodb = boto3.resource('dynamodb', region_name='us-east-1')
ses = boto3.client('ses', region_name='us-east-1')

ROLE_ARN = 'arn:aws:iam::684103097402:role/step-functions-lambda-role'
EMAIL = os.getenv('YOUR_EMAIL', 'writewithaisha@gmail.com')
REGION = 'us-east-1'
ACCOUNT_ID = '684103097402'

SAMPLE_PRODUCTS = [
    {"product_id": "PROD-001", "name": "Burgundy Wrap Midi Dress", "price": "89.99", "category": "Dresses", "stock": "50"},
    {"product_id": "PROD-002", "name": "Black Wide Leg Trousers", "price": "59.99", "category": "Bottoms", "stock": "75"},
    {"product_id": "PROD-003", "name": "Camel Longline Coat", "price": "129.99", "category": "Outerwear", "stock": "30"},
    {"product_id": "PROD-004", "name": "Floral Midi Skirt", "price": "49.99", "category": "Bottoms", "stock": "100"},
    {"product_id": "PROD-005", "name": "Purple Satin Blouse", "price": "39.99", "category": "Tops", "stock": "80"},
    {"product_id": "PROD-006", "name": "Navy Blue Maxi Dress", "price": "79.99", "category": "Dresses", "stock": "60"},
    {"product_id": "PROD-007", "name": "Coral Pink Peplum Top", "price": "34.99", "category": "Tops", "stock": "90"},
    {"product_id": "PROD-008", "name": "Dark Wash Bootcut Jeans", "price": "69.99", "category": "Bottoms", "stock": "45"},
]

SAMPLE_CUSTOMERS = [
    {"product_id": "PROD-001", "customer_name": "Aisha Olatunji", "customer_email": "writewithaisha@gmail.com"},
    {"product_id": "PROD-003", "customer_name": "Amara Osei", "customer_email": "writewithaisha@gmail.com"},
    {"product_id": "PROD-006", "customer_name": "Sarah Johnson", "customer_email": "writewithaisha@gmail.com"},
    {"product_id": "PROD-007", "customer_name": "Lisa Thompson", "customer_email": "writewithaisha@gmail.com"},
    {"product_id": "PROD-002", "customer_name": "Fatima Malik", "customer_email": "writewithaisha@gmail.com"},
]

def seed_products():
    print("Seeding products to DynamoDB...")
    table = dynamodb.Table('ecommerce-products')
    for product in SAMPLE_PRODUCTS:
        table.put_item(Item=product)
        print(f"Added: {product['name']} - ${product['price']}")
    print()

def create_lambda_function(name, handler_code):
    import zipfile
    import io

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w') as zip_file:
        zip_file.writestr('index.py', handler_code)
    zip_buffer.seek(0)

    try:
        response = lambda_client.create_function(
            FunctionName=name,
            Runtime='python3.11',
            Role=ROLE_ARN,
            Handler='index.handler',
            Code={'ZipFile': zip_buffer.read()},
            Timeout=30,
            Environment={'Variables': {'EMAIL': EMAIL}}
        )
        print(f"Created Lambda: {name}")
        return response['FunctionArn']
    except lambda_client.exceptions.ResourceConflictException:
        response = lambda_client.get_function(FunctionName=name)
        print(f"Lambda exists: {name}")
        return response['Configuration']['FunctionArn']

def create_lambdas():
    print("Step 1: Creating API Lambda functions...")

    get_products_code = '''
import boto3
import json

def handler(event, context):
    dynamodb = boto3.resource('dynamodb', region_name='us-east-1')
    table = dynamodb.Table('ecommerce-products')
    response = table.scan()
    products = response['Items']
    return {
        'statusCode': 200,
        'headers': {'Content-Type': 'application/json'},
        'body': json.dumps({'products': products, 'count': len(products)})
    }
'''

    get_product_code = '''
import boto3
import json

def handler(event, context):
    dynamodb = boto3.resource('dynamodb', region_name='us-east-1')
    table = dynamodb.Table('ecommerce-products')
    product_id = event['pathParameters']['product_id']
    response = table.get_item(Key={'product_id': product_id})
    if 'Item' not in response:
        return {'statusCode': 404, 'body': json.dumps({'error': 'Product not found'})}
    return {
        'statusCode': 200,
        'headers': {'Content-Type': 'application/json'},
        'body': json.dumps(response['Item'])
    }
'''

    create_order_code = '''
import boto3
import json
import uuid
from datetime import datetime

def handler(event, context):
    dynamodb = boto3.resource('dynamodb', region_name='us-east-1')
    ses = boto3.client('ses', region_name='us-east-1')
    email = 'writewithaisha@gmail.com'

    body = json.loads(event.get('body', '{}'))
    products_table = dynamodb.Table('ecommerce-products')
    product = products_table.get_item(Key={'product_id': body['product_id']})

    if 'Item' not in product:
        return {'statusCode': 404, 'body': json.dumps({'error': 'Product not found'})}

    product_data = product['Item']
    order = {
        'order_id': f"ORD-{str(uuid.uuid4())[:8].upper()}",
        'product_id': body['product_id'],
        'product_name': product_data['name'],
        'customer_name': body.get('customer_name', 'Guest'),
        'customer_email': body.get('customer_email', email),
        'amount': product_data['price'],
        'status': 'confirmed',
        'created_at': datetime.now().isoformat()
    }

    orders_table = dynamodb.Table('ecommerce-orders')
    orders_table.put_item(Item=order)

    ses.send_email(
        Source=email,
        Destination={'ToAddresses': [email]},
        Message={
            'Subject': {'Data': f"Order Confirmed - {order['order_id']}"},
            'Body': {'Text': {'Data': f"""
Order Confirmation
==================
Order ID: {order['order_id']}
Product: {order['product_name']}
Customer: {order['customer_name']}
Amount: ${order['amount']}
Status: {order['status']}
Date: {order['created_at']}

Thank you for your order!
            """}}
        }
    )

    return {
        'statusCode': 201,
        'headers': {'Content-Type': 'application/json'},
        'body': json.dumps(order)
    }
'''

    get_orders_code = '''
import boto3
import json

def handler(event, context):
    dynamodb = boto3.resource('dynamodb', region_name='us-east-1')
    table = dynamodb.Table('ecommerce-orders')
    response = table.scan()
    orders = response['Items']
    return {
        'statusCode': 200,
        'headers': {'Content-Type': 'application/json'},
        'body': json.dumps({'orders': orders, 'count': len(orders)})
    }
'''

    lambdas = {}
    lambdas['get_products'] = create_lambda_function('ecommerce-get-products', get_products_code)
    lambdas['get_product'] = create_lambda_function('ecommerce-get-product', get_product_code)
    lambdas['create_order'] = create_lambda_function('ecommerce-create-order', create_order_code)
    lambdas['get_orders'] = create_lambda_function('ecommerce-get-orders', get_orders_code)

    print("All Lambda functions created!")
    print()
    return lambdas

def create_api(lambdas):
    print("Step 2: Creating API Gateway...")

    api = apigateway.create_rest_api(
        name='ecommerce-api',
        description='Serverless E-Commerce API'
    )
    api_id = api['id']
    print(f"API created: {api_id}")

    resources = apigateway.get_resources(restApiId=api_id)
    root_id = resources['items'][0]['id']

    products_resource = apigateway.create_resource(
        restApiId=api_id,
        parentId=root_id,
        pathPart='products'
    )

    orders_resource = apigateway.create_resource(
        restApiId=api_id,
        parentId=root_id,
        pathPart='orders'
    )

    def add_method(api_id, resource_id, method, lambda_arn):
        apigateway.put_method(
            restApiId=api_id,
            resourceId=resource_id,
            httpMethod=method,
            authorizationType='NONE'
        )
        apigateway.put_integration(
            restApiId=api_id,
            resourceId=resource_id,
            httpMethod=method,
            type='AWS_PROXY',
            integrationHttpMethod='POST',
            uri=f'arn:aws:apigateway:us-east-1:lambda:path/2015-03-31/functions/{lambda_arn}/invocations'
        )
        lambda_client.add_permission(
            FunctionName=lambda_arn,
            StatementId=f'apigateway-{method}-{resource_id}',
            Action='lambda:InvokeFunction',
            Principal='apigateway.amazonaws.com',
            SourceArn=f'arn:aws:execute-api:us-east-1:684103097402:{api_id}/*/*'
        )

    add_method(api_id, products_resource['id'], 'GET', lambdas['get_products'])
    add_method(api_id, orders_resource['id'], 'GET', lambdas['get_orders'])
    add_method(api_id, orders_resource['id'], 'POST', lambdas['create_order'])

    apigateway.create_deployment(
        restApiId=api_id,
        stageName='prod'
    )

    api_url = f"https://{api_id}.execute-api.us-east-1.amazonaws.com/prod"
    print(f"API deployed at: {api_url}")
    print()
    return api_id, api_url

def test_api(api_url):
    import urllib.request
    import time

    print("Step 3: Testing API endpoints...")
    time.sleep(3)

    print()
    print("GET /products")
    try:
        req = urllib.request.Request(f"{api_url}/products")
        response = urllib.request.urlopen(req)
        data = json.loads(response.read())
        print(f"Products available: {data['count']}")
        for p in data['products']:
            print(f"  - {p['name']} - ${p['price']}")
    except Exception as e:
        print(f"Error: {e}")

    print()
    print("POST /orders - Simulating 5 customers ordering...")
    total_revenue = 0
    orders_placed = []

    for customer in SAMPLE_CUSTOMERS:
        try:
            order_data = json.dumps(customer).encode()
            req = urllib.request.Request(
                f"{api_url}/orders",
                data=order_data,
                headers={'Content-Type': 'application/json'},
                method='POST'
            )
            response = urllib.request.urlopen(req)
            order = json.loads(response.read())
            orders_placed.append(order)
            total_revenue += float(order['amount'])
            print(f"  Order {order['order_id']} - {order['customer_name']} - {order['product_name']} - ${order['amount']}")
            time.sleep(1)
        except Exception as e:
            print(f"  Error: {e}")

    print()
    print("GET /orders")
    try:
        req = urllib.request.Request(f"{api_url}/orders")
        response = urllib.request.urlopen(req)
        data = json.loads(response.read())
        print(f"Total orders placed: {data['count']}")
        print(f"Total revenue: ${total_revenue:.2f}")
    except Exception as e:
        print(f"Error: {e}")

    return total_revenue, orders_placed

def cleanup(api_id):
    print()
    print("Step 4: Cleaning up...")

    try:
        apigateway.delete_rest_api(restApiId=api_id)
        print("API Gateway deleted")
    except Exception as e:
        print(f"Note: {e}")

    for name in ['ecommerce-get-products', 'ecommerce-get-product', 'ecommerce-create-order', 'ecommerce-get-orders']:
        try:
            lambda_client.delete_function(FunctionName=name)
            print(f"Deleted Lambda: {name}")
        except Exception as e:
            print(f"Note: {e}")

    for table_name in ['ecommerce-products', 'ecommerce-orders']:
        try:
            table = dynamodb.Table(table_name)
            table.delete()
            print(f"Deleted table: {table_name}")
        except Exception as e:
            print(f"Note: {e}")

def run():
    print("=" * 50)
    print("SERVERLESS E-COMMERCE API")
    print("=" * 50)
    print(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()

    seed_products()
    lambdas = create_lambdas()
    api_id, api_url = create_api(lambdas)
    total_revenue, orders = test_api(api_url)

    print()
    print("=" * 50)
    print("API REPORT")
    print("=" * 50)
    print(f"API URL: {api_url}")
    print(f"Endpoints:")
    print(f"  GET  {api_url}/products")
    print(f"  POST {api_url}/orders")
    print(f"  GET  {api_url}/orders")
    print(f"Total orders: {len(orders)}")
    print(f"Total revenue: ${total_revenue:.2f}")
    print()
    print("Serverless E-Commerce API complete!")

    cleanup(api_id)

if __name__ == "__main__":
    run()