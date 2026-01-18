import os
import logging
from jose import jwt
import requests

logging.basicConfig(level=logging.INFO)

COGNITO_REGION = os.getenv('COGNITO_REGION', 'eu-west-3')
COGNITO_USER_POOL_ID = os.getenv('COGNITO_USER_POOL_ID', 'eu-west-3_74DyLLruF')
JWKS_URL = f'https://cognito-idp.{COGNITO_REGION}.amazonaws.com/{COGNITO_USER_POOL_ID}/.well-known/jwks.json'

_jwks_cache = None

def get_jwks():
    global _jwks_cache
    if _jwks_cache is None:
        response = requests.get(JWKS_URL)
        _jwks_cache = response.json()
    return _jwks_cache

def validate_token(headers, require_admin=False):
    """
    Validate JWT token from headers
    
    Args:
        headers: Request headers containing Authorization token
        require_admin: If True, only allow admin users
    
    Returns:
        Tuple of (payload, error) where error is None on success
    """
    auth_header = headers.get('Authorization') or headers.get('authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return None, {'error': 'Missing or invalid token'}
    
    token = auth_header.split(' ')[1]
    
    try:
        logging.info("Starting token validation")
        jwks = get_jwks()
        unverified_header = jwt.get_unverified_header(token)
        rsa_key = {}
        
        for key in jwks['keys']:
            if key['kid'] == unverified_header['kid']:
                rsa_key = {
                    'kty': key['kty'],
                    'kid': key['kid'],
                    'use': key['use'],
                    'n': key['n'],
                    'e': key['e']
                }
                break
        
        if not rsa_key:
            return None, {'error': 'Invalid token'}
        
        payload = jwt.decode(
            token,
            rsa_key,
            algorithms=['RS256'],
            audience='',
            issuer=f'https://cognito-idp.{COGNITO_REGION}.amazonaws.com/{COGNITO_USER_POOL_ID}'
        )
        logging.info("Token decoded successfully")
        
        # Check role-based access if required
        profile = payload.get('profile')
        email = payload.get('email')
        
        if require_admin:
            if profile != 'admin' or email != 'shnartho+metasurfai@gmail.com':
                return None, {'error': 'Unauthorized: Admin access required'}
        
        logging.info("Token validation completed")
        return payload, None
        
    except jwt.ExpiredSignatureError:
        return None, {'error': 'Token expired'}
    except jwt.JWTError:
        return None, {'error': 'Invalid token'}
    except Exception as e:
        logging.error(f"Token validation error: {e}")
        return None, {'error': 'Invalid token'}
