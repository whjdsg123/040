import random
import logging
from scrapy import signals
from scrapy.downloadermiddlewares.useragent import UserAgentMiddleware

logger = logging.getLogger(__name__)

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

    @classmethod
    def from_crawler(cls, crawler):
        proxy_list = crawler.settings.getlist('PROXY_LIST', [])
        middleware = cls(proxy_list)
        crawler.signals.connect(middleware.spider_opened, signal=signals.spider_opened)
        return middleware

    def process_request(self, request, spider):
        if self.proxy_list and 'proxy' not in request.meta:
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

    def _get_random_proxy(self):
        if not self.proxy_list:
            return None
        
        valid_proxies = [p for p in self.proxy_list 
                        if self.proxy_stats.get(p, {}).get('failed_count', 0) < 5]
        
        if not valid_proxies:
            logger.warning('No valid proxies available, resetting proxy stats')
            self.proxy_stats = {}
            valid_proxies = self.proxy_list
        
        return random.choice(valid_proxies)

    def _mark_proxy_failed(self, proxy):
        if proxy not in self.proxy_stats:
            self.proxy_stats[proxy] = {'failed_count': 0, 'last_failed': None}
        
        self.proxy_stats[proxy]['failed_count'] += 1
        import time
        self.proxy_stats[proxy]['last_failed'] = time.time()

    def spider_opened(self, spider):
        logger.info(f'RandomProxyMiddleware opened for spider: {spider.name}')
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
