import json
import boto3
import os
from decimal import Decimal

# Initialize DynamoDB resource at module level for reuse across invocations
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table(os.environ['TABLE_NAME'])


# DynamoDB returns Decimal types for numbers. This encoder converts them to int/float for JSON.
class DecimalEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, Decimal):
            return int(obj) if obj % 1 == 0 else float(obj)
        return super().default(obj)


def _claims(event):
    return ((event.get('requestContext') or {}).get('authorizer') or {}).get('claims') or {}


def _is_admin(event):
    raw = _claims(event).get('cognito:groups', '')
    groups = {g.strip() for g in str(raw).split(',') if g.strip()}
    return 'Admins' in groups


def lambda_handler(event, context):
    http_method = event['httpMethod']
    resource = event.get('resource', '')
    path_params = event.get('pathParameters') or {}  # pathParameters is None when absent, not {}

    headers = {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Headers': 'Content-Type,X-Amz-Date,Authorization,X-Api-Key,X-Amz-Security-Token',
        'Access-Control-Allow-Methods': 'GET,POST,PUT,DELETE,OPTIONS'
    }

    # Handle browser CORS preflight for Lambda proxy integrations.
    if http_method == 'OPTIONS':
        return {
            'statusCode': 200,
            'headers': headers,
            'body': json.dumps({'message': 'CORS preflight OK'})
        }

    try:

        # ---------------------------------------------------------------
        # POST /fruits  -  Add a new fruit to the store inventory
        # Body: { "name": "Mango", "price": 3.50, "quantity": 100 }
        # ---------------------------------------------------------------
        if resource == '/fruits' and http_method == 'POST' and not _is_admin(event):
            return {
                'statusCode': 403,
                'headers': headers,
                'body': json.dumps({'message': 'Forbidden: Admins group required'})
            }

        if resource == '/fruits' and http_method == 'POST':
            body = json.loads(event['body'], parse_float=Decimal)
            fruit_name = str(body['name']).strip()
            fruit = {**body, 'name': fruit_name}
            table.put_item(Item=fruit)
            return {
                'statusCode': 201,
                'headers': headers,
                'body': json.dumps(fruit, cls=DecimalEncoder)
            }

        # ---------------------------------------------------------------
        # GET /fruits  -  List all fruits with their current stock levels
        # ---------------------------------------------------------------
        elif resource == '/fruits' and http_method == 'GET':
            response = table.scan(Limit=100)
            return {
                'statusCode': 200,
                'headers': headers,
                'body': json.dumps(response['Items'], cls=DecimalEncoder)
            }

        # ---------------------------------------------------------------
        # GET /fruits/{name}  -  Get a single fruit by its name
        # ---------------------------------------------------------------
        elif resource == '/fruits/{name}' and http_method == 'GET':
            fruit_name = path_params['name']
            response = table.get_item(Key={'name': fruit_name})
            if 'Item' not in response:
                return {
                    'statusCode': 404,
                    'headers': headers,
                    'body': json.dumps({'message': 'Fruit not found'})
                }
            return {
                'statusCode': 200,
                'headers': headers,
                'body': json.dumps(response['Item'], cls=DecimalEncoder)
            }

        # ---------------------------------------------------------------
        # PUT /fruits/{name}  — Admins only
        # ---------------------------------------------------------------
        elif resource == '/fruits/{name}' and http_method == 'PUT' and not _is_admin(event):
            return {
                'statusCode': 403,
                'headers': headers,
                'body': json.dumps({'message': 'Forbidden: Admins group required'})
            }

        # ---------------------------------------------------------------
        # DELETE /fruits/{name}  — Admins only
        # ---------------------------------------------------------------
        elif resource == '/fruits/{name}' and http_method == 'DELETE' and not _is_admin(event):
            return {
                'statusCode': 403,
                'headers': headers,
                'body': json.dumps({'message': 'Forbidden: Admins group required'})
            }

        # ---------------------------------------------------------------
        # PUT /fruits/{name}  -  Restock or remove stale stock
        #
        # To restock (delivery arrived):
        #   Body: { "add_quantity": 50 }
        #   Uses atomic ADD — no read-before-write needed.
        #   Returns the new quantity after the update.
        #
        # To remove stale/spoiled stock:
        #   Body: { "remove_quantity": 20 }
        #   Uses a negative ADD with a ConditionExpression to prevent the
        #   quantity going below zero (can't remove more than you have).
        #   If there isn't enough to remove, returns 409 with remaining_stock.
        # ---------------------------------------------------------------
        elif resource == '/fruits/{name}' and http_method == 'PUT':
            fruit_name = path_params['name']
            body = json.loads(event['body'], parse_float=Decimal)

            if 'remove_quantity' in body:
                # --- Stale stock removal ---
                remove_qty = Decimal(str(body['remove_quantity']))
                try:
                    response = table.update_item(
                        Key={'name': fruit_name},
                        # Negative ADD atomically subtracts from the current quantity.
                        UpdateExpression='ADD quantity :neg',
                        # Guard: only allow removal if we actually have that much to remove.
                        ConditionExpression='quantity >= :remove_qty',
                        ExpressionAttributeValues={
                            ':neg': -remove_qty,
                            ':remove_qty': remove_qty
                        },
                        ReturnValues='ALL_NEW'
                    )
                    updated = response.get('Attributes', {})
                    return {
                        'statusCode': 200,
                        'headers': headers,
                        'body': json.dumps({
                            'message': 'Stale stock removed',
                            'name': fruit_name,
                            'new_quantity': updated.get('quantity')
                        }, cls=DecimalEncoder)
                    }
                except dynamodb.meta.client.exceptions.ConditionalCheckFailedException:
                    # Tried to remove more than is in stock.
                    # Fetch the real current quantity so the caller knows what is available.
                    current = table.get_item(Key={'name': fruit_name})
                    remaining = current.get('Item', {}).get('quantity', 0)
                    return {
                        'statusCode': 409,
                        'headers': headers,
                        'body': json.dumps({
                            'message': 'Cannot remove that quantity — not enough in stock',
                            'name': fruit_name,
                            'requested_removal': int(remove_qty),
                            'remaining_stock': remaining
                        }, cls=DecimalEncoder)
                    }
            else:
                # --- Restock (delivery arrived) ---
                add_quantity = Decimal(str(body.get('add_quantity', 0)))
                response = table.update_item(
                    Key={'name': fruit_name},
                    UpdateExpression='ADD quantity :add_qty',
                    ExpressionAttributeValues={':add_qty': add_quantity},
                    ReturnValues='ALL_NEW'
                )
                updated = response.get('Attributes', {})
                return {
                    'statusCode': 200,
                    'headers': headers,
                    'body': json.dumps({
                        'message': 'Stock updated',
                        'name': fruit_name,
                        'new_quantity': updated.get('quantity')
                    }, cls=DecimalEncoder)
                }

        # ---------------------------------------------------------------
        # DELETE /fruits/{name}  -  Remove a fruit from the inventory
        # ---------------------------------------------------------------
        elif resource == '/fruits/{name}' and http_method == 'DELETE':
            fruit_name = path_params['name']
            table.delete_item(Key={'name': fruit_name})
            return {
                'statusCode': 200,
                'headers': headers,
                'body': json.dumps({'message': 'Fruit removed from inventory', 'name': fruit_name})
            }

        # ---------------------------------------------------------------
        # POST /orders  -  A customer places an order
        # Body: { "fruit_name": "Mango", "quantity": 10 }
        #
        # This atomically decrements the stock using a ConditionExpression.
        # If stock is insufficient, DynamoDB raises ConditionalCheckFailedException
        # and we return 409 Conflict without modifying any data.
        # The 409 includes remaining_stock (fetched via get_item) so the
        # customer can resubmit with a valid quantity immediately.
        # ---------------------------------------------------------------
        elif resource == '/orders' and http_method == 'POST':
            body = json.loads(event['body'], parse_float=Decimal)
            fruit_name = body['fruit_name']
            order_qty = Decimal(str(body['quantity']))

            try:
                response = table.update_item(
                    Key={'name': fruit_name},
                    # ADD with a negative value decrements the stock atomically.
                    UpdateExpression='ADD quantity :decrement',
                    # Guard: only allow the update if current stock >= order quantity.
                    ConditionExpression='quantity >= :order_qty',
                    ExpressionAttributeValues={
                        ':decrement': -order_qty,   # negative ADD = subtract
                        ':order_qty': order_qty
                    },
                    ReturnValues='ALL_NEW'
                )
                updated = response.get('Attributes', {})
                remaining = updated.get('quantity', 0)

                # Warn in the response if stock is now very low (but not zero)
                message = 'Order placed successfully'
                if remaining == 0:
                    message = 'Order placed. Stock is now empty — time to reorder!'

                return {
                    'statusCode': 200,
                    'headers': headers,
                    'body': json.dumps({
                        'message': message,
                        'fruit_name': fruit_name,
                        'ordered_quantity': int(order_qty),
                        'remaining_stock': remaining
                    }, cls=DecimalEncoder)
                }

            except dynamodb.meta.client.exceptions.ConditionalCheckFailedException:
                # Stock was insufficient — the DynamoDB condition was not met.
                # No data was modified. Fetch the actual current stock so the
                # customer knows the real available quantity and can resubmit.
                current = table.get_item(Key={'name': fruit_name})
                remaining = current.get('Item', {}).get('quantity', 0)
                return {
                    'statusCode': 409,
                    'headers': headers,
                    'body': json.dumps({
                        'message': 'Out of stock — not enough quantity to fulfil this order',
                        'fruit_name': fruit_name,
                        'requested_quantity': int(order_qty),
                        'remaining_stock': remaining
                    }, cls=DecimalEncoder)
                }

        else:
            return {
                'statusCode': 400,
                'headers': headers,
                'body': json.dumps({'message': 'Unsupported route'})
            }

    except Exception as e:
        print(f'Error: {e}')
        return {
            'statusCode': 500,
            'headers': headers,
            'body': json.dumps({'message': 'Internal server error'})
        }
