import random
import logging
from scrapy import signals
from scrapy.downloadermiddlewares.useragent import UserAgentMiddleware
from typing import List, Optional
import time

logger = logging.getLogger(__name__)

class DBProxyLoader:
    _instance = None
    _db_client = None
    _db = None
    _last_load_time = 0
    _cache_ttl = 60
    _cached_proxies = []
    
    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance
    
    def _connect_db(self):
        if self._db is None:
            try:
                import pymongo
                from config import Config
                
                mongo_settings = Config.MONGODB_SETTINGS
                self._db_client = pymongo.MongoClient(mongo_settings.get('host'))
                self._db = self._db_client[mongo_settings.get('db')]
                logger.info('Connected to MongoDB for proxy loading')
            except Exception as e:
                logger.error(f'Failed to connect to MongoDB for proxies: {str(e)}')
                return False
        return True
    
    def load_proxies_from_db(self, force_reload: bool = False) -> List[str]:
        current_time = time.time()
        
        if not force_reload and self._cached_proxies and (current_time - self._last_load_time) < self._cache_ttl:
            return self._cached_proxies
        
        if not self._connect_db():
            return []
        
        try:
            cursor = self._db['proxies'].find({
                'status': 'active',
                '$or': [
                    {'fail_count': {'$lt': 5}},
                    {'fail_count': {'$exists': False}}
                ]
            })
            
            proxies = []
            for proxy in cursor:
                proxy_url = proxy.get('proxy_url')
                if proxy_url:
                    proxies.append(proxy_url)
            
            self._cached_proxies = proxies
            self._last_load_time = current_time
            
            logger.info(f'Loaded {len(proxies)} proxies from database')
            return proxies
            
        except Exception as e:
            logger.error(f'Error loading proxies from DB: {str(e)}')
            return []
    
    def update_proxy_status(self, proxy_url: str, success: bool):
        if not self._connect_db():
            return
        
        try:
            update_data = {
                '$set': {
                    'last_check': time.time()
                },
                '$inc': {}
            }
            
            if success:
                update_data['$inc']['success_count'] = 1
            else:
                update_data['$inc']['fail_count'] = 1
            
            self._db['proxies'].update_one(
                {'proxy_url': proxy_url},
                update_data,
                upsert=False
            )
            
            if not success:
                self._cached_proxies = [p for p in self._cached_proxies if p != proxy_url]
                
        except Exception as e:
            logger.error(f'Error updating proxy status: {str(e)}')


class RandomUserAgentMiddleware(UserAgentMiddleware):
    def __init__(self, user_agent_list):
        super().__init__()
        self.user_agent_list = user_agent_list

    @classmethod
    def from_crawler(cls, crawler):
        user_agent_list = crawler.settings.getlist('USER_AGENT_LIST', [])
        middleware = cls(user_agent_list)
        crawler.signals.connect(middleware.spider_opened, signal=signals.spider_opened)
        return middleware

    def process_request(self, request, spider):
        if self.user_agent_list:
            user_agent = random.choice(self.user_agent_list)
            if user_agent:
                request.headers.setdefault('User-Agent', user_agent)
                logger.debug(f'Using User-Agent: {user_agent}')
        return None

    def spider_opened(self, spider):
        logger.info(f'RandomUserAgentMiddleware opened for spider: {spider.name}')


class RandomProxyMiddleware:
    def __init__(self, proxy_list):
        self.proxy_list = proxy_list
        self.proxy_stats = {}
        self.use_db_proxies = False
        self.db_loader = None

    @classmethod
    def from_crawler(cls, crawler):
        proxy_list = crawler.settings.getlist('PROXY_LIST', [])
        use_db_proxies = crawler.settings.getbool('USE_DB_PROXY_POOL', False)
        
        middleware = cls(proxy_list)
        middleware.use_db_proxies = use_db_proxies
        
        if use_db_proxies:
            middleware.db_loader = DBProxyLoader.get_instance()
            db_proxies = middleware.db_loader.load_proxies_from_db()
            middleware.proxy_list = db_proxies if db_proxies else proxy_list
        
        crawler.signals.connect(middleware.spider_opened, signal=signals.spider_opened)
        return middleware

    def process_request(self, request, spider):
        if 'proxy' not in request.meta:
            proxy = self._get_random_proxy()
            if proxy:
                request.meta['proxy'] = proxy
                logger.debug(f'Using proxy: {proxy}')
        return None

    def process_response(self, request, response, spider):
        if response.status in [403, 429, 503]:
            proxy = request.meta.get('proxy')
            if proxy:
                self._mark_proxy_failed(proxy)
                logger.warning(f'Proxy {proxy} failed with status {response.status}')
            
            new_request = request.copy()
            new_request.dont_filter = True
            return new_request
        
        return response

    def process_exception(self, request, exception, spider):
        proxy = request.meta.get('proxy')
        if proxy:
            self._mark_proxy_failed(proxy)
            logger.error(f'Proxy {proxy} exception: {exception}')
        
        new_request = request.copy()
        new_request.dont_filter = True
        return new_request

    def _get_random_proxy(self) -> Optional[str]:
        if not self.proxy_list:
            if self.use_db_proxies and self.db_loader:
                self.proxy_list = self.db_loader.load_proxies_from_db(force_reload=True)
            
            if not self.proxy_list:
                return None
        
        valid_proxies = [p for p in self.proxy_list 
                        if self.proxy_stats.get(p, {}).get('failed_count', 0) < 5]
        
        if not valid_proxies:
            logger.warning('No valid proxies available, resetting proxy stats')
            self.proxy_stats = {}
            valid_proxies = self.proxy_list
        
        return random.choice(valid_proxies) if valid_proxies else None

    def _mark_proxy_failed(self, proxy: str):
        if proxy not in self.proxy_stats:
            self.proxy_stats[proxy] = {'failed_count': 0, 'last_failed': None}
        
        self.proxy_stats[proxy]['failed_count'] += 1
        self.proxy_stats[proxy]['last_failed'] = time.time()
        
        if self.use_db_proxies and self.db_loader:
            self.db_loader.update_proxy_status(proxy, success=False)

    def spider_opened(self, spider):
        logger.info(f'RandomProxyMiddleware opened for spider: {spider.name}')
        
        if self.use_db_proxies and self.db_loader:
            db_proxies = self.db_loader.load_proxies_from_db(force_reload=True)
            if db_proxies:
                self.proxy_list = db_proxies
                logger.info(f'Using {len(self.proxy_list)} proxies from database')
        
        if self.proxy_list:
            logger.info(f'Loaded {len(self.proxy_list)} proxies')
        else:
            logger.warning('No proxies configured, direct connection will be used')


class PriceComparisonScraperDownloaderMiddleware:
    @classmethod
    def from_crawler(cls, crawler):
        s = cls()
        crawler.signals.connect(s.spider_opened, signal=signals.spider_opened)
        return s

    def process_request(self, request, spider):
        return None

    def process_response(self, request, response, spider):
        return response

    def process_exception(self, request, exception, spider):
        pass

    def spider_opened(self, spider):
        spider.logger.info('Spider opened: %s' % spider.name)
