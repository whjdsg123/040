import scrapy

class ProductItem(scrapy.Item):
    title = scrapy.Field()
    price = scrapy.Field()
    original_price = scrapy.Field()
    sales = scrapy.Field()
    shop = scrapy.Field()
    shop_type = scrapy.Field()
    product_url = scrapy.Field()
    image_url = scrapy.Field()
    platform = scrapy.Field()
    search_keyword = scrapy.Field()
    brand = scrapy.Field()
    model = scrapy.Field()
    crawl_time = scrapy.Field()
    product_id = scrapy.Field()

class PriceHistoryItem(scrapy.Item):
    product_id = scrapy.Field()
    platform = scrapy.Field()
    price = scrapy.Field()
    price_date = scrapy.Field()
    crawl_time = scrapy.Field()
