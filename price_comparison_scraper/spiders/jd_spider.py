import scrapy
import re
import json
from urllib.parse import quote
from datetime import datetime
from price_comparison_scraper.items import ProductItem

class JdSpider(scrapy.Spider):
    name = 'jd'
    allowed_domains = ['jd.com', 'search.jd.com']
    custom_settings = {
        'DOWNLOAD_DELAY': 2,
        'CONCURRENT_REQUESTS': 4,
    }

    def __init__(self, keyword=None, page_limit=2, *args, **kwargs):
        super(JdSpider, self).__init__(*args, **kwargs)
        self.keyword = keyword
        self.page_limit = int(page_limit)
        self.current_page = 1

    def start_requests(self):
        if not self.keyword:
            self.logger.error('No keyword provided')
            return
        
        self.logger.info(f'Starting JD spider for keyword: {self.keyword}')
        
        url = f'https://search.jd.com/Search?keyword={quote(self.keyword)}&enc=utf-8&page=1'
        
        yield scrapy.Request(
            url=url,
            callback=self.parse,
            meta={
                'keyword': self.keyword,
                'page': 1
            },
            dont_filter=True
        )

    def parse(self, response):
        keyword = response.meta.get('keyword', self.keyword)
        current_page = response.meta.get('page', 1)
        
        self.logger.info(f'Parsing JD search results page {current_page}')
        
        products = response.css('li.gl-item')
        
        for product in products:
            item = ProductItem()
            
            try:
                product_data = product.css('div.gl-i-wrap')
                
                title_elem = product_data.css('div.p-name a em::text').getall()
                title = ''.join(title_elem).strip()
                
                price = product_data.css('div.p-price strong i::text').get()
                original_price = product_data.css('div.p-price del::text').get()
                
                sales_text = product_data.css('div.p-commit strong a::text').get()
                sales = self._parse_sales(sales_text)
                
                shop = product_data.css('div.p-shop a::text').get()
                shop_type = product_data.css('div.p-shop a i::text').get()
                
                product_url = product_data.css('div.p-name a::attr(href)').get()
                if product_url:
                    if not product_url.startswith('http'):
                        product_url = 'https:' + product_url
                
                image_url = product_data.css('div.p-img a img::attr(src)').get()
                if not image_url:
                    image_url = product_data.css('div.p-img a img::attr(data-lazy-img)').get()
                if image_url and not image_url.startswith('http'):
                    image_url = 'https:' + image_url
                
                product_id = self._extract_product_id(product_url)
                brand, model = self._extract_brand_and_model(title)
                
                item['title'] = title
                item['price'] = self._parse_price(price)
                item['original_price'] = self._parse_price(original_price)
                item['sales'] = sales
                item['shop'] = shop.strip() if shop else None
                item['shop_type'] = shop_type.strip() if shop_type else None
                item['product_url'] = product_url
                item['image_url'] = image_url
                item['platform'] = 'jd'
                item['search_keyword'] = keyword
                item['brand'] = brand
                item['model'] = model
                item['crawl_time'] = datetime.now().isoformat()
                item['product_id'] = product_id
                
                self.logger.debug(f'Extracted product: {title[:50]}... Price: {price}')
                
                yield item
                
            except Exception as e:
                self.logger.error(f'Error parsing product: {str(e)}')
                continue
        
        next_page = current_page + 1
        if next_page <= self.page_limit:
            next_url = f'https://search.jd.com/Search?keyword={quote(keyword)}&enc=utf-8&page={next_page * 2 - 1}'
            
            yield scrapy.Request(
                url=next_url,
                callback=self.parse,
                meta={
                    'keyword': keyword,
                    'page': next_page
                },
                dont_filter=True
            )

    def _parse_price(self, price_str):
        if not price_str:
            return None
        try:
            price_str = price_str.replace('¥', '').replace('￥', '').replace(',', '').strip()
            return float(price_str)
        except (ValueError, AttributeError):
            return None

    def _parse_sales(self, sales_text):
        if not sales_text:
            return 0
        try:
            sales_text = sales_text.replace('+', '').replace('万', '0000').strip()
            match = re.search(r'(\d+(?:\.\d+)?)', sales_text)
            if match:
                return int(float(match.group(1)))
            return 0
        except Exception:
            return 0

    def _extract_product_id(self, url):
        if not url:
            return None
        match = re.search(r'/(\d+)\.html', url)
        if match:
            return f'jd_{match.group(1)}'
        return None

    def _extract_brand_and_model(self, title):
        if not title:
            return None, None
        
        brand_patterns = [
            r'^(华为|小米|苹果|Apple|三星|OPPO|vivo|荣耀|realme|一加|魅族|索尼|LG|联想|戴尔|华硕|惠普|宏碁|微软|ThinkPad)\s',
            r'^(iPhone|iPad|MacBook|Galaxy|Mate|P|Redmi|Note|K|S|A|X)\s',
        ]
        
        brand = None
        for pattern in brand_patterns:
            match = re.search(pattern, title, re.IGNORECASE)
            if match:
                brand = match.group(1)
                break
        
        model_patterns = [
            r'(iPhone\s+\d+[A-Za-z]?(?:\s*(?:Pro|Max|Mini|Plus))?)',
            r'(Mate\s+\d+[A-Za-z]?(?:\s*(?:Pro|RS))?)',
            r'(P\s+\d+[A-Za-z]?(?:\s*(?:Pro|Plus))?)',
            r'(Redmi\s+[A-Za-z]+\s*\d+(?:\s*(?:Pro|Plus))?)',
            r'(Galaxy\s+[A-Za-z]+\s*\d+(?:\s*(?:Ultra|Plus|FE))?)',
        ]
        
        model = None
        for pattern in model_patterns:
            match = re.search(pattern, title, re.IGNORECASE)
            if match:
                model = match.group(1)
                break
        
        return brand, model
