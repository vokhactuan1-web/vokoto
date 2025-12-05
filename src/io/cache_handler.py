import json
import os
import logging
from datetime import datetime
import hashlib

logger = logging.getLogger('TikTokScraper')

class CacheHandler:
    """Class xử lý cache để lưu trữ links đã scrape"""
    
    def __init__(self, cache_file='output/cache.json'):
        """
        Khởi tạo Cache Handler
        
        Args:
            cache_file: Đường dẫn file cache (None để tắt cache)
        """
        self.cache_file = cache_file
        self.cache = {}
        if cache_file is not None:
            self._load_cache()
        else:
            logger.info("Cache đã được tắt")
    
    def _load_cache(self):
        """Load cache từ file"""
        if self.cache_file is None:
            return
        try:
            if os.path.exists(self.cache_file):
                with open(self.cache_file, 'r', encoding='utf-8') as f:
                    self.cache = json.load(f)
                logger.info(f"Đã load cache: {len(self.cache)} links đã xử lý")
            else:
                self.cache = {}
                logger.info("Tạo cache mới")
        except Exception as e:
            logger.error(f"Lỗi khi load cache: {str(e)}")
            self.cache = {}
    
    def _save_cache(self):
        """Lưu cache vào file"""
        if self.cache_file is None:
            return
        try:
            # Tạo thư mục nếu chưa có
            os.makedirs(os.path.dirname(self.cache_file), exist_ok=True)
            
            with open(self.cache_file, 'w', encoding='utf-8') as f:
                json.dump(self.cache, f, ensure_ascii=False, indent=2)
            
            logger.info(f"Đã lưu cache: {len(self.cache)} links")
        except Exception as e:
            logger.error(f"Lỗi khi lưu cache: {str(e)}")
    
    def _get_url_hash(self, url):
        """
        Tạo hash từ URL để làm key
        
        Args:
            url: URL cần hash
            
        Returns:
            str: Hash string
        """
        return hashlib.md5(url.encode('utf-8')).hexdigest()
    
    def is_cached(self, url):
        """
        Kiểm tra URL đã được cache chưa
        
        Args:
            url: URL cần kiểm tra
            
        Returns:
            bool: True nếu đã cache (False nếu cache bị tắt)
        """
        if self.cache_file is None:
            return False
        url_hash = self._get_url_hash(url)
        return url_hash in self.cache
    
    def get_cached_data(self, url):
        """
        Lấy dữ liệu đã cache
        
        Args:
            url: URL cần lấy dữ liệu
            
        Returns:
            dict: Dữ liệu sản phẩm hoặc None
        """
        url_hash = self._get_url_hash(url)
        return self.cache.get(url_hash)
    
    def add_to_cache(self, url, product_data):
        """
        Thêm URL và dữ liệu vào cache
        
        Args:
            url: URL sản phẩm
            product_data: Dữ liệu sản phẩm
        """
        if self.cache_file is None:
            return
        url_hash = self._get_url_hash(url)
        
        self.cache[url_hash] = {
            'url': url,
            'product_data': product_data,
            'cached_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        
        # Lưu cache ngay lập tức
        self._save_cache()
        
        logger.info(f"Đã cache URL: {url[:50]}...")
    
    def clear_cache(self):
        """Xóa toàn bộ cache"""
        if self.cache_file is None:
            return
        self.cache = {}
        self._save_cache()
        logger.info("Đã xóa toàn bộ cache")
    
    def remove_from_cache(self, url):
        """
        Xóa URL khỏi cache
        
        Args:
            url: URL cần xóa
        """
        if self.cache_file is None:
            return
        url_hash = self._get_url_hash(url)
        if url_hash in self.cache:
            del self.cache[url_hash]
            self._save_cache()
            logger.info(f"Đã xóa khỏi cache: {url[:50]}...")
    
    def get_cache_stats(self):
        """
        Lấy thống kê cache
        
        Returns:
            dict: Thống kê
        """
        return {
            'total_cached': len(self.cache),
            'cache_file': self.cache_file,
            'cache_size_kb': os.path.getsize(self.cache_file) / 1024 if os.path.exists(self.cache_file) else 0
        }

