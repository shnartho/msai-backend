from api import *
from auth import signup_handler, login_handler, logout_handler, refresh_token_handler, update_profile_handler, forgot_password_handler, confirm_forgot_password_handler, delete_account_handler
import logging

logger = logging.getLogger()

def lambda_handler(event, context):
    path = event.get('path', '/')
    method = event.get('httpMethod', 'GET')
    headers = {k.lower(): v for k, v in event.get('headers', {}).items()}
    body = event.get('body', '')

    if method == 'OPTIONS':
        return {'statusCode': 200, 'headers': {'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'Content-Type,Authorization', 'Access-Control-Allow-Methods': 'GET,PUT,POST,DELETE,OPTIONS'}, 'body': ''}

    if path == '/' and method == 'GET':
        logger.info(f"Request received for {path} {method}")
        return {'statusCode': 200, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'Content-Type,Authorization', 'Access-Control-Allow-Methods': 'GET,PUT,POST,DELETE,OPTIONS'}, 'body': json.dumps({'message': 'Ok!'})}

    elif path == '/signup' and method == 'POST':
        logger.info(f"Request received for {path} {method}")
        return signup_handler(body)

    elif path == '/login' and method == 'POST':
        logger.info(f"Request received for {path} {method}")
        return login_handler(body)

    elif path == '/logout' and method == 'POST':
        logger.info(f"Request received for {path} {method}")
        return logout_handler(headers)

    elif path == '/refresh-token' and method == 'POST':
        logger.info(f"Request received for {path} {method}")
        return refresh_token_handler(body)

    elif path == '/update-profile' and method == 'POST':
        logger.info(f"Request received for {path} {method}")
        return update_profile_handler(headers, body)

    elif path == '/checkout' and method == 'POST':
        logger.info(f"Request received for {path} {method}")
        return checkout_handler(headers, body)

    elif path == '/webhook' and method == 'POST':
        logger.info(f"Request received for {path} {method}")
        return webhook_handler(headers, body)

    elif path == '/admin/orders' and method == 'GET':
        logger.info(f"Request received for {path} {method}")
        return admin_get_all_orders_handler(headers)

    elif path == '/admin/orders' and method == 'POST':
        logger.info(f"Request received for {path} {method}")
        return admin_update_order_status_handler(headers, body)

    elif path == '/admin' and method == 'GET':
        logger.info(f"Request received for {path} {method}")
        return admin_access_handler(headers)

    elif path == '/forgot-password' and method == 'POST':
        logger.info(f"Request received for {path} {method}")
        return forgot_password_handler(body)

    elif path == '/confirm-forgot-password' and method == 'POST':
        logger.info(f"Request received for {path} {method}")
        return confirm_forgot_password_handler(body)

    elif path == '/delete-account' and method == 'POST':
        logger.info(f"Request received for {path} {method}")
        return delete_account_handler(headers, body)

    else:
        return {'statusCode': 404, 'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'Content-Type,Authorization', 'Access-Control-Allow-Methods': 'GET,PUT,POST,DELETE,OPTIONS'}, 'body': json.dumps({'error': 'Not found'})}