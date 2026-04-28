import schedule
import time
import logging
import threading
from datetime import datetime
from typing import List, Dict, Optional
import pymongo
from config import Config

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(name)s] %(levelname)s: %(message)s'
)
logger = logging.getLogger(__name__)

class PriceScheduler:
    def __init__(self):
        self.mongo_client = None
        self.mongo_db = None
        self._running = False
        self._thread = None

    def connect_db(self):
        try:
            mongo_settings = Config.MONGODB_SETTINGS
            self.mongo_client = pymongo.MongoClient(mongo_settings.get('host'))
            self.mongo_db = self.mongo_client[mongo_settings.get('db')]
            logger.info('Connected to MongoDB for scheduler')
        except Exception as e:
            logger.error(f'Failed to connect to MongoDB: {str(e)}')
            raise

    def get_watched_products(self) -> List[Dict]:
        if not self.mongo_db:
            return []
        
        try:
            watched_cursor = self.mongo_db['watched_products'].find()
            watched = list(watched_cursor)
            
            product_ids = [w.get('product_id') for w in watched if w.get('product_id')]
            
            if not product_ids:
                return []
            
            products_cursor = self.mongo_db['products'].find({
                'product_id': {'$in': product_ids}
            })
            
            products_dict = {p.get('product_id'): p for p in products_cursor}
            
            result = []
            for item in watched:
                product = products_dict.get(item.get('product_id'))
                if product:
                    result.append({
                        'watch_item': item,
                        'product': product
                    })
            
            return result
        except Exception as e:
            logger.error(f'Error getting watched products: {str(e)}')
            return []

    def update_price_history(self, product_id: str, price: float):
        if not self.mongo_db:
            return
        
        try:
            today = datetime.now().strftime('%Y-%m-%d')
            
            existing = self.mongo_db['price_history'].find_one({
                'product_id': product_id,
                'price_date': today
            })
            
            if existing:
                self.mongo_db['price_history'].update_one(
                    {'_id': existing['_id']},
                    {'$set': {
                        'price': price,
                        'updated_at': datetime.now()
                    }}
                )
            else:
                self.mongo_db['price_history'].insert_one({
                    'product_id': product_id,
                    'price': price,
                    'price_date': today,
                    'created_at': datetime.now()
                })
            
            logger.info(f'Updated price history for product {product_id}: {price}')
        except Exception as e:
            logger.error(f'Error updating price history: {str(e)}')

    def check_price_alerts(self, watch_item: Dict, current_price: float) -> Optional[Dict]:
        target_price = watch_item.get('target_price')
        
        if target_price and current_price:
            if current_price <= target_price:
                return {
                    'type': 'target_reached',
                    'product_id': watch_item.get('product_id'),
                    'current_price': current_price,
                    'target_price': target_price,
                    'message': f'价格已达到目标价 ¥{target_price}'
                }
        
        return None

    def refresh_watched_prices(self):
        logger.info('Starting scheduled price refresh for watched products...')
        
        if not self.mongo_db:
            try:
                self.connect_db()
            except Exception:
                logger.error('Cannot refresh prices: Database connection failed')
                return
        
        watched_products = self.get_watched_products()
        
        if not watched_products:
            logger.info('No watched products to refresh')
            return
        
        logger.info(f'Found {len(watched_products)} watched products to refresh')
        
        for item in watched_products:
            watch_item = item.get('watch_item', {})
            product = item.get('product', {})
            
            product_id = product.get('product_id')
            current_price = product.get('price')
            
            if not product_id:
                continue
            
            if current_price is not None:
                self.update_price_history(product_id, current_price)
                
                alert = self.check_price_alerts(watch_item, current_price)
                if alert:
                    logger.info(f'Price alert: {alert["message"]}')
                    
                    try:
                        self.mongo_db['price_alerts'].insert_one({
                            **alert,
                            'created_at': datetime.now(),
                            'read': False
                        })
                    except Exception as e:
                        logger.error(f'Error creating price alert: {str(e)}')
            
            time.sleep(1)
        
        logger.info('Scheduled price refresh completed')

    def run(self):
        self._running = True
        
        schedule_time = Config.SCHEDULE_TIME
        logger.info(f'Scheduling daily price refresh at {schedule_time}')
        
        schedule.every().day.at(schedule_time).do(self.refresh_watched_prices)
        
        schedule.every().hour.do(self._check_connection)
        
        while self._running:
            schedule.run_pending()
            time.sleep(60)

    def _check_connection(self):
        if not self.mongo_db:
            try:
                self.connect_db()
            except Exception as e:
                logger.warning(f'Database connection check failed: {str(e)}')

    def start(self):
        if self._running:
            logger.warning('Scheduler is already running')
            return
        
        try:
            self.connect_db()
        except Exception as e:
            logger.error(f'Failed to start scheduler: {str(e)}')
            return
        
        self._thread = threading.Thread(target=self.run, daemon=True)
        self._thread.start()
        logger.info('Scheduler started')

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=10)
        logger.info('Scheduler stopped')


def run_scheduler():
    scheduler = PriceScheduler()
    scheduler.start()
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info('Received interrupt signal, stopping scheduler...')
        scheduler.stop()


if __name__ == '__main__':
    run_scheduler()
