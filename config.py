import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'price-comparison-secret-key'
    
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
    
    PROXY_LIST = [
    ]
    
    USER_AGENT_LIST = [
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36 Edg/119.0.0.0',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15',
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
    
    SCHEDULE_TIME = '08:00'
    
    PRICE_HISTORY_DAYS = 30
    
    MATCH_THRESHOLD = 70
    
    DEBUG = True
    TESTING = False
    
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
