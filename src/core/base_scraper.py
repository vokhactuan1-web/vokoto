#!/usr/bin/env python
# -*- coding: utf-8 -*-

import logging
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
from selenium.webdriver.remote.webdriver import WebDriver
from src.io.cache_handler import CacheHandler

logger = logging.getLogger('TikTokScraper')


class BaseScraper(ABC):
    """
    Base class cho tất cả scraper với tích hợp cache tự động
    
    Attributes:
        config: Dictionary chứa cấu hình scraper
        cache_handler: CacheHandler instance để quản lý cache
        driver: WebDriver instance (có thể là shared driver)
        is_shared_driver: Flag cho biết driver có phải shared không
    """
    
    def __init__(
        self, 
        config: Dict[str, Any], 
        cache_file: Optional[str] = 'output/cache.json', 
        shared_driver: Optional[WebDriver] = None
    ) -> None:
        """
        Khởi tạo BaseScraper
        
        Args:
            config: Dictionary cấu hình scraper
            cache_file: Đường dẫn file cache (optional)
            shared_driver: Shared WebDriver instance (optional)
        """
        if not isinstance(config, dict):
            raise ValueError("Config phải là dictionary")
        
        self.config = config
        self.cache_handler = CacheHandler(cache_file)
        self.driver: Optional[WebDriver] = shared_driver
        self.is_shared_driver = shared_driver is not None
        logger.info(
            f"Khởi tạo {self.__class__.__name__}" + 
            (" với shared driver" if self.is_shared_driver else "")
        )
    
    @abstractmethod
    def _setup_driver(self) -> None:
        """
        Thiết lập driver - mỗi scraper cần implement
        
        Raises:
            NotImplementedError: Nếu method chưa được implement
        """
        raise NotImplementedError("Subclass must implement _setup_driver")
    
    @abstractmethod
    def scrape_product(
        self, 
        url: str, 
        fields_to_scrape: Optional[List[str]] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Scrape sản phẩm từ URL - mỗi scraper cần implement
        
        Args:
            url: URL sản phẩm cần scrape
            fields_to_scrape: Danh sách fields cần scrape (None = scrape tất cả)
        
        Returns:
            Dictionary chứa thông tin sản phẩm hoặc None nếu thất bại
            
        Raises:
            NotImplementedError: Nếu method chưa được implement
        """
        raise NotImplementedError("Subclass must implement scrape_product")
    
    def scrape_with_cache(
        self, 
        url: str, 
        force_refresh: bool = False,
        fields_to_scrape: Optional[List[str]] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Scrape với cache tự động
        
        Args:
            url: URL sản phẩm cần scrape
            force_refresh: Nếu True, bỏ qua cache và scrape mới
            fields_to_scrape: Danh sách fields cần scrape (None = scrape tất cả)
        
        Returns:
            Dictionary chứa thông tin sản phẩm hoặc None nếu thất bại
        """
        if not isinstance(url, str) or not url.strip():
            logger.warning(f"URL không hợp lệ: {url}")
            return None
        
        # Kiểm tra cache
        if not force_refresh and self.cache_handler.is_cached(url):
            logger.info(f"💾 Sử dụng cache cho: {url[:50]}...")
            cached_item = self.cache_handler.get_cached_data(url)
            if cached_item:
                return cached_item.get('product_data')
        
        # Scrape mới
        logger.info(f"🔍 Scraping mới: {url[:50]}...")
        try:
            product_data = self.scrape_product(url, fields_to_scrape=fields_to_scrape)
            
            # Lưu cache
            if product_data and product_data.get('name'):
                self.cache_handler.add_to_cache(url, product_data)
            
            return product_data
        except Exception as e:
            logger.error(f"Lỗi khi scrape {url}: {str(e)}")
            return None
    
    def clear_cache(self) -> None:
        """
        Xóa cache
        
        Handles exceptions gracefully để không crash khi cleanup
        """
        try:
            self.cache_handler.clear_cache()
            logger.info("✅ Đã xóa cache")
        except Exception as e:
            logger.error(f"Lỗi khi xóa cache: {str(e)}")
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """
        Lấy thống kê cache
        
        Returns:
            Dictionary chứa thống kê cache
        """
        try:
            return self.cache_handler.get_cache_stats()
        except Exception as e:
            logger.error(f"Lỗi khi lấy cache stats: {str(e)}")
            return {}
    
    @abstractmethod
    def close(self) -> None:
        """
        Đóng driver - mỗi scraper cần implement
        
        Raises:
            NotImplementedError: Nếu method chưa được implement
        """
        raise NotImplementedError("Subclass must implement close")
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

