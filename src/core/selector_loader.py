#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Selector Loader - Load và quản lý selectors từ JSON config
"""

import json
import os
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger('TikTokScraper')


class SelectorLoader:
    """Load selectors từ JSON config file"""

    _selectors = None
    _config_file = None

    @classmethod
    def load_selectors(cls, config_file: Optional[str] = None) -> Dict[str, Any]:
        """
        Load selectors từ file JSON

        Args:
            config_file: Đường dẫn file config (mặc định: src/config/selectors.json)

        Returns:
            dict: Selectors config
            
        Raises:
            RuntimeError: Nếu không thể load selectors
        """
        if config_file is None:
            # Tìm file config mặc định
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            config_file = os.path.join(base_dir, 'config', 'selectors.json')

        # Cache selectors
        if cls._selectors is None or cls._config_file != config_file:
            try:
                if not os.path.exists(config_file):
                    error_msg = f"File config không tồn tại: {config_file}"
                    logger.error(f"❌ {error_msg}")
                    raise RuntimeError(error_msg)
                
                with open(config_file, 'r', encoding='utf-8') as f:
                    cls._selectors = json.load(f)
                
                if not isinstance(cls._selectors, dict):
                    error_msg = f"File config không phải là dictionary: {config_file}"
                    logger.error(f"❌ {error_msg}")
                    raise RuntimeError(error_msg)
                
                cls._config_file = config_file
                logger.info(f"✅ Đã load selectors từ {config_file}")
            except json.JSONDecodeError as e:
                error_msg = f"Lỗi parse JSON từ {config_file}: {str(e)}"
                logger.error(f"❌ {error_msg}")
                raise RuntimeError(error_msg) from e
            except Exception as e:
                error_msg = f"Lỗi khi load selectors: {str(e)}"
                logger.error(f"❌ {error_msg}")
                raise RuntimeError(error_msg) from e

        return cls._selectors

    @classmethod
    def get_platform_selectors(cls, platform: str) -> Optional[Dict[str, Any]]:
        """
        Lấy selectors cho một platform cụ thể

        Args:
            platform: Tên platform (tiktok, etsy, shopee...)

        Returns:
            dict: Selectors của platform hoặc None nếu không tìm thấy
        """
        if not isinstance(platform, str) or not platform.strip():
            logger.warning(f"Platform name không hợp lệ: {platform}")
            return None
        
        if cls._selectors is None:
            try:
                cls.load_selectors()
            except RuntimeError as e:
                logger.error(f"Không thể load selectors: {e}")
                return None

        return cls._selectors.get(platform.lower())

    @classmethod
    def get_field_config(cls, platform: str, field: str) -> Optional[Dict[str, Any]]:
        """
        Lấy config cho một field cụ thể

        Args:
            platform: Tên platform
            field: Tên field (name, price, description...)

        Returns:
            dict: Config của field hoặc None nếu không tìm thấy
        """
        if not isinstance(field, str) or not field.strip():
            logger.warning(f"Field name không hợp lệ: {field}")
            return None
        
        platform_selectors = cls.get_platform_selectors(platform)

        if platform_selectors:
            return platform_selectors.get(field)

        return None

    @classmethod
    def reload_selectors(cls) -> None:
        """
        Force reload selectors từ file
        
        Raises:
            RuntimeError: Nếu không thể reload selectors
        """
        cls._selectors = None
        cls.load_selectors()

