#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Scraper Factory - Factory Pattern để tạo scraper phù hợp
"""

import logging
from typing import Dict, Any, Optional, Type
from src.core.platform_detector import PlatformDetector
from src.core.base_scraper import BaseScraper

logger = logging.getLogger('TikTokScraper')


class ScraperFactory:
    """Factory class để tạo scraper cho từng platform"""

    # Registry để đăng ký scrapers
    _scrapers = {}

    @classmethod
    def register_scraper(cls, platform: str, scraper_class: Type[BaseScraper]) -> None:
        """
        Đăng ký scraper class cho platform

        Args:
            platform: Tên platform
            scraper_class: Class của scraper (phải kế thừa BaseScraper)
            
        Raises:
            ValueError: Nếu scraper_class không hợp lệ
        """
        if not isinstance(platform, str) or not platform.strip():
            raise ValueError(f"Platform name không hợp lệ: {platform}")
        
        if not isinstance(scraper_class, type) or not issubclass(scraper_class, BaseScraper):
            raise ValueError(f"{scraper_class} phải là class kế thừa BaseScraper")

        cls._scrapers[platform.lower()] = scraper_class
        logger.info(f"Đã đăng ký scraper cho platform: {platform}")

    @classmethod
    def create_scraper(cls, url: str, config: Dict[str, Any],
                       cache_file: Optional[str] = None,
                       shared_driver=None) -> Optional[BaseScraper]:
        """
        Tạo scraper phù hợp dựa trên URL

        Args:
            url: URL sản phẩm
            config: Config dictionary
            cache_file: Đường dẫn file cache (optional)
            shared_driver: Shared WebDriver instance (optional)

        Returns:
            BaseScraper instance hoặc None nếu không tìm thấy
            
        Raises:
            LookupError: Nếu platform không được hỗ trợ
            RuntimeError: Nếu không thể khởi tạo scraper
        """
        if not isinstance(url, str) or not url.strip():
            raise ValueError("URL không hợp lệ")
        
        if not isinstance(config, dict):
            raise ValueError("Config phải là dictionary")
        
        # Detect platform
        platform = PlatformDetector.detect(url)

        if not platform:
            logger.warning(f"Không nhận diện được platform từ URL: {url}")
            raise LookupError(f"Không nhận diện được platform từ URL: {url}")

        # Lấy scraper class
        scraper_class = cls._scrapers.get(platform.lower())

        if not scraper_class:
            supported = list(cls._scrapers.keys())
            logger.warning(f"Chưa có scraper cho platform: {platform}")
            logger.info(f"Platforms được hỗ trợ: {supported}")
            raise LookupError(
                f"Platform '{platform}' không được hỗ trợ. "
                f"Platforms được hỗ trợ: {supported}"
            )

        # Tạo cache file name theo platform
        if cache_file is None:
            cache_file = f'output/{platform}_cache.json'

        # Tạo instance
        try:
            scraper = scraper_class(config, cache_file, shared_driver=shared_driver)
            logger.info(f"✅ Đã tạo {platform} scraper")
            return scraper
        except Exception as e:
            error_msg = f"Lỗi khi tạo {platform} scraper: {str(e)}"
            logger.error(f"❌ {error_msg}")
            raise RuntimeError(error_msg) from e

    @classmethod
    def create_scraper_by_platform(cls, platform: str, config: Dict[str, Any],
                                   cache_file: Optional[str] = None,
                                   shared_driver=None) -> Optional[BaseScraper]:
        """
        Tạo scraper theo tên platform

        Args:
            platform: Tên platform (tiktok, etsy, shopee...)
            config: Config dictionary
            cache_file: Đường dẫn file cache (optional)
            shared_driver: Shared WebDriver instance (optional)

        Returns:
            BaseScraper instance hoặc None
            
        Raises:
            LookupError: Nếu platform không được hỗ trợ
            RuntimeError: Nếu không thể khởi tạo scraper
        """
        if not isinstance(platform, str) or not platform.strip():
            raise ValueError(f"Platform name không hợp lệ: {platform}")
        
        if not isinstance(config, dict):
            raise ValueError("Config phải là dictionary")
        
        scraper_class = cls._scrapers.get(platform.lower())

        if not scraper_class:
            supported = list(cls._scrapers.keys())
            logger.warning(f"Chưa có scraper cho platform: {platform}")
            raise LookupError(
                f"Platform '{platform}' không được hỗ trợ. "
                f"Platforms được hỗ trợ: {supported}"
            )

        if cache_file is None:
            cache_file = f'output/{platform}_cache.json'

        try:
            scraper = scraper_class(config, cache_file, shared_driver=shared_driver)
            logger.info(f"✅ Đã tạo {platform} scraper")
            return scraper
        except Exception as e:
            error_msg = f"Lỗi khi tạo {platform} scraper: {str(e)}"
            logger.error(f"❌ {error_msg}")
            raise RuntimeError(error_msg) from e

    @classmethod
    def get_registered_scrapers(cls) -> list[str]:
        """
        Lấy danh sách platforms đã đăng ký scraper

        Returns:
            list[str]: Danh sách platform names
        """
        return list(cls._scrapers.keys())

    @classmethod
    def is_platform_supported(cls, platform: str) -> bool:
        """
        Kiểm tra platform có được hỗ trợ không

        Args:
            platform: Tên platform

        Returns:
            bool: True nếu có scraper
        """
        if not isinstance(platform, str):
            return False
        return platform.lower() in cls._scrapers


# Auto-import và đăng ký scrapers
def auto_register_scrapers() -> None:
    """
    Tự động import và đăng ký tất cả scrapers
    
    Handles ImportError gracefully để không làm crash app nếu một scraper không có
    """
    scrapers_to_register = [
        ('tiktok', 'src.scrapers.tiktok_shop_scraper', 'TikTokShopScraper'),
        ('etsy', 'src.scrapers.etsy_scraper', 'EtsyScraper'),
        # ('shopee', 'src.scrapers.shopee_scraper', 'ShopeeScraper'),
        # ('lazada', 'src.scrapers.lazada_scraper', 'LazadaScraper'),
    ]
    
    for platform, module_path, class_name in scrapers_to_register:
        try:
            module = __import__(module_path, fromlist=[class_name])
            scraper_class = getattr(module, class_name)
            ScraperFactory.register_scraper(platform, scraper_class)
        except ImportError as e:
            logger.warning(f"Không thể import {platform} scraper: {e}")
        except AttributeError as e:
            logger.warning(f"Không tìm thấy class {class_name} trong {module_path}: {e}")
        except Exception as e:
            logger.error(f"Lỗi khi đăng ký {platform} scraper: {e}")


# Auto-register khi module được import
auto_register_scrapers()

