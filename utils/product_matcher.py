import re
import logging
from fuzzywuzzy import fuzz
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
from collections import defaultdict

logger = logging.getLogger(__name__)

@dataclass
class MatchedProduct:
    match_key: str
    products: List[Dict]
    brand: Optional[str]
    model: Optional[str]
    avg_price: float
    min_price: float
    max_price: float
    match_score: float

class ProductMatcher:
    def __init__(self, threshold: int = 70):
        self.threshold = threshold
        self.brand_variants = {
            'apple': ['apple', '苹果', 'iphone', 'ipad', 'macbook', 'mac'],
            'samsung': ['samsung', '三星', 'galaxy'],
            'huawei': ['huawei', '华为', 'honor', '荣耀'],
            'xiaomi': ['xiaomi', '小米', 'redmi', '红米', 'mi'],
            'oppo': ['oppo', '欧珀'],
            'vivo': ['vivo', '维沃'],
            'oneplus': ['oneplus', '一加'],
            'realme': ['realme', '真我'],
            'meizu': ['meizu', '魅族'],
            'sony': ['sony', '索尼'],
            'lenovo': ['lenovo', '联想', 'thinkpad'],
            'dell': ['dell', '戴尔'],
            'asus': ['asus', '华硕'],
            'hp': ['hp', '惠普', 'hewlett-packard'],
            'acer': ['acer', '宏碁', '宏基'],
            'microsoft': ['microsoft', '微软', 'surface'],
        }
        
        self.model_patterns = [
            r'(iphone\s*\d+[a-z]?(?:\s*(?:pro|max|mini|plus|se))?)',
            r'(mate\s*\d+[a-z]?(?:\s*(?:pro|rs|e|x))?)',
            r'(p\s*\d+[a-z]?(?:\s*(?:pro|plus|art))?)',
            r'(nova\s*\d+[a-z]?(?:\s*(?:pro|se|e))?)',
            r'(redmi\s+[a-z]+\s*\d+(?:\s*(?:pro|plus|turbo|extreme))?)',
            r'(mi\s*\d+[a-z]?(?:\s*(?:pro|ultra|lite))?)',
            r'(galaxy\s+[a-z]+\s*\d+(?:\s*(?:ultra|plus|fe|edge))?)',
            r'(find\s+[a-z]+\s*\d+(?:\s*(?:pro|neo))?)',
            r'(reno\s*\d+[a-z]?(?:\s*(?:pro|+))?)',
            r'(s\d+[a-z]?(?:\s*(?:pro|ultra|fe))?)',
            r'(a\d+[a-z]?(?:\s*(?:pro|s))?)',
            r'(k\d+[a-z]?(?:\s*(?:pro|e))?)',
            r'(note\s*\d+[a-z]?(?:\s*(?:pro|+|turbo))?)',
            r'(magic\s*\d+[a-z]?(?:\s*(?:pro|vs|ultimate))?)',
        ]

    def normalize_brand(self, brand: Optional[str]) -> Optional[str]:
        if not brand:
            return None
        
        brand_lower = brand.lower().strip()
        
        for main_brand, variants in self.brand_variants.items():
            if brand_lower in variants:
                return main_brand
        
        return brand_lower

    def normalize_model(self, model: Optional[str]) -> Optional[str]:
        if not model:
            return None
        
        model_lower = model.lower().strip()
        
        for pattern in self.model_patterns:
            match = re.search(pattern, model_lower)
            if match:
                return match.group(1).replace(' ', '')
        
        return model_lower.replace(' ', '')

    def extract_keywords(self, title: str) -> List[str]:
        if not title:
            return []
        
        title_lower = title.lower()
        
        title_clean = re.sub(r'[【\[（「].*?[】\]）」]', '', title_lower)
        title_clean = re.sub(r'[^\w\s\u4e00-\u9fff]', ' ', title_clean)
        
        keywords = []
        
        for pattern in self.model_patterns:
            matches = re.findall(pattern, title_clean)
            for match in matches:
                normalized = match.replace(' ', '')
                if normalized not in keywords:
                    keywords.append(normalized)
        
        words = re.findall(r'[\u4e00-\u9fff]+|[a-zA-Z]+|\d+', title_clean)
        
        for word in words:
            if len(word) >= 2 and word not in keywords:
                if not word.isdigit() or len(word) >= 3:
                    keywords.append(word.lower())
        
        return list(set(keywords))

    def calculate_title_similarity(self, title1: str, title2: str) -> float:
        if not title1 or not title2:
            return 0.0
        
        keywords1 = self.extract_keywords(title1)
        keywords2 = self.extract_keywords(title2)
        
        if not keywords1 or not keywords2:
            return fuzz.token_sort_ratio(title1, title2)
        
        common_keywords = set(keywords1) & set(keywords2)
        all_keywords = set(keywords1) | set(keywords2)
        
        if not all_keywords:
            return 0.0
        
        keyword_ratio = len(common_keywords) / len(all_keywords)
        
        fuzz_ratio = fuzz.token_sort_ratio(title1, title2) / 100.0
        
        model_pattern = '|'.join(self.model_patterns)
        has_model1 = bool(re.search(model_pattern, title1.lower()))
        has_model2 = bool(re.search(model_pattern, title2.lower()))
        
        if has_model1 and has_model2:
            model1 = self.normalize_model(title1)
            model2 = self.normalize_model(title2)
            if model1 and model2 and model1 == model2:
                return min(1.0, keyword_ratio * 0.5 + fuzz_ratio * 0.3 + 0.2)
        
        return keyword_ratio * 0.6 + fuzz_ratio * 0.4

    def calculate_brand_match(self, brand1: Optional[str], brand2: Optional[str]) -> float:
        if not brand1 or not brand2:
            return 0.5
        
        norm1 = self.normalize_brand(brand1)
        norm2 = self.normalize_brand(brand2)
        
        if norm1 == norm2:
            return 1.0
        
        for main_brand, variants in self.brand_variants.items():
            if (norm1 in variants and norm2 in variants) or \
               (norm1 == main_brand and norm2 in variants) or \
               (norm2 == main_brand and norm1 in variants):
                return 1.0
        
        return 0.0

    def calculate_model_match(self, model1: Optional[str], model2: Optional[str]) -> float:
        if not model1 or not model2:
            return 0.5
        
        norm1 = self.normalize_model(model1)
        norm2 = self.normalize_model(model2)
        
        if norm1 == norm2:
            return 1.0
        
        fuzz_ratio = fuzz.ratio(norm1, norm2) / 100.0
        
        return fuzz_ratio

    def calculate_total_score(self, product1: Dict, product2: Dict) -> float:
        title1 = product1.get('title', '')
        title2 = product2.get('title', '')
        
        brand1 = product1.get('brand')
        brand2 = product2.get('brand')
        
        model1 = product1.get('model')
        model2 = product2.get('model')
        
        title_similarity = self.calculate_title_similarity(title1, title2)
        brand_match = self.calculate_brand_match(brand1, brand2)
        model_match = self.calculate_model_match(model1, model2)
        
        weights = {
            'title': 0.5,
            'brand': 0.25,
            'model': 0.25
        }
        
        total_score = (
            title_similarity * weights['title'] +
            brand_match * weights['brand'] +
            model_match * weights['model']
        )
        
        return total_score * 100

    def match_products(self, products: List[Dict]) -> List[MatchedProduct]:
        if not products:
            return []
        
        matched_groups = []
        processed_indices = set()
        
        products_by_platform = defaultdict(list)
        for i, product in enumerate(products):
            platform = product.get('platform', 'unknown')
            products_by_platform[platform].append((i, product))
        
        for i, product1 in enumerate(products):
            if i in processed_indices:
                continue
            
            group = [product1]
            processed_indices.add(i)
            
            for j, product2 in enumerate(products):
                if j <= i or j in processed_indices:
                    continue
                
                score = self.calculate_total_score(product1, product2)
                
                if score >= self.threshold:
                    group.append(product2)
                    processed_indices.add(j)
            
            if len(group) > 0:
                matched_product = self._create_matched_product(group)
                matched_groups.append(matched_product)
        
        matched_groups.sort(key=lambda x: x.match_score, reverse=True)
        
        return matched_groups

    def _create_matched_product(self, products: List[Dict]) -> MatchedProduct:
        if not products:
            return MatchedProduct(
                match_key='',
                products=[],
                brand=None,
                model=None,
                avg_price=0,
                min_price=0,
                max_price=0,
                match_score=0
            )
        
        prices = [p.get('price') for p in products if p.get('price') is not None]
        
        if prices:
            avg_price = sum(prices) / len(prices)
            min_price = min(prices)
            max_price = max(prices)
        else:
            avg_price = 0
            min_price = 0
            max_price = 0
        
        brands = [self.normalize_brand(p.get('brand')) for p in products if p.get('brand')]
        brand = brands[0] if brands else None
        
        models = [self.normalize_model(p.get('model')) for p in products if p.get('model')]
        model = models[0] if models else None
        
        reference_product = products[0]
        title = reference_product.get('title', '')
        
        match_key_parts = []
        if brand:
            match_key_parts.append(brand)
        if model:
            match_key_parts.append(model)
        
        if not match_key_parts:
            keywords = self.extract_keywords(title)
            if keywords:
                match_key_parts = keywords[:2]
        
        match_key = '_'.join(match_key_parts) if match_key_parts else title[:20]
        
        if len(products) > 1:
            scores = []
            for i in range(len(products)):
                for j in range(i + 1, len(products)):
                    score = self.calculate_total_score(products[i], products[j])
                    scores.append(score)
            avg_score = sum(scores) / len(scores) if scores else 0
        else:
            avg_score = 100.0
        
        return MatchedProduct(
            match_key=match_key,
            products=products,
            brand=brand,
            model=model,
            avg_price=avg_price,
            min_price=min_price,
            max_price=max_price,
            match_score=avg_score
        )

    def find_best_match(self, product: Dict, candidates: List[Dict]) -> Tuple[Optional[Dict], float]:
        best_match = None
        best_score = 0.0
        
        for candidate in candidates:
            score = self.calculate_total_score(product, candidate)
            if score > best_score and score >= self.threshold:
                best_score = score
                best_match = candidate
        
        return best_match, best_score
