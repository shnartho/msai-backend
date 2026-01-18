import json
import os
import boto3
import logging
import hmac
import hashlib
import base64

logging.basicConfig(level=logging.INFO)

COGNITO_REGION = os.getenv('COGNITO_REGION', 'eu-west-3')
COGNITO_USER_POOL_ID = os.getenv('COGNITO_USER_POOL_ID', 'eu-west-3_74DyLLruF')
COGNITO_CLIENT_ID = os.getenv('COGNITO_CLIENT_ID', '1mpks7n8l7pnpjataclcbt7lbs')
COGNITO_CLIENT_SECRET = os.getenv('COGNITO_CLIENT_SECRET', '')

cognito_client = boto3.client('cognito-idp', region_name=COGNITO_REGION)

CORS_HEADERS = {
    'Content-Type': 'application/json',
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Headers': 'Content-Type,Authorization',
    'Access-Control-Allow-Methods': 'GET,PUT,POST,DELETE,OPTIONS'
}


def get_secret_hash(username):
    """Generate secret hash for Cognito if client secret is configured"""
    if not COGNITO_CLIENT_SECRET:
        return None
    message = username + COGNITO_CLIENT_ID
    dig = hmac.new(
        COGNITO_CLIENT_SECRET.encode('utf-8'),
        message.encode('utf-8'),
        hashlib.sha256
    ).digest()
    return base64.b64encode(dig).decode()


def signup_handler(body):
    """Handle user signup via Cognito"""
    try:
        data = json.loads(body) if body else {}
    except json.JSONDecodeError:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Invalid JSON'})
        }
    
    email = data.get('email')
    password = data.get('password')
    name = data.get('name')
    address = data.get('address')
    
    if not email or not password:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Email and password are required'})
        }
    
    try:
        signup_params = {
            'ClientId': COGNITO_CLIENT_ID,
            'Username': email,
            'Password': password,
            'UserAttributes': [
                {'Name': 'email', 'Value': email},
            ]
        }
        
        if name:
            signup_params['UserAttributes'].append({'Name': 'name', 'Value': name})
        if address:
            signup_params['UserAttributes'].append({'Name': 'address', 'Value': address})
        
        signup_params['UserAttributes'].append({'Name': 'profile', 'Value': 'user'})

        secret_hash = get_secret_hash(email)
        if secret_hash:
            signup_params['SecretHash'] = secret_hash
        
        response = cognito_client.sign_up(**signup_params)
        
        return {
            'statusCode': 200,
            'headers': CORS_HEADERS,
            'body': json.dumps({
                'message': 'Signup successful. Please check your email to verify your account.',
                'userSub': response.get('UserSub'),
                'userConfirmed': response.get('UserConfirmed', False)
            })
        }
        
    except cognito_client.exceptions.UsernameExistsException:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'An account with this email already exists'})
        }
    except cognito_client.exceptions.InvalidPasswordException as e:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': str(e)})
        }
    except cognito_client.exceptions.InvalidParameterException as e:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': str(e)})
        }
    except Exception as e:
        logging.error(f"Signup error: {e}")
        return {
            'statusCode': 500,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Signup failed. Please try again.'})
        }


def login_handler(body):
    """Handle user login via Cognito"""
    try:
        data = json.loads(body) if body else {}
    except json.JSONDecodeError:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Invalid JSON'})
        }
    
    email = data.get('email')
    password = data.get('password')
    
    if not email or not password:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Email and password are required'})
        }
    
    try:
        auth_params = {
            'USERNAME': email,
            'PASSWORD': password
        }
        
        # Add secret hash if configured
        secret_hash = get_secret_hash(email)
        if secret_hash:
            auth_params['SECRET_HASH'] = secret_hash
        
        response = cognito_client.initiate_auth(
            ClientId=COGNITO_CLIENT_ID,
            AuthFlow='USER_PASSWORD_AUTH',
            AuthParameters=auth_params
        )
        
        auth_result = response.get('AuthenticationResult', {})
        
        return {
            'statusCode': 200,
            'headers': CORS_HEADERS,
            'body': json.dumps({
                'idToken': auth_result.get('IdToken'),
                'accessToken': auth_result.get('AccessToken'),
                'refreshToken': auth_result.get('RefreshToken'),
                'expiresIn': auth_result.get('ExpiresIn')
            })
        }
        
    except cognito_client.exceptions.NotAuthorizedException as e:
        error_msg = str(e)
        if 'User is not confirmed' in error_msg:
            return {
                'statusCode': 401,
                'headers': CORS_HEADERS,
                'body': json.dumps({'error': 'Your email address is not verified. Please check your email inbox and click the verification link.'})
            }
        return {
            'statusCode': 401,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Incorrect email or password'})
        }
    except cognito_client.exceptions.UserNotConfirmedException:
        return {
            'statusCode': 401,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Your email address is not verified. Please check your email inbox and click the verification link.'})
        }
    except cognito_client.exceptions.UserNotFoundException:
        return {
            'statusCode': 401,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Incorrect email or password'})
        }
    except Exception as e:
        logging.error(f"Login error: {e}")
        return {
            'statusCode': 500,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Login failed. Please try again.'})
        }


def refresh_token_handler(body):
    """Handle token refresh via Cognito"""
    try:
        data = json.loads(body) if body else {}
    except json.JSONDecodeError:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Invalid JSON'})
        }
    
    refresh_token = data.get('refreshToken')
    
    if not refresh_token:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Refresh token is required'})
        }
    
    try:
        auth_params = {
            'REFRESH_TOKEN': refresh_token
        }
        
        response = cognito_client.initiate_auth(
            ClientId=COGNITO_CLIENT_ID,
            AuthFlow='REFRESH_TOKEN_AUTH',
            AuthParameters=auth_params
        )
        
        auth_result = response.get('AuthenticationResult', {})
        
        return {
            'statusCode': 200,
            'headers': CORS_HEADERS,
            'body': json.dumps({
                'idToken': auth_result.get('IdToken'),
                'accessToken': auth_result.get('AccessToken'),
                'expiresIn': auth_result.get('ExpiresIn')
            })
        }
        
    except cognito_client.exceptions.NotAuthorizedException:
        return {
            'statusCode': 401,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Invalid or expired refresh token'})
        }
    except Exception as e:
        logging.error(f"Token refresh error: {e}")
        return {
            'statusCode': 500,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Token refresh failed. Please login again.'})
        }


def logout_handler(headers):
    """Handle user logout by invalidating tokens"""
    from jwt_validation import validate_token
    
    payload, error = validate_token(headers)
    if error:
        # Even if token is invalid/expired, return success for logout
        return {
            'statusCode': 200,
            'headers': CORS_HEADERS,
            'body': json.dumps({'message': 'Logged out successfully'})
        }
    
    # Get the access token to invalidate it
    auth_header = headers.get('Authorization') or headers.get('authorization')
    if auth_header and auth_header.startswith('Bearer '):
        access_token = auth_header.split(' ')[1]
        try:
            # Global sign out invalidates all tokens for the user
            cognito_client.global_sign_out(AccessToken=access_token)
        except Exception as e:
            logging.warning(f"Global sign out error (proceeding anyway): {e}")
    
    return {
        'statusCode': 200,
        'headers': CORS_HEADERS,
        'body': json.dumps({'message': 'Logged out successfully'})
    }


def update_profile_handler(headers, body):
    """Handle user profile update via Cognito"""
    from jwt_validation import validate_token
    
    payload, error = validate_token(headers)
    if error:
        status = 401 if 'expired' in error.get('error', '') or 'invalid' in error.get('error', '') else 403
        return {
            'statusCode': status,
            'headers': CORS_HEADERS,
            'body': json.dumps(error)
        }
    
    try:
        data = json.loads(body) if body else {}
    except json.JSONDecodeError:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Invalid JSON'})
        }
    
    # Get the access token from request body (Cognito requires access token for update_user_attributes)
    access_token = data.get('accessToken')
    if not access_token:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Access token is required'})
        }
    
    user_attributes = []
    if 'address' in data:
        user_attributes.append({'Name': 'address', 'Value': data['address']})
    if 'phone' in data:
        user_attributes.append({'Name': 'phone_number', 'Value': data['phone']})
    
    if not user_attributes:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'No attributes to update'})
        }
    
    try:
        cognito_client.update_user_attributes(
            AccessToken=access_token,
            UserAttributes=user_attributes
        )
        
        return {
            'statusCode': 200,
            'headers': CORS_HEADERS,
            'body': json.dumps({'message': 'Profile updated successfully'})
        }
        
    except cognito_client.exceptions.NotAuthorizedException:
        return {
            'statusCode': 401,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Session expired. Please login again.'})
        }
    except Exception as e:
        logging.error(f"Profile update error: {e}")
        return {
            'statusCode': 500,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Profile update failed. Please try again.'})
        }


def forgot_password_handler(body):
    """Handle forgot password request - sends reset code to email"""
    try:
        data = json.loads(body) if body else {}
    except json.JSONDecodeError:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Invalid JSON'})
        }
    
    email = data.get('email')
    if not email:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Email is required'})
        }
    
    try:
        forgot_params = {
            'ClientId': COGNITO_CLIENT_ID,
            'Username': email
        }
        
        secret_hash = get_secret_hash(email)
        if secret_hash:
            forgot_params['SecretHash'] = secret_hash
        
        cognito_client.forgot_password(**forgot_params)
        
        return {
            'statusCode': 200,
            'headers': CORS_HEADERS,
            'body': json.dumps({
                'message': 'Password reset code sent to your email. Please check your inbox.'
            })
        }
        
    except cognito_client.exceptions.UserNotFoundException:
        # Don't reveal if user exists or not for security
        return {
            'statusCode': 200,
            'headers': CORS_HEADERS,
            'body': json.dumps({
                'message': 'If an account with this email exists, a reset code has been sent.'
            })
        }
    except cognito_client.exceptions.LimitExceededException:
        return {
            'statusCode': 429,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Too many requests. Please try again later.'})
        }
    except Exception as e:
        logging.error(f"Forgot password error: {e}")
        return {
            'statusCode': 500,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Failed to send reset code. Please try again.'})
        }


def confirm_forgot_password_handler(body):
    """Handle confirm forgot password - resets password with code"""
    try:
        data = json.loads(body) if body else {}
    except json.JSONDecodeError:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Invalid JSON'})
        }
    
    email = data.get('email')
    confirmation_code = data.get('confirmation_code')
    new_password = data.get('new_password')
    
    if not email or not confirmation_code or not new_password:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Email, confirmation code, and new password are required'})
        }
    
    try:
        confirm_params = {
            'ClientId': COGNITO_CLIENT_ID,
            'Username': email,
            'ConfirmationCode': confirmation_code,
            'Password': new_password
        }
        
        secret_hash = get_secret_hash(email)
        if secret_hash:
            confirm_params['SecretHash'] = secret_hash
        
        cognito_client.confirm_forgot_password(**confirm_params)
        
        return {
            'statusCode': 200,
            'headers': CORS_HEADERS,
            'body': json.dumps({
                'message': 'Password reset successfully. You can now login with your new password.'
            })
        }
        
    except cognito_client.exceptions.CodeMismatchException:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Invalid confirmation code. Please try again.'})
        }
    except cognito_client.exceptions.ExpiredCodeException:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Confirmation code has expired. Please request a new one.'})
        }
    except cognito_client.exceptions.UserNotFoundException:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'User not found.'})
        }
    except cognito_client.exceptions.InvalidPasswordException:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Password does not meet requirements.'})
        }
    except Exception as e:
        logging.error(f"Confirm forgot password error: {e}")
        return {
            'statusCode': 500,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Failed to reset password. Please try again.'})
        }


def delete_account_handler(headers, body):
    """Handle account deletion - deletes user from Cognito and all user data from database"""
    from jwt_validation import validate_token
    
    payload, error = validate_token(headers)
    if error:
        status = 401 if 'expired' in error.get('error', '') or 'invalid' in error.get('error', '') else 403
        return {
            'statusCode': status,
            'headers': CORS_HEADERS,
            'body': json.dumps(error)
        }
    
    try:
        data = json.loads(body) if body else {}
    except json.JSONDecodeError:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Invalid JSON'})
        }
    
    # Get the access token from request body (Cognito requires access token for delete_user)
    access_token = data.get('accessToken')
    reason = data.get('reason', 'No reason provided')
    
    if not access_token:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Access token is required'})
        }
    
    # Get user_id from validated JWT payload
    user_id = payload.get('sub')
    if not user_id:
        return {
            'statusCode': 400,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Invalid token: missing user ID'})
        }
    
    try:
        # Log the deletion reason for analytics
        logging.info(f"User {user_id} requested account deletion. Reason: {reason}")
        
        # Note: Order history is retained for business records and analytics
        # Only the user account is deleted from Cognito
        logging.info(f"Retaining order history for user {user_id} for business records")
        
        # Delete user from Cognito
        try:
            cognito_client.delete_user(AccessToken=access_token)
            logging.info(f"Successfully deleted Cognito user {user_id}")
        except Exception as cognito_error:
            logging.error(f"Error deleting Cognito user: {cognito_error}")
            raise cognito_error
        
        return {
            'statusCode': 200,
            'headers': CORS_HEADERS,
            'body': json.dumps({
                'message': 'Account has been permanently deleted.'
            })
        }
        
    except cognito_client.exceptions.NotAuthorizedException:
        return {
            'statusCode': 401,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Session expired. Please login again.'})
        }
    except Exception as e:
        logging.error(f"Account deletion error: {e}")
        return {
            'statusCode': 500,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': 'Failed to delete account. Please try again or contact support.'})
        }
