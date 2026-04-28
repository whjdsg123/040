import os
import sys
from pathlib import Path

project_root = Path(__file__).resolve().parent
sys.path.insert(0, str(project_root))

from app import create_app
from config import config

config_name = os.environ.get('FLASK_ENV', 'default')
app = create_app(config_name)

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
    
    db['products'].create_index([('product_id', 1)], unique=True, sparse=True)
    db['products'].create_index([('search_keyword', 1)])
    db['products'].create_index([('platform', 1)])
    
    db['price_history'].create_index([('product_id', 1), ('price_date', 1)], unique=True)
    db['price_history'].create_index([('product_id', 1)])
    
    db['watched_products'].create_index([('product_id', 1)], unique=True)
    
    print('Database indexes created successfully')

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
    app.run(
        host='0.0.0.0',
        port=5000,
        debug=app.config.get('DEBUG', True)
    )
