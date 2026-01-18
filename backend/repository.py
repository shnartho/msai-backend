import boto3
from datetime import datetime, timedelta
from boto3.dynamodb.conditions import Key, Attr
from decimal import Decimal

dynamodb = boto3.resource('dynamodb', region_name='eu-west-3')
table = dynamodb.Table('user-orders-prod')

def convert_floats(obj):
    if isinstance(obj, float):
        return Decimal(str(obj))
    elif isinstance(obj, dict):
        return {k: convert_floats(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_floats(item) for item in obj]
    return obj

def convert_decimals(obj):
    if isinstance(obj, Decimal):
        return float(obj)
    elif isinstance(obj, dict):
        return {k: convert_decimals(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_decimals(item) for item in obj]
    return obj

def get_all_orders():
    """Get all orders from last 7 days - admin only"""
    seven_days_ago = (datetime.now() - timedelta(days=7)).isoformat()
    
    # Scan with filter for last 7 days only
    response = table.scan(
        FilterExpression=Attr('cT').gte(seven_days_ago)
    )
    items = response['Items']
    
    # Handle pagination if needed
    while 'LastEvaluatedKey' in response:
        response = table.scan(
            FilterExpression=Attr('cT').gte(seven_days_ago),
            ExclusiveStartKey=response['LastEvaluatedKey']
        )
        items.extend(response['Items'])
    
    # Sort manually since scan doesn't support ordering
    items = [convert_decimals(item) for item in items]
    items.sort(key=lambda x: x.get('cT', ''), reverse=True)
    return items

def get_user_orders(user_id):
    """Get all orders for a specific user from last 7 days"""
    seven_days_ago = (datetime.now() - timedelta(days=7)).isoformat()
    
    response = table.query(
        KeyConditionExpression=Key('userId').eq(user_id) & Key('cTOrderId').gte(seven_days_ago),
        ScanIndexForward=False  # DynamoDB sorts descending by cTOrderId (newest first)
    )
    
    items = response['Items']
    
    # Handle pagination if needed
    while 'LastEvaluatedKey' in response:
        response = table.query(
            KeyConditionExpression=Key('userId').eq(user_id) & Key('cTOrderId').gte(seven_days_ago),
            ScanIndexForward=False,
            ExclusiveStartKey=response['LastEvaluatedKey']
        )
        items.extend(response['Items'])
    
    return [convert_decimals(item) for item in items]

def get_order_by_user_and_order_id(user_id, order_id):
    """Get a specific order by userId and orderId using GSI"""
    response = table.query(
        IndexName='OrderIdIndex',
        KeyConditionExpression=Key('orderId').eq(order_id),
        ScanIndexForward=False  # DynamoDB sorts descending by cT (newest first)
    )
    
    items = response['Items']
    if items:
        # Filter by userId to ensure user owns this order
        user_orders = [item for item in items if item.get('userId') == user_id]
        if user_orders:
            # Already sorted by DynamoDB, return the first (latest)
            return convert_decimals(user_orders[0])
    return None

def get_order_by_id(order_id):
    """Get order by orderId using GSI - admin only"""
    response = table.query(
        IndexName='OrderIdIndex',
        KeyConditionExpression=Key('orderId').eq(order_id),
        ScanIndexForward=False  # DynamoDB sorts descending by cT (newest first)
    )
    
    items = response['Items']
    if items:
        # Already sorted by DynamoDB, return the first (latest)
        return convert_decimals(items[0])
    return None

def update_order_status(user_id, order_id, status):
    """Update order status using userId and orderId"""
    order = get_order_by_user_and_order_id(user_id, order_id) if user_id else get_order_by_id(order_id)
    if not order:
        raise ValueError('Order not found')
    
    response = table.update_item(
        Key={
            'userId': order['userId'],
            'cTOrderId': order['cTOrderId']
        },
        UpdateExpression='SET #s = :val',
        ExpressionAttributeNames={'#s': 'status'},
        ExpressionAttributeValues={':val': status},
        ReturnValues='ALL_NEW'
    )
    return convert_decimals(response['Attributes'])

def create_order(order_data):
    """Create a new order with proper keys"""
    ct = datetime.now().isoformat()
    order_data['cT'] = ct
    order_data['cTOrderId'] = f"{ct}#{order_data['orderId']}"
    order_data = convert_floats(order_data)
    table.put_item(Item=order_data)
    return convert_decimals(order_data)

def update_order_payment(user_id, order_id, payment_status, receipt_url=None):
    """Update order payment status"""
    order = get_order_by_user_and_order_id(user_id, order_id) if user_id else get_order_by_id(order_id)
    if not order:
        raise ValueError('Order not found')
    
    update_expression = 'SET payment.#s = :val'
    expression_attribute_names = {'#s': 'status'}
    expression_attribute_values = {':val': payment_status}
    
    if receipt_url is not None:
        update_expression += ', payment.receipt_url = :url'
        expression_attribute_values[':url'] = receipt_url
    
    response = table.update_item(
        Key={
            'userId': order['userId'],
            'cTOrderId': order['cTOrderId']
        },
        UpdateExpression=update_expression,
        ExpressionAttributeNames=expression_attribute_names,
        ExpressionAttributeValues=expression_attribute_values,
        ReturnValues='ALL_NEW'
    )
    return convert_decimals(response['Attributes'])
