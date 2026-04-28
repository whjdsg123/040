import sys
import os
from pathlib import Path

project_root = Path(__file__).resolve().parent
sys.path.insert(0, str(project_root))

from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings

def run_spider(platform: str, keyword: str, page_limit: int = 2):
    settings = get_project_settings()
    
    settings.set('LOG_LEVEL', 'INFO')
    settings.set('COOKIES_ENABLED', False)
    settings.set('DOWNLOAD_DELAY', 2)
    settings.set('RANDOMIZE_DOWNLOAD_DELAY', True)
    settings.set('CONCURRENT_REQUESTS', 4)
    settings.set('CONCURRENT_REQUESTS_PER_DOMAIN', 2)
    
    process = CrawlerProcess(settings)
    
    if platform == 'jd':
        from price_comparison_scraper.spiders.jd_spider import JdSpider
        process.crawl(JdSpider, keyword=keyword, page_limit=page_limit)
    elif platform == 'tmall':
        from price_comparison_scraper.spiders.tmall_spider import TmallSpider
        process.crawl(TmallSpider, keyword=keyword, page_limit=page_limit)
    else:
        raise ValueError(f"Unknown platform: {platform}")
    
    process.start()

def run_all_spiders(keyword: str, page_limit: int = 2):
    settings = get_project_settings()
    
    settings.set('LOG_LEVEL', 'INFO')
    settings.set('COOKIES_ENABLED', False)
    settings.set('DOWNLOAD_DELAY', 2)
    settings.set('RANDOMIZE_DOWNLOAD_DELAY', True)
    settings.set('CONCURRENT_REQUESTS', 8)
    settings.set('CONCURRENT_REQUESTS_PER_DOMAIN', 4)
    
    process = CrawlerProcess(settings)
    
    from price_comparison_scraper.spiders.jd_spider import JdSpider
    from price_comparison_scraper.spiders.tmall_spider import TmallSpider
    
    process.crawl(JdSpider, keyword=keyword, page_limit=page_limit)
    process.crawl(TmallSpider, keyword=keyword, page_limit=page_limit)
    
    process.start()

if __name__ == '__main__':
    if len(sys.argv) < 3:
        print("Usage: python spider_runner.py <platform> <keyword> [page_limit]")
        print("       or: python spider_runner.py all <keyword> [page_limit]")
        sys.exit(1)
    
    platform = sys.argv[1]
    keyword = sys.argv[2]
    page_limit = int(sys.argv[3]) if len(sys.argv) > 3 else 2
    
    if platform == 'all':
        run_all_spiders(keyword, page_limit)
    else:
        run_spider(platform, keyword, page_limit)
