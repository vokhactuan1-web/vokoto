#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Platform Detector - Tự động nhận diện platform từ URL
"""

import re
import logging
from typing import Optional
from urllib.parse import urlparse

logger = logging.getLogger('TikTokScraper')


class PlatformDetector:
    """Detect platform từ URL"""

    # Mapping domain patterns -> platform names
    PLATFORM_PATTERNS = {
        'tiktok': [
            r'tiktok\.com',
            r'shop\.tiktok\.com',
        ],
        'etsy': [
            r'etsy\.com',
            r'www\.etsy\.com',
        ],
        'shopee': [
            r'shopee\.vn',
            r'shopee\.com',
            r'shopee\.sg',
        ],
        'lazada': [
            r'lazada\.vn',
            r'lazada\.com',
            r'lazada\.sg',
        ],
        'amazon': [
            r'amazon\.com',
            r'amazon\.vn',
            r'www\.amazon\.com',
        ],
        'ebay': [
            r'ebay\.com',
            r'www\.ebay\.com',
        ]
    }

    @classmethod
    def detect(cls, url: str) -> Optional[str]:
        """
        Phát hiện platform từ URL

        Args:
            url: URL cần phát hiện

        Returns:
            str: Tên platform (tiktok, etsy, shopee...) hoặc None nếu không phát hiện được
            
        Raises:
            ValueError: Nếu URL không hợp lệ
            RuntimeError: Nếu có lỗi trong quá trình phát hiện platform
        """
        if not isinstance(url, str) or not url.strip():
            raise ValueError(f"URL không hợp lệ: {url}")
        
        try:
            # Parse URL
            parsed = urlparse(url)
            domain = parsed.netloc.lower()

            if not domain:
                logger.warning(f"Không thể parse domain từ URL: {url}")
                return None

            # Loại bỏ www. nếu có
            domain = domain.replace('www.', '')

            # Kiểm tra từng platform
            for platform, patterns in cls.PLATFORM_PATTERNS.items():
                for pattern in patterns:
                    if re.search(pattern, domain):
                        logger.debug(f"Phát hiện platform '{platform}' từ URL: {url}")
                        return platform

            logger.debug(f"Không phát hiện được platform từ URL: {url}")
            return None

        except Exception as e:
            logger.error(f"Lỗi khi phát hiện platform từ URL {url}: {str(e)}")
            raise RuntimeError(f"Lỗi khi phát hiện platform: {str(e)}") from e

    @classmethod
    def is_supported(cls, url: str) -> bool:
        """
        Kiểm tra URL có được hỗ trợ không

        Args:
            url: URL cần kiểm tra

        Returns:
            bool: True nếu được hỗ trợ
        """
        try:
            return cls.detect(url) is not None
        except (ValueError, RuntimeError):
            return False

    @classmethod
    def get_supported_platforms(cls) -> list[str]:
        """
        Lấy danh sách platforms được hỗ trợ

        Returns:
            list[str]: Danh sách platform names
        """
        return list(cls.PLATFORM_PATTERNS.keys())

    @classmethod
    def add_platform(cls, platform_name: str, patterns: list[str]) -> None:
        """
        Thêm platform mới

        Args:
            platform_name: Tên platform
            patterns: List regex patterns cho domain
            
        Raises:
            ValueError: Nếu platform_name hoặc patterns không hợp lệ
        """
        if not isinstance(platform_name, str) or not platform_name.strip():
            raise ValueError(f"Platform name không hợp lệ: {platform_name}")
        
        if not isinstance(patterns, list) or not patterns:
            raise ValueError(f"Patterns phải là list không rỗng: {patterns}")
        
        cls.PLATFORM_PATTERNS[platform_name.lower()] = patterns
        logger.info(f"Đã thêm platform mới: {platform_name}")

