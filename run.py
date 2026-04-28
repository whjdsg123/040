import os
import sys
import logging
from pathlib import Path
from flask import g, request

project_root = Path(__file__).resolve().parent
sys.path.insert(0, str(project_root))

from app import create_app
from config import config
from scheduler import start_scheduler, stop_scheduler

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(name)s] %(levelname)s: %(message)s'
)
logger = logging.getLogger(__name__)

config_name = os.environ.get('FLASK_ENV', 'default')
app = create_app(config_name)

_scheduler_started = False

@app.before_request
def before_request():
    g.user = None
    
    auth_header = request.headers.get('Authorization')
    if auth_header:
        try:
            from utils.auth import decode_token
            token_type, token = auth_header.split(' ')
            if token_type.lower() == 'bearer':
                payload = decode_token(token)
                if payload and payload.get('type') == 'access':
                    g.user = payload
        except Exception:
            pass

@app.shell_context_processor
def make_shell_context():
    return {
        'app': app,
        'config': config[config_name]
    }

@app.cli.command()
def init_db():
    from app import get_db
    db = get_db()
    
    db['users'].create_index([('username', 1)], unique=True)
    db['users'].create_index([('email', 1)], unique=True, sparse=True)
    
    db['products'].create_index([('product_id', 1)], unique=True, sparse=True)
    db['products'].create_index([('search_keyword', 1)])
    db['products'].create_index([('platform', 1)])
    db['products'].create_index([('brand', 1)])
    db['products'].create_index([('created_at', -1)])
    
    db['price_history'].create_index([('product_id', 1), ('price_date', 1)], unique=True)
    db['price_history'].create_index([('product_id', 1)])
    db['price_history'].create_index([('price_date', -1)])
    
    db['watched_products'].create_index([('user_id', 1), ('product_id', 1)], unique=True)
    db['watched_products'].create_index([('user_id', 1)])
    
    db['crawl_tasks'].create_index([('user_id', 1)])
    db['crawl_tasks'].create_index([('created_at', -1)])
    
    db['notifications'].create_index([('user_id', 1)])
    db['notifications'].create_index([('user_id', 1), ('read', 1)])
    db['notifications'].create_index([('created_at', -1)])
    
    db['proxies'].create_index([('proxy_url', 1)], unique=True)
    db['proxies'].create_index([('status', 1)])
    
    print('Database indexes created successfully')

@app.cli.command()
def start_all():
    global _scheduler_started
    
    if not _scheduler_started:
        start_scheduler()
        _scheduler_started = True
        logger.info('Scheduler started')
    
    app.run(
        host='0.0.0.0',
        port=5000,
        debug=app.config.get('DEBUG', True),
        use_reloader=False
    )

@app.cli.command()
def test_spider():
    import subprocess
    import sys
    
    platform = 'jd'
    keyword = 'iPhone'
    
    print(f'Testing {platform} spider with keyword: {keyword}')
    
    try:
        result = subprocess.run(
            [sys.executable, 'spider_runner.py', platform, keyword, '1'],
            capture_output=True,
            text=True,
            timeout=120
        )
        
        if result.returncode == 0:
            print('Spider test completed successfully')
            print('Output:', result.stdout)
        else:
            print('Spider test failed')
            print('Error:', result.stderr)
            
    except subprocess.TimeoutExpired:
        print('Spider test timed out')
    except Exception as e:
        print(f'Spider test error: {str(e)}')

if __name__ == '__main__':
    import atexit
    
    def cleanup():
        global _scheduler_started
        if _scheduler_started:
            stop_scheduler()
            _scheduler_started = False
            logger.info('Scheduler stopped on exit')
    
    atexit.register(cleanup)
    
    if not _scheduler_started:
        start_scheduler()
        _scheduler_started = True
        logger.info('Scheduler started')
    
    app.run(
        host='0.0.0.0',
        port=5000,
        debug=app.config.get('DEBUG', True),
        use_reloader=False
    )
