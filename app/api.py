from flask import Blueprint, request, jsonify, current_app
import logging
import threading
import json
from datetime import datetime, timedelta
from bson import ObjectId
from typing import List, Dict
import subprocess
import os
import sys

from app import get_db
from utils.product_matcher import ProductMatcher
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
    
    if not keyword:
        return json_response({
            'success': False,
            'error': 'Keyword cannot be empty'
        }, 400)
    
    task_id = f"crawl_{datetime.now().strftime('%Y%m%d%H%M%S')}"
    
    with crawl_lock:
        crawl_tasks[task_id] = {
            'status': 'pending',
            'keyword': keyword,
            'platforms': platforms,
            'page_limit': page_limit,
            'created_at': datetime.now(),
            'message': 'Task is being initialized...'
        }
    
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
        with crawl_lock:
            crawl_tasks[task_id]['status'] = 'running'
            crawl_tasks[task_id]['message'] = 'Starting crawlers...'
        
        for platform in platforms:
            if platform not in ['jd', 'tmall']:
                continue
            
            with crawl_lock:
                crawl_tasks[task_id]['message'] = f'Crawling {platform.upper()} platform...'
            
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
        
        with crawl_lock:
            crawl_tasks[task_id]['status'] = 'completed'
            crawl_tasks[task_id]['message'] = 'Crawl completed'
            crawl_tasks[task_id]['completed_at'] = datetime.now()
            
    except Exception as e:
        logger.error(f'Crawl task error: {str(e)}')
        with crawl_lock:
            crawl_tasks[task_id]['status'] = 'failed'
            crawl_tasks[task_id]['message'] = f'Error: {str(e)}'

@api_bp.route('/tasks/<task_id>', methods=['GET'])
def get_task_status(task_id: str):
    with crawl_lock:
        task = crawl_tasks.get(task_id)
    
    if not task:
        return json_response({
            'success': False,
            'error': 'Task not found'
        }, 404)
    
    return json_response({
        'success': True,
        'task': task
    })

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
def get_watched_products():
    db = get_db()
    
    try:
        cursor = db['watched_products'].find().sort('created_at', -1)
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
def add_watched_product():
    data = request.get_json()
    
    if not data or 'product_id' not in data:
        return json_response({
            'success': False,
            'error': 'Product ID is required'
        }, 400)
    
    product_id = data.get('product_id')
    target_price = data.get('target_price')
    notes = data.get('notes', '')
    
    db = get_db()
    
    try:
        existing = db['watched_products'].find_one({'product_id': product_id})
        
        if existing:
            return json_response({
                'success': False,
                'error': 'Product already in watch list'
            }, 400)
        
        watched_data = {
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
def remove_watched_product(product_id: str):
    db = get_db()
    
    try:
        result = db['watched_products'].delete_one({'product_id': product_id})
        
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
        
        total_watched = db['watched_products'].count_documents({})
        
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
