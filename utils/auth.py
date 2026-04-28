import hashlib
import secrets
import jwt
from datetime import datetime, timedelta
from functools import wraps
from flask import request, jsonify, g
from typing import Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)

SECRET_KEY = 'price-comparison-jwt-secret-key-2024'
ALGORITHM = 'HS256'
ACCESS_TOKEN_EXPIRE_HOURS = 24
REFRESH_TOKEN_EXPIRE_DAYS = 7

def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    password_hash = hashlib.pbkdf2_hmac(
        'sha256',
        password.encode('utf-8'),
        salt.encode('utf-8'),
        100000
    ).hex()
    return f"{salt}:{password_hash}"

def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, password_hash = stored_hash.split(':')
        computed_hash = hashlib.pbkdf2_hmac(
            'sha256',
            password.encode('utf-8'),
            salt.encode('utf-8'),
            100000
        ).hex()
        return secrets.compare_digest(password_hash, computed_hash)
    except Exception as e:
        logger.error(f'Password verification error: {str(e)}')
        return False

def create_access_token(user_id: str, extra_data: Dict = None) -> str:
    now = datetime.utcnow()
    expire = now + timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS)
    
    payload = {
        'user_id': user_id,
        'iat': now,
        'exp': expire,
        'type': 'access'
    }
    
    if extra_data:
        payload.update(extra_data)
    
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

def create_refresh_token(user_id: str) -> str:
    now = datetime.utcnow()
    expire = now + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    
    payload = {
        'user_id': user_id,
        'iat': now,
        'exp': expire,
        'type': 'refresh'
    }
    
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

def decode_token(token: str) -> Optional[Dict[str, Any]]:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        logger.warning('Token has expired')
        return None
    except jwt.InvalidTokenError as e:
        logger.warning(f'Invalid token: {str(e)}')
        return None

def get_current_user() -> Optional[Dict]:
    auth_header = request.headers.get('Authorization')
    
    if not auth_header:
        return None
    
    try:
        token_type, token = auth_header.split(' ')
        if token_type.lower() != 'bearer':
            return None
    except ValueError:
        return None
    
    payload = decode_token(token)
    
    if not payload or payload.get('type') != 'access':
        return None
    
    return payload

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user = get_current_user()
        
        if not user:
            return jsonify({
                'success': False,
                'error': '未登录或登录已过期'
            }), 401
        
        g.user = user
        return f(*args, **kwargs)
    
    return decorated_function

def optional_login(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user = get_current_user()
        g.user = user
        return f(*args, **kwargs)
    
    return decorated_function
