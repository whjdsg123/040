from flask import Flask
from flask_cors import CORS
from config import config
import pymongo
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(name)s] %(levelname)s: %(message)s'
)
logger = logging.getLogger(__name__)

mongo_client = None
mongo_db = None

def create_app(config_name='default'):
    app = Flask(__name__, 
                static_folder='../static',
                template_folder='../templates')
    app.config.from_object(config[config_name])
    config[config_name].init_app(app)
    
    CORS(app)
    
    global mongo_client, mongo_db
    try:
        mongo_settings = app.config.get('MONGODB_SETTINGS', {})
        mongo_uri = mongo_settings.get('host', 'mongodb://localhost:27017/')
        mongo_db_name = mongo_settings.get('db', 'price_comparison')
        
        mongo_client = pymongo.MongoClient(mongo_uri)
        mongo_db = mongo_client[mongo_db_name]
        logger.info(f'Connected to MongoDB: {mongo_uri}, Database: {mongo_db_name}')
    except Exception as e:
        logger.error(f'Failed to connect to MongoDB: {str(e)}')
    
    from app.api import api_bp
    from app.main import main_bp
    
    app.register_blueprint(main_bp, url_prefix='/')
    app.register_blueprint(api_bp, url_prefix='/api')
    
    return app

def get_db():
    return mongo_db
