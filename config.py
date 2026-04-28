import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'price-comparison-secret-key-2024'
    
    MONGODB_SETTINGS = {
        'host': os.environ.get('MONGODB_URI', 'mongodb://localhost:27017/'),
        'db': 'price_comparison',
        'connect': True
    }
    
    SCRAPY_SETTINGS = {
        'LOG_LEVEL': 'INFO',
        'COOKIES_ENABLED': False,
        'DOWNLOAD_DELAY': 2,
        'RANDOMIZE_DOWNLOAD_DELAY': True,
        'CONCURRENT_REQUESTS': 8,
        'CONCURRENT_REQUESTS_PER_DOMAIN': 4,
    }
    
    PROXY_LIST = []
    
    USER_AGENT_LIST = [
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36 Edg/119.0.0.0',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36',
        'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:121.0) Gecko/20100101 Firefox/121.0',
    ]
    
    PLATFORMS = {
        'jd': {
            'name': '京东',
            'base_url': 'https://search.jd.com/Search',
            'enabled': True
        },
        'tmall': {
            'name': '天猫',
            'base_url': 'https://list.tmall.com/search_product.htm',
            'enabled': True
        }
    }
    
    SCHEDULE_TIME = os.environ.get('SCHEDULE_TIME', '08:00')
    
    PRICE_HISTORY_DAYS = 30
    
    MATCH_THRESHOLD = 70
    
    DEBUG = True
    TESTING = False
    
    MAIL_SERVER = os.environ.get('MAIL_SERVER', 'smtp.qq.com')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 465))
    MAIL_USE_SSL = os.environ.get('MAIL_USE_SSL', 'True').lower() == 'true'
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'False').lower() == 'true'
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME', '')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD', '')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER', '')
    
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY', 'price-comparison-jwt-secret-2024')
    JWT_ACCESS_TOKEN_EXPIRES = 24 * 3600
    JWT_REFRESH_TOKEN_EXPIRES = 7 * 24 * 3600
    
    USE_DB_PROXY_POOL = True
    
    @staticmethod
    def init_app(app):
        pass


class DevelopmentConfig(Config):
    DEBUG = True
    MONGODB_SETTINGS = {
        'host': 'mongodb://localhost:27017/',
        'db': 'price_comparison_dev',
        'connect': True
    }


class TestingConfig(Config):
    TESTING = True
    MONGODB_SETTINGS = {
        'host': 'mongodb://localhost:27017/',
        'db': 'price_comparison_test',
        'connect': True
    }


class ProductionConfig(Config):
    DEBUG = False
    
    @classmethod
    def init_app(cls, app):
        Config.init_app(app)


config = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}
