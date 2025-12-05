#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Helper class để sử dụng selectors.json thông qua SelectorLoader
Tự động thử từng selector cho đến khi tìm được dữ liệu
"""

import logging
import re
from typing import Optional, Any, List, Dict, Callable
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

from src.config.selectors_config import SiteType, SelectorType, get_selectors

logger = logging.getLogger('SelectorHelper')


class SelectorHelper:
    """Helper class để tự động thử nhiều selectors"""
    
    def __init__(self, driver, timeout: int = 3, fast_fail: bool = True):
        """
        Args:
            driver: Selenium WebDriver instance
            timeout: Timeout cho mỗi lần thử selector (giây) - mặc định 3s
            fast_fail: Nếu True, chỉ đợi 1s cho selector đầu tiên, sau đó giảm dần
        """
        self.driver = driver
        self.timeout = timeout
        self.fast_fail = fast_fail
    
    def _get_by_type(self, selector_type: SelectorType, selector: str):
        """
        Chuyển đổi SelectorType thành Selenium By
        
        Args:
            selector_type: Loại selector
            selector: Selector string
        
        Returns:
            Tuple (By, selector)
        """
        if selector_type == SelectorType.CSS:
            return (By.CSS_SELECTOR, selector)
        elif selector_type == SelectorType.XPATH:
            return (By.XPATH, selector)
        elif selector_type == SelectorType.ID:
            return (By.ID, selector)
        elif selector_type == SelectorType.CLASS:
            return (By.CLASS_NAME, selector)
        elif selector_type == SelectorType.TAG:
            return (By.TAG_NAME, selector)
        else:
            raise ValueError(f"Unknown selector type: {selector_type}")
    
    def find_element_with_fallback(
        self, 
        site_type: SiteType, 
        field: str,
        return_text: bool = True,
        return_attribute: Optional[str] = None,
        timeout: Optional[int] = None
    ) -> Optional[Any]:
        """
        Tìm element bằng cách thử từng selector cho đến khi tìm được
        
        Args:
            site_type: Loại sàn (TIKTOK, SHOPEE, ...)
            field: Tên field cần lấy (name, price, sold, ...)
            return_text: Nếu True, trả về text của element
            return_attribute: Nếu được chỉ định, trả về attribute này (vd: 'href')
            timeout: Timeout riêng cho field này (giây), mặc định dùng self.timeout
        
        Returns:
            Text/attribute của element hoặc None nếu không tìm được
        """
        selectors = get_selectors(site_type, field)
        
        if not selectors:
            logger.warning(f"⚠️ Không tìm thấy selector config cho {site_type.value}.{field}")
            return None
        
        # Sử dụng timeout riêng hoặc timeout mặc định
        field_timeout = timeout if timeout is not None else self.timeout
        
        logger.debug(f"🔍 Đang tìm {field} với {len(selectors)} selectors (timeout: {field_timeout}s)...")
        
        for i, selector_config in enumerate(selectors, 1):
            selector_type = selector_config['type']
            selector = selector_config['selector']
            description = selector_config.get('description', '')
            extract_pattern = selector_config.get('extract_pattern', None)
            # Hỗ trợ attribute trong config (ưu tiên config > parameter)
            config_attribute = selector_config.get('attribute', None)
            
            # ⚡ Fast fail: giảm timeout cho selector thứ 2 trở đi
            current_timeout = field_timeout
            if self.fast_fail and i > 1:
                # Selector đầu đợi đầy đủ, các selector sau chỉ đợi 2s
                current_timeout = min(2, field_timeout)
            
            try:
                logger.debug(f"  Thử selector #{i}: [{selector_type.value}] {selector[:50]}... (timeout: {current_timeout}s)")
                
                by_type, by_value = self._get_by_type(selector_type, selector)
                
                # Thử tìm element với timeout phù hợp
                element = WebDriverWait(self.driver, current_timeout).until(
                    EC.presence_of_element_located((by_type, by_value))
                )
                
                # Lấy dữ liệu theo yêu cầu (ưu tiên config attribute)
                if config_attribute:
                    result = element.get_attribute(config_attribute)
                elif return_attribute:
                    result = element.get_attribute(return_attribute)
                elif return_text:
                    result = element.text.strip()
                else:
                    result = element.text.strip()
                
                # Nếu có extract_pattern, áp dụng regex để lấy phần cần thiết
                if result and extract_pattern:
                    match = re.search(extract_pattern, result)
                    if match:
                        # Lấy group đầu tiên (hoặc toàn bộ match nếu không có group)
                        result = match.group(1) if match.groups() else match.group(0)
                        logger.debug(f"   → Extracted bằng pattern: {result}")
                    else:
                        logger.debug(f"   → Pattern không match, giữ nguyên text gốc")
                
                # Nếu không return_text và không có attribute, trả về element
                if not return_text and not return_attribute and not config_attribute:
                    result = element
                
                if result:
                    logger.info(f"✅ Tìm thấy {field} với selector #{i}: {description}")
                    logger.debug(f"   → Giá trị: {str(result)[:100]}")
                    return result
                else:
                    logger.debug(f"  ⚠️ Selector #{i} tìm thấy element nhưng không có dữ liệu, thử selector tiếp theo...")
                    continue
                    
            except (TimeoutException, NoSuchElementException) as e:
                logger.debug(f"  ❌ Selector #{i} không tìm thấy element")
                continue
            except Exception as e:
                logger.debug(f"  ❌ Selector #{i} gặp lỗi: {str(e)}")
                continue
        
        logger.warning(f"⚠️ Không tìm thấy {field} sau khi thử {len(selectors)} selectors")
        return None
    
    def find_elements_with_fallback(
        self,
        site_type: SiteType,
        field: str,
        timeout: Optional[int] = None
    ) -> List[Any]:
        """
        Tìm nhiều elements bằng cách thử từng selector
        
        Args:
            site_type: Loại sàn
            field: Tên field cần lấy
            timeout: Timeout để đợi elements (giây), mặc định dùng self.timeout
        
        Returns:
            List các elements hoặc [] nếu không tìm được
        """
        selectors = get_selectors(site_type, field)
        
        if not selectors:
            logger.warning(f"⚠️ Không tìm thấy selector config cho {site_type.value}.{field}")
            return []
        
        wait_timeout = timeout if timeout is not None else self.timeout
        logger.debug(f"🔍 Đang tìm nhiều {field} với {len(selectors)} selectors (timeout={wait_timeout}s)...")
        
        for i, selector_config in enumerate(selectors, 1):
            selector_type = selector_config['type']
            selector = selector_config['selector']
            description = selector_config.get('description', '')
            
            # ⚡ Fast fail: giảm timeout cho selector thứ 2 trở đi
            current_timeout = wait_timeout
            if self.fast_fail and i > 1:
                current_timeout = min(2, wait_timeout)
            
            try:
                logger.debug(f"  Thử selector #{i}: [{selector_type.value}] {selector[:50]}... (timeout: {current_timeout}s)")
                
                by_type, by_value = self._get_by_type(selector_type, selector)
                
                # Đợi elements xuất hiện (timeout ngắn cho mỗi selector)
                try:
                    wait = WebDriverWait(self.driver, current_timeout)
                    wait.until(EC.presence_of_element_located((by_type, by_value)))
                except TimeoutException:
                    logger.debug(f"  ⚠️ Selector #{i} timeout sau {current_timeout}s")
                    continue
                
                # Lấy tất cả elements
                elements = self.driver.find_elements(by_type, by_value)
                
                if elements:
                    logger.info(f"✅ Tìm thấy {len(elements)} {field} với selector #{i}: {description}")
                    return elements
                else:
                    logger.debug(f"  ⚠️ Selector #{i} không tìm thấy elements")
                    
            except Exception as e:
                logger.debug(f"  ❌ Selector #{i} gặp lỗi: {str(e)}")
                continue
        
        logger.warning(f"⚠️ Không tìm thấy {field} sau khi thử {len(selectors)} selectors")
        return []
    
    def extract_field(
        self,
        site_type: SiteType,
        field: str,
        default: Any = None,
        return_attribute: Optional[str] = None,
        timeout: Optional[int] = None
    ) -> Any:
        """
        Wrapper method để extract field với default value
        
        Args:
            site_type: Loại sàn
            field: Tên field
            default: Giá trị mặc định nếu không tìm được
            return_attribute: Attribute cần lấy (nếu có)
            timeout: Timeout riêng cho field này (giây)
        
        Returns:
            Giá trị tìm được hoặc default
        """
        result = self.find_element_with_fallback(
            site_type=site_type,
            field=field,
            return_text=(return_attribute is None),
            return_attribute=return_attribute,
            timeout=timeout
        )
        
        return result if result is not None else default
    
    def extract_discount(
        self,
        site_type: SiteType,
        default: Any = None
    ) -> Any:
        """
        Extract discount với xử lý text đặc biệt (bỏ chữ "off", chỉ lấy số %)
        Đặc biệt hữu ích cho Etsy có format "25% off"
        
        Args:
            site_type: Loại sàn
            default: Giá trị mặc định nếu không tìm được
        
        Returns:
            Discount text đã được xử lý (ví dụ: "25%") hoặc default
        """
        discount_text = self.extract_field(
            site_type=site_type,
            field='discount',
            default=''
        )
        
        if not discount_text:
            return default
        
        # Xử lý text: bỏ chữ "off" và các khoảng trắng thừa
        discount_text = discount_text.strip()
        
        # Bỏ chữ "off" (case insensitive)
        discount_text = re.sub(r'\s*off\s*', '', discount_text, flags=re.IGNORECASE)
        discount_text = discount_text.strip()
        
        # Nếu có dấu %, extract số và dấu %
        discount_match = re.search(r'(\d+)%', discount_text)
        if discount_match:
            return discount_match.group(1) + '%'
        
        # Nếu không có dấu % nhưng có số, giả sử là %
        numbers = re.findall(r'\d+', discount_text)
        if numbers:
            return numbers[0] + '%'
        
        # Trả về text gốc nếu không match pattern nào
        return discount_text if discount_text else default
    
    def extract_price(
        self,
        site_type: SiteType,
        default: Any = None
    ) -> Any:
        """
        Extract price với xử lý text đặc biệt (bỏ đơn vị tiền tệ, chỉ lấy số)
        Xử lý các format như: "2,396,143₫", "$12.99", "€1,234.56", etc.
        
        Args:
            site_type: Loại sàn
            default: Giá trị mặc định nếu không tìm được
        
        Returns:
            Giá đã được xử lý (chỉ số và dấu phân cách, ví dụ: "2,396,143") hoặc default
        """
        price_text = self.extract_field(
            site_type=site_type,
            field='price',
            default=''
        )
        
        if not price_text:
            return default
        
        # Xử lý text: bỏ khoảng trắng thừa
        price_text = price_text.strip()
        
        # Bỏ các từ không cần thiết như "Now", "Price:", etc. (case insensitive)
        price_text = re.sub(r'\b(now|price|from|to|was|is)\b', '', price_text, flags=re.IGNORECASE)
        price_text = price_text.strip()
        
        # Bỏ các ký tự không phải số, dấu phẩy, dấu chấm, dấu trừ
        # Giữ lại số, dấu phẩy (phân cách hàng nghìn), dấu chấm (thập phân), dấu trừ (âm)
        price_cleaned = re.sub(r'[^\d,.\-]', '', price_text)
        
        # Nếu kết quả rỗng, thử extract số từ text
        if not price_cleaned:
            # Tìm tất cả số và dấu phân cách
            numbers = re.findall(r'[\d,\.]+', price_text)
            if numbers:
                # Lấy số đầu tiên (thường là giá chính)
                price_cleaned = numbers[0]
        
        # Bỏ dấu phẩy thừa ở đầu/cuối (nếu có)
        price_cleaned = price_cleaned.strip(',.')
        
        return price_cleaned if price_cleaned else default
    
    def extract_images(
        self,
        site_type: SiteType,
        filter_func: Optional[Callable[[str], bool]] = None
    ) -> List[str]:
        """
        Extract tất cả link ảnh từ trang sản phẩm
        
        Args:
            site_type: Loại sàn (TIKTOK, SHOPEE, ...)
            filter_func: Function để filter URL ảnh (vd: lambda src: 'ibyteimg.com' in src)
        
        Returns:
            List các URL ảnh (đã loại bỏ duplicate)
        """
        # Tìm tất cả img elements
        img_elements = self.find_elements_with_fallback(site_type, 'images')
        
        if not img_elements:
            logger.warning("⚠️ Không tìm thấy ảnh nào")
            return []
        
        logger.debug(f"🔍 Tìm thấy {len(img_elements)} img elements, đang extract URLs...")
        
        image_urls = []
        seen_urls = set()  # Để loại bỏ duplicate
        
        for img in img_elements:
            try:
                # Lấy src attribute
                src = img.get_attribute('src')
                
                if not src:
                    # Thử lấy data-src nếu có (lazy loading)
                    src = img.get_attribute('data-src')
                
                if src:
                    # Clean URL (loại bỏ query params không cần thiết nếu cần)
                    src = src.strip()
                    
                    # Filter theo filter_func nếu có
                    if filter_func and not filter_func(src):
                        continue
                    
                    # Loại bỏ duplicate
                    if src not in seen_urls:
                        seen_urls.add(src)
                        image_urls.append(src)
                        logger.debug(f"  ✓ Ảnh: {src[:80]}...")
            
            except Exception as e:
                logger.debug(f"  ⚠️ Lỗi khi extract ảnh: {str(e)}")
                continue
        
        if image_urls:
            logger.info(f"✅ Extract được {len(image_urls)} ảnh unique")
        else:
            logger.warning("⚠️ Không extract được ảnh nào sau khi filter")
        
        return image_urls

