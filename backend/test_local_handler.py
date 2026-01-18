from flask import Flask, jsonify, make_response, request
import json
import os
from dotenv import load_dotenv
import logging
from functools import wraps
from repository import *
from api import *
from auth import signup_handler, login_handler, logout_handler, refresh_token_handler, update_profile_handler, forgot_password_handler, confirm_forgot_password_handler, delete_account_handler
from jwt_validation import validate_token

app = Flask(__name__)

logging.info("Flask app initialized")

def token_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        payload, error = validate_token(dict(request.headers))
        if error:
            status_code = 401 if 'expired' in error['error'] or 'invalid' in error['error'] else 403
            return jsonify(error), status_code
        return f(*args, **kwargs)
    return decorated_function

@app.after_request
def after_request(response):
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
    response.headers.add('Access-Control-Allow-Methods', 'GET,PUT,POST,DELETE,OPTIONS')
    return response

@app.route('/', methods=['GET'])
def hello_world():
    return jsonify({'message': 'Ok!'})


@app.route('/checkout', methods=['POST'])
@token_required
def checkout():
    result = checkout_handler(dict(request.headers), request.get_data(as_text=True))
    return make_response(jsonify(json.loads(result['body'])), result['statusCode'])

@app.route('/webhook', methods=['POST'])
def webhook():
    result = webhook_handler(dict(request.headers), request.get_data(as_text=True))
    if result['statusCode'] == 200:
        return '', 200
    return result['body'], result['statusCode']

@app.route('/admin/orders', methods=['GET'])
@token_required
def admin_get_all_orders():
    result = admin_get_all_orders_handler(dict(request.headers))
    return make_response(jsonify(json.loads(result['body'])), result['statusCode'])

@app.route('/admin/orders', methods=['POST'])
@token_required
def admin_update_order_status():
    result = admin_update_order_status_handler(dict(request.headers), request.get_data(as_text=True))
    return make_response(jsonify(json.loads(result['body'])), result['statusCode'])

@app.route('/admin', methods=['GET'])
@token_required
def admin_access():
    result = admin_access_handler(dict(request.headers))
    return make_response(jsonify(json.loads(result['body'])), result['statusCode'])

# Auth endpoints (no token required for signup/login)
@app.route('/signup', methods=['POST'])
def signup():
    result = signup_handler(request.get_data(as_text=True))
    return make_response(jsonify(json.loads(result['body'])), result['statusCode'])

@app.route('/login', methods=['POST'])
def login():
    result = login_handler(request.get_data(as_text=True))
    return make_response(jsonify(json.loads(result['body'])), result['statusCode'])

@app.route('/logout', methods=['POST'])
def logout():
    result = logout_handler(dict(request.headers))
    return make_response(jsonify(json.loads(result['body'])), result['statusCode'])

@app.route('/refresh-token', methods=['POST'])
def refresh_token():
    result = refresh_token_handler(request.get_data(as_text=True))
    return make_response(jsonify(json.loads(result['body'])), result['statusCode'])

@app.route('/update-profile', methods=['POST'])
@token_required
def update_profile():
    result = update_profile_handler(dict(request.headers), request.get_data(as_text=True))
    return make_response(jsonify(json.loads(result['body'])), result['statusCode'])

@app.route('/forgot-password', methods=['POST'])
def forgot_password():
    result = forgot_password_handler(request.get_data(as_text=True))
    return make_response(jsonify(json.loads(result['body'])), result['statusCode'])

@app.route('/confirm-forgot-password', methods=['POST'])
def confirm_forgot_password():
    result = confirm_forgot_password_handler(request.get_data(as_text=True))
    return make_response(jsonify(json.loads(result['body'])), result['statusCode'])

@app.route('/delete-account', methods=['POST'])
@token_required
def delete_account():
    result = delete_account_handler(dict(request.headers), request.get_data(as_text=True))
    return make_response(jsonify(json.loads(result['body'])), result['statusCode'])

if __name__ == '__main__':
    is_local = os.path.exists('.env.local')
    if is_local:
        load_dotenv('.env.local')
        app.run(host='0.0.0.0', debug=True, port=5000)