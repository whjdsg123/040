from flask import Blueprint, request, jsonify, current_app, g
import logging
import threading
import json
import csv
import io
from datetime import datetime, timedelta
from bson import ObjectId
from typing import List, Dict, Optional
import subprocess
import os
import sys
import re

from app import get_db
from utils.product_matcher import ProductMatcher
from utils.auth import (
    hash_password, verify_password, 
    create_access_token, create_refresh_token, 
    decode_token, login_required, optional_login, get_current_user
)
from config import Config

logger = logging.getLogger(__name__)
api_bp = Blueprint('api', __name__)

crawl_tasks = {}
crawl_lock = threading.Lock()

class JSONEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, ObjectId):
            return str(obj)
        if isinstance(obj, datetime):
            return obj.isoformat()
        return super().default(obj)

def json_response(data, status=200):
    return current_app.response_class(
        json.dumps(data, cls=JSONEncoder, ensure_ascii=False),
        status=status,
        mimetype='application/json'
    )

def get_current_user_id() -> Optional[str]:
    user = g.get('user')
    if user:
        return user.get('user_id')
    return None

def save_task_to_db(task_id: str, task_data: Dict):
    db = get_db()
    try:
        task_data['_id'] = task_id
        db['crawl_tasks'].update_one(
            {'_id': task_id},
            {'$set': task_data},
            upsert=True
        )
    except Exception as e:
        logger.error(f'Error saving task to DB: {str(e)}')

def get_task_from_db(task_id: str) -> Optional[Dict]:
    db = get_db()
    try:
        task = db['crawl_tasks'].find_one({'_id': task_id})
        return task
    except Exception as e:
        logger.error(f'Error getting task from DB: {str(e)}')
        return None

@api_bp.route('/auth/register', methods=['POST'])
def register():
    db = get_db()
    data = request.get_json()
    
    if not data:
        return json_response({
            'success': False,
            'error': '请求数据无效'
        }, 400)
    
    username = data.get('username', '').strip()
    email = data.get('email', '').strip()
    password = data.get('password', '')
    
    if not username or not password:
        return json_response({
            'success': False,
            'error': '用户名和密码不能为空'
        }, 400)
    
    if len(username) < 3:
        return json_response({
            'success': False,
            'error': '用户名至少需要3个字符'
        }, 400)
    
    if len(password) < 6:
        return json_response({
            'success': False,
            'error': '密码至少需要6个字符'
        }, 400)
    
    if email and not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email):
        return json_response({
            'success': False,
            'error': '邮箱格式无效'
        }, 400)
    
    try:
        existing_user = db['users'].find_one({
            '$or': [
                {'username': username},
                {'email': email} if email else None
            ]
        })
        
        if existing_user:
            if existing_user.get('username') == username:
                return json_response({
                    'success': False,
                    'error': '用户名已存在'
                }, 400)
            else:
                return json_response({
                    'success': False,
                    'error': '邮箱已被注册'
                }, 400)
        
        user_data = {
            'username': username,
            'email': email if email else None,
            'password_hash': hash_password(password),
            'created_at': datetime.now(),
            'updated_at': datetime.now(),
            'last_login': None,
            'is_active': True
        }
        
        result = db['users'].insert_one(user_data)
        user_id = str(result.inserted_id)
        
        access_token = create_access_token(user_id, {'username': username})
        refresh_token = create_refresh_token(user_id)
        
        return json_response({
            'success': True,
            'data': {
                'user_id': user_id,
                'username': username,
                'email': email,
                'access_token': access_token,
                'refresh_token': refresh_token
            }
        })
        
    except Exception as e:
        logger.error(f'Registration error: {str(e)}')
        return json_response({
            'success': False,
            'error': '注册失败，请稍后重试'
        }, 500)

@api_bp.route('/auth/login', methods=['POST'])
def login():
    db = get_db()
    data = request.get_json()
    
    if not data:
        return json_response({
            'success': False,
            'error': '请求数据无效'
        }, 400)
    
    username = data.get('username', '').strip()
    password = data.get('password', '')
    
    if not username or not password:
        return json_response({
            'success': False,
            'error': '用户名和密码不能为空'
        }, 400)
    
    try:
        user = db['users'].find_one({
            '$or': [
                {'username': username},
                {'email': username}
            ]
        })
        
        if not user or not verify_password(password, user.get('password_hash', '')):
            return json_response({
                'success': False,
                'error': '用户名或密码错误'
            }, 401)
        
        user_id = str(user['_id'])
        
        db['users'].update_one(
            {'_id': user['_id']},
            {'$set': {'last_login': datetime.now()}}
        )
        
        access_token = create_access_token(user_id, {'username': user.get('username')})
        refresh_token = create_refresh_token(user_id)
        
        return json_response({
            'success': True,
            'data': {
                'user_id': user_id,
                'username': user.get('username'),
                'email': user.get('email'),
                'access_token': access_token,
                'refresh_token': refresh_token
            }
        })
        
    except Exception as e:
        logger.error(f'Login error: {str(e)}')
        return json_response({
            'success': False,
            'error': '登录失败，请稍后重试'
        }, 500)

@api_bp.route('/auth/refresh', methods=['POST'])
def refresh_token():
    data = request.get_json()
    
    if not data or 'refresh_token' not in data:
        return json_response({
            'success': False,
            'error': '刷新令牌无效'
        }, 400)
    
    refresh_token = data.get('refresh_token')
    payload = decode_token(refresh_token)
    
    if not payload or payload.get('type') != 'refresh':
        return json_response({
            'success': False,
            'error': '无效的刷新令牌'
        }, 401)
    
    user_id = payload.get('user_id')
    access_token = create_access_token(user_id)
    
    return json_response({
        'success': True,
        'data': {
            'access_token': access_token
        }
    })

@api_bp.route('/auth/me', methods=['GET'])
@login_required
def get_current_user_info():
    db = get_db()
    user_id = get_current_user_id()
    
    try:
        user = db['users'].find_one({'_id': ObjectId(user_id)})
        
        if not user:
            return json_response({
                'success': False,
                'error': '用户不存在'
            }, 404)
        
        return json_response({
            'success': True,
            'data': {
                'user_id': str(user['_id']),
                'username': user.get('username'),
                'email': user.get('email'),
                'created_at': user.get('created_at'),
                'last_login': user.get('last_login')
            }
        })
        
    except Exception as e:
        logger.error(f'Get user info error: {str(e)}')
        return json_response({
            'success': False,
            'error': '获取用户信息失败'
        }, 500)

@api_bp.route('/auth/logout', methods=['POST'])
@login_required
def logout():
    return json_response({
        'success': True,
        'message': '登出成功'
    })

@api_bp.route('/search', methods=['POST'])
def search_products():
    data = request.get_json()
    
    if not data or 'keyword' not in data:
        return json_response({
            'success': False,
            'error': 'Keyword is required'
        }, 400)
    
    keyword = data.get('keyword', '').strip()
    platforms = data.get('platforms', ['jd', 'tmall'])
    page_limit = data.get('page_limit', 2)
    user_id = get_current_user_id()
    
    if not keyword:
        return json_response({
            'success': False,
            'error': 'Keyword cannot be empty'
        }, 400)
    
    task_id = f"crawl_{datetime.now().strftime('%Y%m%d%H%M%S')}_{ObjectId()}"
    
    task_data = {
        '_id': task_id,
        'status': 'pending',
        'keyword': keyword,
        'platforms': platforms,
        'page_limit': page_limit,
        'user_id': user_id,
        'created_at': datetime.now(),
        'message': 'Task is being initialized...'
    }
    
    save_task_to_db(task_id, task_data)
    
    with crawl_lock:
        crawl_tasks[task_id] = task_data
    
    thread = threading.Thread(
        target=run_crawl_task,
        args=(task_id, keyword, platforms, page_limit),
        daemon=True
    )
    thread.start()
    
    return json_response({
        'success': True,
        'task_id': task_id,
        'message': 'Crawl task started'
    })

def run_crawl_task(task_id: str, keyword: str, platforms: List[str], page_limit: int):
    try:
        task_data = {
            'status': 'running',
            'message': 'Starting crawlers...',
            'updated_at': datetime.now()
        }
        
        with crawl_lock:
            if task_id in crawl_tasks:
                crawl_tasks[task_id].update(task_data)
        
        save_task_to_db(task_id, task_data)
        
        for platform in platforms:
            if platform not in ['jd', 'tmall']:
                continue
            
            task_data['message'] = f'Crawling {platform.upper()} platform...'
            task_data['updated_at'] = datetime.now()
            
            with crawl_lock:
                if task_id in crawl_tasks:
                    crawl_tasks[task_id].update(task_data)
            
            save_task_to_db(task_id, task_data)
            
            script_path = os.path.join(os.path.dirname(__file__), '..', 'run_spider.py')
            
            if not os.path.exists(script_path):
                script_path = os.path.join(os.path.dirname(__file__), '..', 'spider_runner.py')
            
            if os.path.exists(script_path):
                try:
                    result = subprocess.run(
                        [sys.executable, script_path, platform, keyword, str(page_limit)],
                        capture_output=True,
                        text=True,
                        timeout=300
                    )
                    
                    if result.returncode != 0:
                        logger.error(f'Spider error for {platform}: {result.stderr}')
                        
                except subprocess.TimeoutExpired:
                    logger.error(f'Spider timeout for {platform}')
                except Exception as e:
                    logger.error(f'Error running spider for {platform}: {str(e)}')
            else:
                logger.warning(f'Spider runner script not found: {script_path}')
        
        final_task_data = {
            'status': 'completed',
            'message': 'Crawl completed',
            'completed_at': datetime.now(),
            'updated_at': datetime.now()
        }
        
        with crawl_lock:
            if task_id in crawl_tasks:
                crawl_tasks[task_id].update(final_task_data)
        
        save_task_to_db(task_id, final_task_data)
            
    except Exception as e:
        logger.error(f'Crawl task error: {str(e)}')
        
        fail_task_data = {
            'status': 'failed',
            'message': f'Error: {str(e)}',
            'updated_at': datetime.now()
        }
        
        with crawl_lock:
            if task_id in crawl_tasks:
                crawl_tasks[task_id].update(fail_task_data)
        
        save_task_to_db(task_id, fail_task_data)

@api_bp.route('/tasks/<task_id>', methods=['GET'])
def get_task_status(task_id: str):
    task = None
    
    with crawl_lock:
        task = crawl_tasks.get(task_id)
    
    if not task:
        task = get_task_from_db(task_id)
    
    if not task:
        return json_response({
            'success': False,
            'error': 'Task not found'
        }, 404)
    
    return json_response({
        'success': True,
        'task': task
    })

@api_bp.route('/tasks', methods=['GET'])
@login_required
def get_user_tasks():
    db = get_db()
    user_id = get_current_user_id()
    
    try:
        cursor = db['crawl_tasks'].find({'user_id': user_id}).sort('created_at', -1).limit(50)
        tasks = list(cursor)
        
        return json_response({
            'success': True,
            'data': tasks
        })
    except Exception as e:
        logger.error(f'Error getting user tasks: {str(e)}')
        return json_response({
            'success': False,
            'error': str(e)
        }, 500)

@api_bp.route('/products', methods=['GET'])
def get_products():
    db = get_db()
    
    keyword = request.args.get('keyword', '').strip()
    platform = request.args.get('platform', '').strip()
    page = int(request.args.get('page', 1))
    limit = int(request.args.get('limit', 20))
    sort_by = request.args.get('sort_by', 'created_at')
    sort_order = request.args.get('sort_order', 'desc')
    
    query = {}
    
    if keyword:
        query['$or'] = [
            {'search_keyword': {'$regex': keyword, '$options': 'i'}},
            {'title': {'$regex': keyword, '$options': 'i'}}
        ]
    
    if platform:
        query['platform'] = platform
    
    sort_direction = -1 if sort_order == 'desc' else 1
    
    try:
        cursor = db['products'].find(query)
        cursor = cursor.sort(sort_by, sort_direction)
        
        total = db['products'].count_documents(query)
        
        cursor = cursor.skip((page - 1) * limit).limit(limit)
        
        products = list(cursor)
        
        return json_response({
            'success': True,
            'data': {
                'products': products,
                'total': total,
                'page': page,
                'limit': limit,
                'total_pages': (total + limit - 1) // limit
            }
        })
    except Exception as e:
        logger.error(f'Error getting products: {str(e)}')
        return json_response({
            'success': False,
            'error': str(e)
        }, 500)

@api_bp.route('/products/<product_id>', methods=['GET'])
def get_product(product_id: str):
    db = get_db()
    
    try:
        if ObjectId.is_valid(product_id):
            product = db['products'].find_one({'_id': ObjectId(product_id)})
        else:
            product = db['products'].find_one({'product_id': product_id})
        
        if not product:
            return json_response({
                'success': False,
                'error': 'Product not found'
            }, 404)
        
        return json_response({
            'success': True,
            'data': product
        })
    except Exception as e:
        logger.error(f'Error getting product: {str(e)}')
        return json_response({
            'success': False,
            'error': str(e)
        }, 500)

@api_bp.route('/products/match', methods=['POST'])
def match_products():
    data = request.get_json()
    
    if not data:
        return json_response({
            'success': False,
            'error': 'Request data is required'
        }, 400)
    
    products = data.get('products', [])
    threshold = data.get('threshold', Config.MATCH_THRESHOLD)
    
    if not products:
        keyword = data.get('keyword', '').strip()
        if keyword:
            db = get_db()
            cursor = db['products'].find({
                '$or': [
                    {'search_keyword': {'$regex': keyword, '$options': 'i'}},
                    {'title': {'$regex': keyword, '$options': 'i'}}
                ]
            })
            products = list(cursor)
        else:
            return json_response({
                'success': False,
                'error': 'Products list or keyword is required'
            }, 400)
    
    try:
        matcher = ProductMatcher(threshold=threshold)
        matched = matcher.match_products(products)
        
        result = []
        for group in matched:
            result.append({
                'match_key': group.match_key,
                'brand': group.brand,
                'model': group.model,
                'avg_price': group.avg_price,
                'min_price': group.min_price,
                'max_price': group.max_price,
                'match_score': group.match_score,
                'products': group.products,
                'platforms': list(set([p.get('platform') for p in group.products]))
            })
        
        return json_response({
            'success': True,
            'data': {
                'matched_groups': result,
                'total_products': len(products),
                'total_groups': len(result)
            }
        })
    except Exception as e:
        logger.error(f'Error matching products: {str(e)}')
        return json_response({
            'success': False,
            'error': str(e)
        }, 500)

@api_bp.route('/price-history/<product_id>', methods=['GET'])
def get_price_history(product_id: str):
    db = get_db()
    
    days = int(request.args.get('days', 30))
    
    try:
        query = {'product_id': product_id}
        
        if days > 0:
            start_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
            query['price_date'] = {'$gte': start_date}
        
        cursor = db['price_history'].find(query).sort('price_date', 1)
        history = list(cursor)
        
        return json_response({
            'success': True,
            'data': {
                'product_id': product_id,
                'history': history,
                'days': days
            }
        })
    except Exception as e:
        logger.error(f'Error getting price history: {str(e)}')
        return json_response({
            'success': False,
            'error': str(e)
        }, 500)

@api_bp.route('/watched', methods=['GET'])
@login_required
def get_watched_products():
    db = get_db()
    user_id = get_current_user_id()
    
    try:
        cursor = db['watched_products'].find({'user_id': user_id}).sort('created_at', -1)
        watched = list(cursor)
        
        product_ids = [w.get('product_id') for w in watched]
        
        if product_ids:
            products_cursor = db['products'].find({'product_id': {'$in': product_ids}})
            products_dict = {p.get('product_id'): p for p in products_cursor}
            
            for item in watched:
                item['product'] = products_dict.get(item.get('product_id'))
        
        return json_response({
            'success': True,
            'data': watched
        })
    except Exception as e:
        logger.error(f'Error getting watched products: {str(e)}')
        return json_response({
            'success': False,
            'error': str(e)
        }, 500)

@api_bp.route('/watched', methods=['POST'])
@login_required
def add_watched_product():
    db = get_db()
    user_id = get_current_user_id()
    data = request.get_json()
    
    if not data or 'product_id' not in data:
        return json_response({
            'success': False,
            'error': 'Product ID is required'
        }, 400)
    
    product_id = data.get('product_id')
    target_price = data.get('target_price')
    notes = data.get('notes', '')
    
    try:
        existing = db['watched_products'].find_one({
            'user_id': user_id,
            'product_id': product_id
        })
        
        if existing:
            return json_response({
                'success': False,
                'error': 'Product already in watch list'
            }, 400)
        
        watched_data = {
            'user_id': user_id,
            'product_id': product_id,
            'target_price': target_price,
            'notes': notes,
            'created_at': datetime.now(),
            'updated_at': datetime.now()
        }
        
        result = db['watched_products'].insert_one(watched_data)
        
        return json_response({
            'success': True,
            'data': {
                'id': str(result.inserted_id),
                'product_id': product_id
            }
        })
    except Exception as e:
        logger.error(f'Error adding watched product: {str(e)}')
        return json_response({
            'success': False,
            'error': str(e)
        }, 500)

@api_bp.route('/watched/<product_id>', methods=['DELETE'])
@login_required
def remove_watched_product(product_id: str):
    db = get_db()
    user_id = get_current_user_id()
    
    try:
        result = db['watched_products'].delete_one({
            'user_id': user_id,
            'product_id': product_id
        })
        
        if result.deleted_count == 0:
            return json_response({
                'success': False,
                'error': 'Product not found in watch list'
            }, 404)
        
        return json_response({
            'success': True,
            'message': 'Product removed from watch list'
        })
    except Exception as e:
        logger.error(f'Error removing watched product: {str(e)}')
        return json_response({
            'success': False,
            'error': str(e)
        }, 500)

@api_bp.route('/watched/<product_id>', methods=['PUT'])
@login_required
def update_watched_product(product_id: str):
    db = get_db()
    user_id = get_current_user_id()
    data = request.get_json()
    
    try:
        update_data = {'updated_at': datetime.now()}
        
        if 'target_price' in data:
            update_data['target_price'] = data.get('target_price')
        if 'notes' in data:
            update_data['notes'] = data.get('notes')
        
        result = db['watched_products'].update_one(
            {'user_id': user_id, 'product_id': product_id},
            {'$set': update_data}
        )
        
        if result.modified_count == 0:
            return json_response({
                'success': False,
                'error': 'Product not found in watch list'
            }, 404)
        
        return json_response({
            'success': True,
            'message': 'Watch item updated'
        })
    except Exception as e:
        logger.error(f'Error updating watched product: {str(e)}')
        return json_response({
            'success': False,
            'error': str(e)
        }, 500)

@api_bp.route('/notifications', methods=['GET'])
@login_required
def get_notifications():
    db = get_db()
    user_id = get_current_user_id()
    
    try:
        cursor = db['notifications'].find({'user_id': user_id}).sort('created_at', -1).limit(50)
        notifications = list(cursor)
        
        unread_count = db['notifications'].count_documents({
            'user_id': user_id,
            'read': False
        })
        
        return json_response({
            'success': True,
            'data': {
                'notifications': notifications,
                'unread_count': unread_count
            }
        })
    except Exception as e:
        logger.error(f'Error getting notifications: {str(e)}')
        return json_response({
            'success': False,
            'error': str(e)
        }, 500)

@api_bp.route('/notifications/<notification_id>/read', methods=['PUT'])
@login_required
def mark_notification_read(notification_id: str):
    db = get_db()
    user_id = get_current_user_id()
    
    try:
        result = db['notifications'].update_one(
            {'_id': ObjectId(notification_id), 'user_id': user_id},
            {'$set': {'read': True, 'read_at': datetime.now()}}
        )
        
        if result.modified_count == 0:
            return json_response({
                'success': False,
                'error': 'Notification not found'
            }, 404)
        
        return json_response({
            'success': True,
            'message': 'Notification marked as read'
        })
    except Exception as e:
        logger.error(f'Error marking notification read: {str(e)}')
        return json_response({
            'success': False,
            'error': str(e)
        }, 500)

@api_bp.route('/export/csv', methods=['GET'])
@login_required
def export_csv():
    db = get_db()
    user_id = get_current_user_id()
    
    export_type = request.args.get('type', 'watched')
    keyword = request.args.get('keyword', '').strip()
    
    try:
        if export_type == 'watched':
            cursor = db['watched_products'].find({'user_id': user_id})
            watched = list(cursor)
            
            product_ids = [w.get('product_id') for w in watched]
            products_dict = {}
            
            if product_ids:
                products_cursor = db['products'].find({'product_id': {'$in': product_ids}})
                products_dict = {p.get('product_id'): p for p in products_cursor}
            
            output = io.StringIO()
            writer = csv.writer(output)
            
            writer.writerow([
                '商品名称', '平台', '当前价格', '目标价格', '店铺', '销量', '商品链接', '添加时间', '备注'
            ])
            
            for item in watched:
                product = products_dict.get(item.get('product_id'), {})
                writer.writerow([
                    product.get('title', ''),
                    '京东' if product.get('platform') == 'jd' else '天猫',
                    product.get('price', ''),
                    item.get('target_price', ''),
                    product.get('shop', ''),
                    product.get('sales', ''),
                    product.get('product_url', ''),
                    item.get('created_at', '').strftime('%Y-%m-%d %H:%M:%S') if item.get('created_at') else '',
                    item.get('notes', '')
                ])
        
        elif export_type == 'search' and keyword:
            cursor = db['products'].find({
                '$or': [
                    {'search_keyword': {'$regex': keyword, '$options': 'i'}},
                    {'title': {'$regex': keyword, '$options': 'i'}}
                ]
            })
            products = list(cursor)
            
            output = io.StringIO()
            writer = csv.writer(output)
            
            writer.writerow([
                '商品名称', '平台', '价格', '原价', '销量', '店铺', '商品链接', '品牌', '型号', '抓取时间'
            ])
            
            for product in products:
                writer.writerow([
                    product.get('title', ''),
                    '京东' if product.get('platform') == 'jd' else '天猫',
                    product.get('price', ''),
                    product.get('original_price', ''),
                    product.get('sales', ''),
                    product.get('shop', ''),
                    product.get('product_url', ''),
                    product.get('brand', ''),
                    product.get('model', ''),
                    product.get('crawl_time', '')
                ])
        
        else:
            return json_response({
                'success': False,
                'error': 'Invalid export type or missing keyword'
            }, 400)
        
        output.seek(0)
        
        return current_app.response_class(
            output.getvalue(),
            mimetype='text/csv',
            headers={
                'Content-Disposition': f'attachment; filename=price_comparison_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
            }
        )
        
    except Exception as e:
        logger.error(f'Export error: {str(e)}')
        return json_response({
            'success': False,
            'error': str(e)
        }, 500)

@api_bp.route('/proxies', methods=['GET'])
@login_required
def get_proxies():
    db = get_db()
    
    try:
        cursor = db['proxies'].find().sort('last_check', -1)
        proxies = list(cursor)
        
        return json_response({
            'success': True,
            'data': proxies
        })
    except Exception as e:
        logger.error(f'Error getting proxies: {str(e)}')
        return json_response({
            'success': False,
            'error': str(e)
        }, 500)

@api_bp.route('/proxies', methods=['POST'])
@login_required
def add_proxy():
    db = get_db()
    data = request.get_json()
    
    if not data or 'proxy_url' not in data:
        return json_response({
            'success': False,
            'error': 'Proxy URL is required'
        }, 400)
    
    proxy_url = data.get('proxy_url', '').strip()
    proxy_type = data.get('proxy_type', 'http')
    
    try:
        existing = db['proxies'].find_one({'proxy_url': proxy_url})
        
        if existing:
            return json_response({
                'success': False,
                'error': 'Proxy already exists'
            }, 400)
        
        proxy_data = {
            'proxy_url': proxy_url,
            'proxy_type': proxy_type,
            'status': 'active',
            'success_count': 0,
            'fail_count': 0,
            'created_at': datetime.now(),
            'updated_at': datetime.now(),
            'last_check': None
        }
        
        result = db['proxies'].insert_one(proxy_data)
        
        return json_response({
            'success': True,
            'data': {
                'id': str(result.inserted_id),
                'proxy_url': proxy_url
            }
        })
    except Exception as e:
        logger.error(f'Error adding proxy: {str(e)}')
        return json_response({
            'success': False,
            'error': str(e)
        }, 500)

@api_bp.route('/proxies/<proxy_id>', methods=['DELETE'])
@login_required
def delete_proxy(proxy_id: str):
    db = get_db()
    
    try:
        result = db['proxies'].delete_one({'_id': ObjectId(proxy_id)})
        
        if result.deleted_count == 0:
            return json_response({
                'success': False,
                'error': 'Proxy not found'
            }, 404)
        
        return json_response({
            'success': True,
            'message': 'Proxy deleted'
        })
    except Exception as e:
        logger.error(f'Error deleting proxy: {str(e)}')
        return json_response({
            'success': False,
            'error': str(e)
        }, 500)

@api_bp.route('/stats', methods=['GET'])
def get_stats():
    db = get_db()
    
    try:
        total_products = db['products'].count_documents({})
        
        platform_stats = list(db['products'].aggregate([
            {'$group': {
                '_id': '$platform',
                'count': {'$sum': 1},
                'avg_price': {'$avg': '$price'},
                'min_price': {'$min': '$price'},
                'max_price': {'$max': '$price'}
            }}
        ]))
        
        total_history = db['price_history'].count_documents({})
        
        user_id = get_current_user_id()
        total_watched = 0
        if user_id:
            total_watched = db['watched_products'].count_documents({'user_id': user_id})
        
        return json_response({
            'success': True,
            'data': {
                'total_products': total_products,
                'platform_stats': platform_stats,
                'total_price_history': total_history,
                'total_watched': total_watched
            }
        })
    except Exception as e:
        logger.error(f'Error getting stats: {str(e)}')
        return json_response({
            'success': False,
            'error': str(e)
        }, 500)
