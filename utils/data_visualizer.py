import logging
from typing import List, Dict, Optional
from datetime import datetime, timedelta
from collections import defaultdict

logger = logging.getLogger(__name__)

class DataVisualizer:
    def __init__(self):
        pass

    def generate_price_comparison_chart_data(self, matched_groups: List[Dict]) -> Dict:
        if not matched_groups:
            return {
                'labels': [],
                'datasets': [],
                'title': '价格对比'
            }
        
        labels = []
        min_prices = []
        max_prices = []
        avg_prices = []
        
        for group in matched_groups[:10]:
            labels.append(group.get('match_key', '商品')[:15])
            min_prices.append(group.get('min_price', 0))
            max_prices.append(group.get('max_price', 0))
            avg_prices.append(group.get('avg_price', 0))
        
        return {
            'labels': labels,
            'datasets': [
                {
                    'label': '最低价格',
                    'data': min_prices,
                    'backgroundColor': 'rgba(25, 135, 84, 0.7)',
                    'borderColor': 'rgba(25, 135, 84, 1)',
                    'borderWidth': 1
                },
                {
                    'label': '平均价格',
                    'data': avg_prices,
                    'backgroundColor': 'rgba(13, 110, 253, 0.7)',
                    'borderColor': 'rgba(13, 110, 253, 1)',
                    'borderWidth': 1
                },
                {
                    'label': '最高价格',
                    'data': max_prices,
                    'backgroundColor': 'rgba(220, 53, 69, 0.7)',
                    'borderColor': 'rgba(220, 53, 69, 1)',
                    'borderWidth': 1
                }
            ],
            'title': '价格对比图表'
        }

    def generate_platform_distribution_chart(self, products: List[Dict]) -> Dict:
        if not products:
            return {
                'labels': [],
                'data': [],
                'title': '平台分布'
            }
        
        platform_counts = defaultdict(int)
        
        for product in products:
            platform = product.get('platform', 'unknown')
            platform_counts[platform] += 1
        
        platform_names = {
            'jd': '京东',
            'tmall': '天猫',
            'unknown': '未知'
        }
        
        labels = []
        data = []
        
        for platform, count in platform_counts.items():
            labels.append(platform_names.get(platform, platform))
            data.append(count)
        
        return {
            'labels': labels,
            'data': data,
            'datasets': [{
                'data': data,
                'backgroundColor': [
                    'rgba(228, 57, 60, 0.7)',
                    'rgba(255, 0, 54, 0.7)',
                    'rgba(108, 117, 125, 0.7)'
                ],
                'borderColor': [
                    'rgba(228, 57, 60, 1)',
                    'rgba(255, 0, 54, 1)',
                    'rgba(108, 117, 125, 1)'
                ],
                'borderWidth': 1
            }],
            'title': '平台分布'
        }

    def generate_price_history_chart_data(self, price_history: List[Dict]) -> Dict:
        if not price_history:
            return {
                'labels': [],
                'data': [],
                'title': '价格历史趋势',
                'min_price': 0,
                'max_price': 0,
                'current_price': 0
            }
        
        sorted_history = sorted(price_history, key=lambda x: x.get('price_date', ''))
        
        labels = []
        prices = []
        price_values = []
        
        for item in sorted_history:
            labels.append(item.get('price_date', ''))
            price = item.get('price', 0)
            prices.append(price)
            if price > 0:
                price_values.append(price)
        
        min_price = min(price_values) if price_values else 0
        max_price = max(price_values) if price_values else 0
        current_price = prices[-1] if prices else 0
        
        return {
            'labels': labels,
            'data': prices,
            'datasets': [{
                'label': '价格 (¥)',
                'data': prices,
                'fill': True,
                'backgroundColor': 'rgba(13, 110, 253, 0.1)',
                'borderColor': 'rgba(13, 110, 253, 1)',
                'borderWidth': 2,
                'tension': 0.3,
                'pointRadius': 4,
                'pointHoverRadius': 6
            }],
            'title': '价格历史趋势',
            'min_price': min_price,
            'max_price': max_price,
            'current_price': current_price,
            'price_change': self._calculate_price_change(prices)
        }

    def _calculate_price_change(self, prices: List[float]) -> Dict:
        if len(prices) < 2:
            return {
                'change': 0,
                'percent': 0,
                'direction': 'stable'
            }
        
        old_price = prices[0]
        new_price = prices[-1]
        
        if old_price == 0:
            return {
                'change': 0,
                'percent': 0,
                'direction': 'stable'
            }
        
        change = new_price - old_price
        percent = (change / old_price) * 100
        
        direction = 'up' if change > 0 else 'down' if change < 0 else 'stable'
        
        return {
            'change': change,
            'percent': percent,
            'direction': direction
        }

    def generate_price_table_data(self, matched_groups: List[Dict]) -> List[Dict]:
        if not matched_groups:
            return []
        
        table_data = []
        
        for group in matched_groups:
            products = group.get('products', [])
            
            if not products:
                continue
            
            min_price = group.get('min_price', 0)
            max_price = group.get('max_price', 0)
            
            if min_price > 0 and max_price > 0:
                price_diff = ((max_price - min_price) / min_price) * 100
            else:
                price_diff = 0
            
            platforms = list(set([p.get('platform') for p in products if p.get('platform')]))
            
            table_data.append({
                'match_key': group.get('match_key', '未知商品'),
                'brand': group.get('brand'),
                'model': group.get('model'),
                'min_price': min_price,
                'max_price': max_price,
                'avg_price': group.get('avg_price', 0),
                'price_diff_percent': price_diff,
                'platforms': platforms,
                'platform_count': len(platforms),
                'product_count': len(products),
                'products': products
            })
        
        return sorted(table_data, key=lambda x: x['price_diff_percent'], reverse=True)

    def generate_sales_comparison_chart(self, products: List[Dict]) -> Dict:
        if not products:
            return {
                'labels': [],
                'datasets': [],
                'title': '销量对比'
            }
        
        platform_sales = defaultdict(int)
        platform_prices = defaultdict(list)
        
        for product in products:
            platform = product.get('platform', 'unknown')
            sales = product.get('sales', 0)
            price = product.get('price')
            
            platform_sales[platform] += sales
            if price:
                platform_prices[platform].append(price)
        
        platform_names = {
            'jd': '京东',
            'tmall': '天猫',
            'unknown': '未知'
        }
        
        labels = []
        sales_data = []
        avg_price_data = []
        
        for platform in platform_sales.keys():
            labels.append(platform_names.get(platform, platform))
            sales_data.append(platform_sales[platform])
            
            prices = platform_prices.get(platform, [])
            avg_price = sum(prices) / len(prices) if prices else 0
            avg_price_data.append(avg_price)
        
        return {
            'labels': labels,
            'datasets': [
                {
                    'label': '总销量',
                    'data': sales_data,
                    'backgroundColor': 'rgba(13, 110, 253, 0.7)',
                    'borderColor': 'rgba(13, 110, 253, 1)',
                    'borderWidth': 1,
                    'yAxisID': 'y'
                },
                {
                    'label': '平均价格',
                    'data': avg_price_data,
                    'backgroundColor': 'rgba(255, 193, 7, 0.7)',
                    'borderColor': 'rgba(255, 193, 7, 1)',
                    'borderWidth': 1,
                    'yAxisID': 'y1'
                }
            ],
            'title': '销量与价格对比'
        }

    def generate_price_drop_alert_data(self, price_history: List[Dict], target_price: float = None) -> Dict:
        if not price_history:
            return {
                'has_drop': False,
                'drop_amount': 0,
                'drop_percent': 0,
                'current_price': 0,
                'target_reached': False
            }
        
        sorted_history = sorted(price_history, key=lambda x: x.get('price_date', ''))
        
        if len(sorted_history) < 2:
            current_price = sorted_history[0].get('price', 0) if sorted_history else 0
            return {
                'has_drop': False,
                'drop_amount': 0,
                'drop_percent': 0,
                'current_price': current_price,
                'target_reached': target_price and current_price <= target_price if target_price else False
            }
        
        oldest_price = sorted_history[0].get('price', 0)
        current_price = sorted_history[-1].get('price', 0)
        
        drop_amount = oldest_price - current_price
        drop_percent = (drop_amount / oldest_price) * 100 if oldest_price > 0 else 0
        
        has_drop = drop_amount > 0
        target_reached = target_price and current_price <= target_price if target_price else False
        
        return {
            'has_drop': has_drop,
            'drop_amount': drop_amount,
            'drop_percent': drop_percent,
            'current_price': current_price,
            'oldest_price': oldest_price,
            'target_reached': target_reached,
            'target_price': target_price
        }
