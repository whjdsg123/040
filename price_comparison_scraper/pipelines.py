import logging
import pymongo
from datetime import datetime
from itemadapter import ItemAdapter
from price_comparison_scraper.items import ProductItem, PriceHistoryItem

logger = logging.getLogger(__name__)

class MongoDBPipeline:
    def __init__(self, mongo_uri, mongo_db):
        self.mongo_uri = mongo_uri
        self.mongo_db = mongo_db
        self.client = None
        self.db = None

    @classmethod
    def from_crawler(cls, crawler):
        return cls(
            mongo_uri=crawler.settings.get('MONGODB_URI', 'mongodb://localhost:27017/'),
            mongo_db=crawler.settings.get('MONGODB_DB', 'price_comparison')
        )

    def open_spider(self, spider):
        logger.info(f'Connecting to MongoDB: {self.mongo_uri}')
        self.client = pymongo.MongoClient(self.mongo_uri)
        self.db = self.client[self.mongo_db]
        
        self._ensure_indexes()
        
        logger.info('MongoDB connection established')

    def close_spider(self, spider):
        if self.client:
            self.client.close()
            logger.info('MongoDB connection closed')

    def process_item(self, item, spider):
        if isinstance(item, ProductItem):
            return self._process_product_item(item, spider)
        elif isinstance(item, PriceHistoryItem):
            return self._process_price_history_item(item, spider)
        return item

    def _process_product_item(self, item, spider):
        adapter = ItemAdapter(item)
        collection = self.db['products']
        
        product_data = dict(adapter)
        product_data['updated_at'] = datetime.now()
        
        query = {}
        if product_data.get('product_id'):
            query['product_id'] = product_data['product_id']
        elif product_data.get('product_url'):
            query['product_url'] = product_data['product_url']
        
        if query:
            existing = collection.find_one(query)
            
            if existing:
                old_price = existing.get('price')
                new_price = product_data.get('price')
                
                update_data = {
                    '$set': {
                        'title': product_data.get('title'),
                        'price': product_data.get('price'),
                        'original_price': product_data.get('original_price'),
                        'sales': product_data.get('sales'),
                        'shop': product_data.get('shop'),
                        'shop_type': product_data.get('shop_type'),
                        'image_url': product_data.get('image_url'),
                        'brand': product_data.get('brand'),
                        'model': product_data.get('model'),
                        'crawl_time': product_data.get('crawl_time'),
                        'updated_at': datetime.now(),
                    },
                    '$setOnInsert': {
                        'created_at': datetime.now(),
                        'search_keyword': product_data.get('search_keyword'),
                        'platform': product_data.get('platform'),
                        'product_url': product_data.get('product_url'),
                        'product_id': product_data.get('product_id'),
                    }
                }
                
                result = collection.update_one({'_id': existing['_id']}, update_data)
                
                if old_price != new_price and new_price is not None:
                    self._add_price_history(existing, new_price, product_data.get('crawl_time'))
                    logger.info(f'Price changed for product: {product_data.get("title", "Unknown")[:50]}... Old: {old_price}, New: {new_price}')
                
                logger.debug(f'Updated product in MongoDB: {product_data.get("title", "Unknown")[:50]}...')
            else:
                product_data['created_at'] = datetime.now()
                result = collection.insert_one(product_data)
                logger.debug(f'Inserted product into MongoDB: {product_data.get("title", "Unknown")[:50]}...')
                
                if product_data.get('price') is not None:
                    self._add_price_history(product_data, product_data.get('price'), product_data.get('crawl_time'))
        else:
            logger.warning('No unique identifier found for product, skipping')
        
        return item

    def _process_price_history_item(self, item, spider):
        adapter = ItemAdapter(item)
        collection = self.db['price_history']
        
        history_data = dict(adapter)
        history_data['created_at'] = datetime.now()
        
        result = collection.insert_one(history_data)
        logger.debug(f'Inserted price history: {history_data.get("product_id")} - {history_data.get("price")}')
        
        return item

    def _add_price_history(self, product, price, crawl_time):
        if not price:
            return
        
        history_collection = self.db['price_history']
        
        history_data = {
            'product_id': product.get('product_id'),
            'platform': product.get('platform'),
            'price': price,
            'price_date': datetime.now().strftime('%Y-%m-%d'),
            'crawl_time': crawl_time or datetime.now().isoformat(),
            'created_at': datetime.now(),
        }
        
        existing = history_collection.find_one({
            'product_id': product.get('product_id'),
            'price_date': history_data['price_date']
        })
        
        if not existing:
            history_collection.insert_one(history_data)
            logger.debug(f'Added price history for {product.get("product_id")}: {price}')

    def _ensure_indexes(self):
        try:
            self.db['products'].create_index([('product_id', pymongo.ASCENDING)], unique=True, sparse=True)
            self.db['products'].create_index([('product_url', pymongo.ASCENDING)], unique=True, sparse=True)
            self.db['products'].create_index([('search_keyword', pymongo.ASCENDING)])
            self.db['products'].create_index([('platform', pymongo.ASCENDING)])
            self.db['products'].create_index([('brand', pymongo.ASCENDING)])
            self.db['products'].create_index([('created_at', pymongo.DESCENDING)])
            
            self.db['price_history'].create_index([('product_id', pymongo.ASCENDING), ('price_date', pymongo.ASCENDING)], unique=True)
            self.db['price_history'].create_index([('product_id', pymongo.ASCENDING)])
            self.db['price_history'].create_index([('price_date', pymongo.DESCENDING)])
            self.db['price_history'].create_index([('created_at', pymongo.DESCENDING)])
            
            logger.info('Database indexes created successfully')
        except Exception as e:
            logger.error(f'Error creating indexes: {str(e)}')


class PriceHistoryPipeline:
    def __init__(self, mongo_uri, mongo_db):
        self.mongo_uri = mongo_uri
        self.mongo_db = mongo_db
        self.client = None
        self.db = None

    @classmethod
    def from_crawler(cls, crawler):
        return cls(
            mongo_uri=crawler.settings.get('MONGODB_URI', 'mongodb://localhost:27017/'),
            mongo_db=crawler.settings.get('MONGODB_DB', 'price_comparison')
        )

    def open_spider(self, spider):
        self.client = pymongo.MongoClient(self.mongo_uri)
        self.db = self.client[self.mongo_db]

    def close_spider(self, spider):
        if self.client:
            self.client.close()

    def process_item(self, item, spider):
        return item
