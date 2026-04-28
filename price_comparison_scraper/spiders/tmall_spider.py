import scrapy
import re
from urllib.parse import quote
from datetime import datetime
from price_comparison_scraper.items import ProductItem

class TmallSpider(scrapy.Spider):
    name = 'tmall'
    allowed_domains = ['tmall.com', 'list.tmall.com', 'detail.tmall.com']
    custom_settings = {
        'DOWNLOAD_DELAY': 3,
        'CONCURRENT_REQUESTS': 4,
    }

    def __init__(self, keyword=None, page_limit=2, *args, **kwargs):
        super(TmallSpider, self).__init__(*args, **kwargs)
        self.keyword = keyword
        self.page_limit = int(page_limit)
        self.current_page = 1

    def start_requests(self):
        if not self.keyword:
            self.logger.error('No keyword provided')
            return
        
        self.logger.info(f'Starting Tmall spider for keyword: {self.keyword}')
        
        url = f'https://list.tmall.com/search_product.htm?q={quote(self.keyword)}&type=p'
        
        yield scrapy.Request(
            url=url,
            callback=self.parse,
            meta={
                'keyword': self.keyword,
                'page': 1
            },
            dont_filter=True,
            headers={
                'Referer': 'https://www.tmall.com/',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            }
        )

    def parse(self, response):
        keyword = response.meta.get('keyword', self.keyword)
        current_page = response.meta.get('page', 1)
        
        self.logger.info(f'Parsing Tmall search results page {current_page}')
        
        products = response.css('div.product')
        
        if not products:
            products = response.css('div.item')
        
        if not products:
            products = response.css('li.product-item')
        
        for product in products:
            item = ProductItem()
            
            try:
                title_elem = product.css('p.productTitle a em::text').getall()
                if not title_elem:
                    title_elem = product.css('a.product-name em::text').getall()
                if not title_elem:
                    title_elem = product.css('div.photo a::attr(title)').getall()
                
                title = ''.join(title_elem).strip()
                if not title:
                    title = product.css('a.product-name::attr(title)').get() or ''
                    title = title.strip()
                
                price = product.css('p.productPrice em::text').get()
                if not price:
                    price = product.css('span.product-price em::text').get()
                if not price:
                    price = product.css('div.product-price em::text').get()
                
                sales_text = product.css('p.productStatus span em::text').get()
                if not sales_text:
                    sales_text = product.css('span.sale-num em::text').get()
                if not sales_text:
                    sales_text = product.css('div.sale-info span::text').get()
                
                sales = self._parse_sales(sales_text)
                
                shop = product.css('p.productShop a span::text').get()
                if not shop:
                    shop = product.css('a.shop-name::text').get()
                if not shop:
                    shop = product.css('div.shop-info a::text').get()
                
                shop_type = product.css('p.productShop a i::text').get()
                if not shop_type:
                    shop_type = product.css('a.shop-name i::text').get()
                
                product_url = product.css('p.productTitle a::attr(href)').get()
                if not product_url:
                    product_url = product.css('a.product-name::attr(href)').get()
                if not product_url:
                    product_url = product.css('div.photo a::attr(href)').get()
                
                if product_url:
                    if not product_url.startswith('http'):
                        if product_url.startswith('//'):
                            product_url = 'https:' + product_url
                        else:
                            product_url = 'https://detail.tmall.com' + product_url
                
                image_url = product.css('p.productImg a img::attr(src)').get()
                if not image_url:
                    image_url = product.css('a.product-img img::attr(src)').get()
                if not image_url:
                    image_url = product.css('div.photo a img::attr(data-ks-lazyload)').get()
                if not image_url:
                    image_url = product.css('div.photo a img::attr(src)').get()
                
                if image_url and not image_url.startswith('http'):
                    if image_url.startswith('//'):
                        image_url = 'https:' + image_url
                    else:
                        image_url = 'https:' + image_url
                
                product_id = self._extract_product_id(product_url)
                brand, model = self._extract_brand_and_model(title)
                
                item['title'] = title
                item['price'] = self._parse_price(price)
                item['original_price'] = None
                item['sales'] = sales
                item['shop'] = shop.strip() if shop else None
                item['shop_type'] = shop_type.strip() if shop_type else None
                item['product_url'] = product_url
                item['image_url'] = image_url
                item['platform'] = 'tmall'
                item['search_keyword'] = keyword
                item['brand'] = brand
                item['model'] = model
                item['crawl_time'] = datetime.now().isoformat()
                item['product_id'] = product_id
                
                if title:
                    self.logger.debug(f'Extracted product: {title[:50]}... Price: {price}')
                    yield item
                
            except Exception as e:
                self.logger.error(f'Error parsing product: {str(e)}')
                continue
        
        next_page = current_page + 1
        if next_page <= self.page_limit:
            next_url = f'https://list.tmall.com/search_product.htm?q={quote(keyword)}&type=p&s={(next_page - 1) * 60}'
            
            yield scrapy.Request(
                url=next_url,
                callback=self.parse,
                meta={
                    'keyword': keyword,
                    'page': next_page
                },
                dont_filter=True,
                headers={
                    'Referer': response.url,
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                }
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
            sales_text = sales_text.replace('+', '').strip()
            
            if '万' in sales_text:
                match = re.search(r'(\d+(?:\.\d+)?)', sales_text)
                if match:
                    return int(float(match.group(1)) * 10000)
            
            match = re.search(r'(\d+(?:\.\d+)?)', sales_text)
            if match:
                return int(float(match.group(1)))
            
            return 0
        except Exception:
            return 0

    def _extract_product_id(self, url):
        if not url:
            return None
        
        match = re.search(r'id=(\d+)', url)
        if match:
            return f'tmall_{match.group(1)}'
        
        match = re.search(r'/(\d+)\.htm', url)
        if match:
            return f'tmall_{match.group(1)}'
        
        return None

    def _extract_brand_and_model(self, title):
        if not title:
            return None, None
        
        brand_patterns = [
            r'^(华为|小米|苹果|Apple|三星|OPPO|vivo|荣耀|realme|一加|魅族|索尼|LG|联想|戴尔|华硕|惠普|宏碁|微软|ThinkPad)\s',
            r'【(华为|小米|苹果|Apple|三星|OPPO|vivo|荣耀|realme|一加)】',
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
