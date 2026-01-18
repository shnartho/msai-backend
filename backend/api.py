import json
import os
import stripe
import logging
import re
import time
import secrets
from repository import *
from jwt_validation import validate_token

logger = logging.getLogger()
logger.setLevel(logging.INFO)

ORDER_STATUS_PROCESSING_PAYMENT = 'processing_payment'
ORDER_STATUS_ORDERED = 'ordered'
ORDER_STATUS_PREPARING = 'preparing'
ORDER_STATUS_DELIVERING = 'delivering'
ORDER_STATUS_COMPLETED = 'completed'
ORDER_STATUS_CANCELLED = 'cancelled'

def generate_order_id():
    ms = int(time.time() * 1000)
    r = secrets.token_hex(2)
    return f"{ms}{r}"

stripe.api_key = os.getenv('STRIPE_SECRET_KEY')
webhook_secret = os.getenv('STRIPE_WEBHOOK_SECRET')
frontend_url = os.getenv('FRONTEND_URL')
backend_url = os.getenv('BACKEND_URL')

def get_orders_handler(headers):
    """Get user's own orders - requires JWT authentication"""
    payload, error = validate_token(headers)
    if error:
        return {'statusCode': 401 if 'expired' in error['error'] or 'invalid' in error['error'] else 403, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*'}, 'body': json.dumps(error)}
    
    user_id = payload.get('sub')  # Extract userId from JWT
    if not user_id:
        return {'statusCode': 400, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*'}, 'body': json.dumps({'error': 'Invalid token: missing user ID'})}
    
    orders = get_user_orders(user_id)
    return {'statusCode': 200, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'Content-Type,Authorization', 'Access-Control-Allow-Methods': 'GET,PUT,POST,DELETE,OPTIONS'}, 'body': json.dumps(orders)}

def checkout_handler(headers, body):
    """Checkout endpoint - requires JWT authentication"""
    payload, error = validate_token(headers)
    if error:
        return {'statusCode': 401 if 'expired' in error['error'] or 'invalid' in error['error'] else 403, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*'}, 'body': json.dumps(error)}
    
    user_id = payload.get('sub')  # Extract userId from JWT
    if not user_id:
        return {'statusCode': 400, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*'}, 'body': json.dumps({'error': 'Invalid token: missing user ID'})}
    
    data = json.loads(body) if body else {}
    if not data:
        return {'statusCode': 400, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*'}, 'body': json.dumps({'error': 'No data provided'})}
    
    # Add userId to order data
    data['userId'] = user_id
    
    address = data.get('address')
    if not address or not isinstance(address, str) or not address.strip():
        return {'statusCode': 400, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*'}, 'body': json.dumps({'error': 'Address is required for checkout'})}
    phone = data.get('phone')
    if not phone or not isinstance(phone, str) or not re.match(r'^\+351\d{9}$', phone):
        return {'statusCode': 400, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*'}, 'body': json.dumps({'error': 'Valid phone number is required for checkout (+351 followed by 9 digits)'})}
    payment_method = data.get('paymentMethod', 'card')
    order_id = generate_order_id()
    
    logger.info(f"Checking existing order for orderId: {order_id}")
    try:
        existing_order = get_order_by_user_and_order_id(user_id, order_id)
        logger.info(f"Existing order found: {bool(existing_order)}")
    except Exception as e:
        logger.error(f"Error getting order: {e}")
        return {'statusCode': 500, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*'}, 'body': json.dumps({'error': 'Failed to check order'})}
    
    if existing_order and 'payment' in existing_order and 'session_url' in existing_order['payment'] and payment_method == 'card':
        return {'statusCode': 200, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'Content-Type,Authorization', 'Access-Control-Allow-Methods': 'GET,PUT,POST,DELETE,OPTIONS'}, 'body': json.dumps({'checkout_url': existing_order['payment']['session_url']})}
    
    if payment_method == 'card':
        try:
            checkout_session = stripe.checkout.Session.create(
                payment_method_types=['card'],
                line_items=[{
                    'price_data': {
                        'currency': 'eur',
                        'product_data': {'name': 'Order Payment'},
                        'unit_amount': int(data['total'] * 100),
                    },
                    'quantity': 1,
                }],
                mode='payment',
                success_url=f"{frontend_url}/orders",
                cancel_url=f"{frontend_url}/orders",
                metadata={'order_id': order_id}
            )
        except Exception as e:
            return {'statusCode': 400, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*'}, 'body': json.dumps({'error': str(e)})}
        data['status'] = 'processing_payment'
        data['payment'] = {'method': 'card', 'receipt_url': None, 'status': 'not paid', 'session_url': checkout_session.url}
    else:
        data['status'] = 'ordered'
        data['payment'] = {'method': 'mbway', 'receipt_url': None, 'status': 'not paid', 'session_url': None}
    
    data['address'] = address
    data['phone'] = phone
    data['orderId'] = order_id
    
    try:
        order = create_order(data)
        logger.info(f"Order created: {order['orderId']}")
    except Exception as e:
        logger.error(f"Error creating order: {e}")
        return {'statusCode': 500, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*'}, 'body': json.dumps({'error': 'Failed to save order'})}
    
    if payment_method == 'card':
        return {'statusCode': 200, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'Content-Type,Authorization', 'Access-Control-Allow-Methods': 'GET,PUT,POST,DELETE,OPTIONS'}, 'body': json.dumps({'checkout_url': checkout_session.url})}
    else:
        return {'statusCode': 200, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'Content-Type,Authorization', 'Access-Control-Allow-Methods': 'GET,PUT,POST,DELETE,OPTIONS'}, 'body': json.dumps({})}

def webhook_handler(headers, body):
    sig_header = headers.get('stripe-signature')
    logger.info(f'Signature header: {sig_header}')
    logger.info(f'Webhook secret configured: {webhook_secret[:10]}...')
    try:
        event = stripe.Webhook.construct_event(body, sig_header, webhook_secret)
        logger.info(f'Webhook event type: {event.type}')
    except ValueError as e:
        logger.error(f'Invalid payload: {e}')
        return {'statusCode': 400, 'body': 'Invalid payload'}
    except stripe.error.SignatureVerificationError as e:
        logger.error(f'Invalid signature: {e}')
        return {'statusCode': 400, 'body': 'Invalid signature'}
    
    logger.info(f'Received webhook event: {event.type}')
    
    if event.type == 'checkout.session.completed':
        session = event.data.object
        order_id = session.metadata.get('order_id')
        if order_id:
            try:
                # Webhook doesn't have userId, so pass None to use GSI lookup
                update_order_status(None, order_id, 'preparing')
                update_order_payment(None, order_id, 'paid')
                logger.info(f'Webhook Success: Updated order {order_id} to preparing')
            except Exception as e:
                logger.error(f'Failed to update order {order_id}: {e}')
    elif event.type == 'charge.succeeded':
        charge = event.data.object
        payment_intent_id = charge.payment_intent
        try:
            sessions = stripe.checkout.Session.list(payment_intent=payment_intent_id, limit=1)
            if sessions.data:
                session = sessions.data[0]
                order_id = session.metadata.get('order_id')
                if order_id:
                    update_order_payment(None, order_id, 'paid', charge.receipt_url)
                    logger.info(f'Webhook Success: Updated receipt_url for order {order_id} from charge.succeeded')
        except Exception as e:
            logger.error(f'Failed to handle charge.succeeded: {e}')
    
    return {'statusCode': 200, 'body': ''}

def admin_update_order_status_handler(headers, body):
    """Admin endpoint to update order status"""
    payload, error = validate_token(headers, require_admin=True)
    if error:
        return {'statusCode': 401 if 'expired' in error['error'] or 'invalid' in error['error'] else 403, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*'}, 'body': json.dumps(error)}
    
    data = json.loads(body) if body else {}
    if not data or 'id' not in data or 'status' not in data:
        return {'statusCode': 400, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*'}, 'body': json.dumps({'error': 'Order id and status required'})}
    
    valid_statuses = (ORDER_STATUS_PROCESSING_PAYMENT, ORDER_STATUS_ORDERED, ORDER_STATUS_PREPARING, ORDER_STATUS_DELIVERING, ORDER_STATUS_COMPLETED, ORDER_STATUS_CANCELLED)
    if data['status'] not in valid_statuses:
        return {'statusCode': 400, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*'}, 'body': json.dumps({'error': 'Invalid status'})}
    
    try:
        # Admin can update any order (no userId filter)
        existing_order = update_order_status(None, data['id'], data['status'])
        if data['status'] == ORDER_STATUS_PREPARING and existing_order.get('payment', {}).get('method') == 'mbway':
            update_order_payment(None, data['id'], 'paid')
    except Exception as e:
        return {'statusCode': 500, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*'}, 'body': json.dumps({'error': 'Failed to update order'})}
    
    return {'statusCode': 200, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'Content-Type,Authorization', 'Access-Control-Allow-Methods': 'GET,PUT,POST,DELETE,OPTIONS'}, 'body': json.dumps(existing_order)}

def admin_access_handler(headers):
    """Admin endpoint to verify access"""
    payload, error = validate_token(headers, require_admin=True)
    if error:
        return {'statusCode': 401 if 'expired' in error['error'] or 'invalid' in error['error'] else 403, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*'}, 'body': json.dumps(error)}
    return {'statusCode': 200, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'Content-Type,Authorization', 'Access-Control-Allow-Methods': 'GET,PUT,POST,DELETE,OPTIONS'}, 'body': json.dumps({'message': 'Access granted'})}

def admin_get_all_orders_handler(headers):
    """Admin endpoint to get all orders from last 7 days"""
    payload, error = validate_token(headers, require_admin=True)
    if error:
        return {'statusCode': 401 if 'expired' in error['error'] or 'invalid' in error['error'] else 403, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*'}, 'body': json.dumps(error)}
    
    orders = get_all_orders()
    return {'statusCode': 200, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'Content-Type,Authorization', 'Access-Control-Allow-Methods': 'GET,PUT,POST,DELETE,OPTIONS'}, 'body': json.dumps(orders)}