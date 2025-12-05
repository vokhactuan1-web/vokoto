#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Etsy Scraper - Direct Mode
Mở sản phẩm trực tiếp trên window chính, sử dụng overlay để tránh can thiệp
"""

import time
import random
import re
import logging
import warnings
from typing import Dict, Any, List
from fake_useragent import UserAgent
import undetected_chromedriver as uc

from src.core.base_scraper import BaseScraper
from src.utils.human_behavior import HumanBehavior
from src.utils.screen_overlay import get_overlay
from src.utils.selector_helper import SelectorHelper
from src.config.selectors_config import SiteType

warnings.filterwarnings('ignore')

logger = logging.getLogger('EtsyScraper')


class EtsyScraper(BaseScraper):
    """Scraper cho Etsy - Direct Mode"""
    
    def __init__(self, config: Dict[str, Any], cache_file: Any = 'output/etsy_cache.json', shared_driver=None):
        super().__init__(config, cache_file, shared_driver=shared_driver)
        
        # Chỉ setup driver mới nếu không có shared driver
        if not self.is_shared_driver:
            self._setup_driver()
        
        # Khởi tạo human behavior simulator
        self.human = HumanBehavior(self.driver)
        
        # Khởi tạo selector helper (timeout 3s cho Etsy - cần cao hơn để tránh anti-bot)
        self.selector_helper = SelectorHelper(self.driver, timeout=3)
        
        logger.info("✅ Đã khởi tạo Etsy Scraper - Direct Mode" + (" với shared driver" if self.is_shared_driver else ""))
    
    def _setup_driver(self):
        """Thiết lập Chrome driver với anti-detect và retry logic"""
        max_retries = 3
        retry_delay = 2
        
        for attempt in range(max_retries):
            try:
                # Chrome profile check (silent)
                if self.config.get('use_chrome_profile', False):
                    time.sleep(1)  # Chờ 1s để ổn định
                
                # Cleanup driver cũ nếu có
                if hasattr(self, 'driver') and self.driver:
                    try:
                        self.driver.quit()
                    except:
                        pass
                    self.driver = None
                
                options = uc.ChromeOptions()
                
                # Headless mode
                if self.config.get('headless', False):
                    options.add_argument('--headless=new')
                
                # Chrome profile
                if self.config.get('use_chrome_profile', False):
                    user_data_dir = self.config.get('chrome_user_data_dir')
                    profile_dir = self.config.get('chrome_profile_directory', 'Default')
                    
                    if user_data_dir:
                        options.add_argument(f'--user-data-dir={user_data_dir}')
                        options.add_argument(f'--profile-directory={profile_dir}')
                        logger.info(f"Sử dụng Chrome profile: {profile_dir}")
                
                # Anti-detect options
                options.add_argument('--disable-blink-features=AutomationControlled')
                options.add_argument('--disable-dev-shm-usage')
                options.add_argument('--no-sandbox')
                options.add_argument('--disable-gpu')
                options.add_argument('--disable-notifications')
                options.add_argument('--disable-popup-blocking')
                options.add_argument('--start-maximized')
                # Thêm option để tránh lỗi window closed
                options.add_argument('--disable-extensions')
                options.add_argument(f'user-agent={UserAgent().random}')
                
                # Khởi tạo driver
                if attempt > 0:
                    logger.info(f"🔧 Đang khởi tạo Chrome driver... (Lần thử {attempt + 1}/{max_retries})")
                else:
                    logger.info("🔧 Đang khởi tạo Chrome driver...")
                
                self.driver = uc.Chrome(options=options, use_subprocess=True)
                
                # Chờ driver ổn định (2s là đủ)
                logger.info("⏳ Đợi driver ổn định...")
                time.sleep(2)
                
                # Kiểm tra window handle và driver có hoạt động không
                try:
                    # Kiểm tra window handles
                    window_handles = self.driver.window_handles
                    if not window_handles:
                        raise Exception("Không có window handle nào")
                    
                    # Chuyển sang window chính
                    self.driver.switch_to.window(window_handles[0])
                    
                    # Kiểm tra driver có phản hồi không
                    current_url = self.driver.current_url
                    logger.info(f"✅ Driver đã sẵn sàng, current URL: {current_url}")
                    
                except Exception as check_error:
                    logger.warning(f"⚠️ Lỗi kiểm tra driver: {check_error}")
                    # Thử cleanup và retry
                    try:
                        self.driver.quit()
                    except:
                        pass
                    self.driver = None
                    
                    if attempt < max_retries - 1:
                        logger.info(f"⏳ Đợi {retry_delay} giây trước khi thử lại...")
                        time.sleep(retry_delay)
                        continue
                    else:
                        raise Exception(f"Driver không khả dụng sau {max_retries} lần thử: {check_error}")
                
                # Set timeout
                self.driver.set_page_load_timeout(self.config.get('page_load_timeout', 30))
                
                logger.info("✅ Đã khởi tạo Chrome driver thành công")
                return  # Thành công, thoát khỏi retry loop
                
            except Exception as e:
                error_msg = str(e).lower()
                is_window_closed_error = (
                    'target window already closed' in error_msg or
                    'web view not found' in error_msg or
                    'no such window' in error_msg
                )
                
                # Cleanup driver nếu có
                if hasattr(self, 'driver') and self.driver:
                    try:
                        self.driver.quit()
                    except:
                        pass
                    self.driver = None
                
                if is_window_closed_error and attempt < max_retries - 1:
                    logger.warning(f"⚠️ Window đã bị đóng (lần thử {attempt + 1}/{max_retries}): {str(e)}")
                    logger.info(f"⏳ Đợi {retry_delay} giây trước khi thử lại...")
                    time.sleep(retry_delay)
                    continue
                else:
                    logger.error(f"❌ Lỗi khi khởi tạo driver (lần thử {attempt + 1}/{max_retries}): {str(e)}")
                    if attempt == max_retries - 1:
                        raise Exception(f"Không thể khởi tạo driver sau {max_retries} lần thử: {str(e)}")
    
    def _open_product_page(self, url: str) -> bool:
        """
        Mở trang sản phẩm
        
        Args:
            url: URL sản phẩm
            
        Returns:
            bool: True nếu thành công
        """
        try:
            # Set kích thước window
            self.driver.set_window_size(1200, 900)
            self.driver.set_window_position(100, 50)
            
            # Mở URL
            logger.info(f"🌐 Đang mở: {url}")
            self.driver.get(url)
            
            # Đợi trang load (2-3s để tránh anti-bot Etsy)
            time.sleep(random.uniform(2, 3))
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Lỗi khi mở trang: {str(e)}")
            return False
    
    def _extract_product_id(self, url: str) -> str:
        """Trích xuất product ID từ URL"""
        try:
            match = re.search(r'/listing/(\d+)', url)
            if match:
                return match.group(1)
            return ""
        except:
            return ""
    
    def _parse_shop_info(self, shop_name: str, shop_container_text: str) -> str:
        """
        Parse shop info từ container text
        Format: "Shop Name;Rating(Reviews);Sales;Tenure"
        Example: "AlluringParadise;4.2(59);443 sales;1 year on Etsy"
        
        Args:
            shop_name: Tên shop (đã lấy được)
            shop_container_text: Text từ shop info container
            
        Returns:
            String format: "AlluringParadise;4.2(59);443 sales;1 year on Etsy"
        """
        try:
            logger.debug(f"📦 Parsing shop info:")
            logger.debug(f"   Shop name: {shop_name}")
            logger.debug(f"   Container text: {shop_container_text[:200] if shop_container_text else 'N/A'}...")
            
            shop_parts = []
            
            # 1. Thêm shop name
            if shop_name:
                shop_parts.append(shop_name.strip())
            
            # 2. Parse rating, sales, years từ container text
            if shop_container_text:
                lines = [line.strip() for line in shop_container_text.split('\n') if line.strip()]
                
                shop_rating = None
                shop_sales = None
                shop_tenure = None
                
                for line in lines:
                    # Rating với reviews: tìm pattern "X.X (Y)" hoặc "X.X(Y)" hoặc "X.X\n(Y)"
                    if not shop_rating:
                        # Thử tìm rating và reviews trong cùng line
                        if re.search(r'\d+[.,]\d+\s*\(\d+', line):
                            match = re.search(r'(\d+[.,]\d+)\s*\((\d+[kKmM]?)\)', line)
                            if match:
                                rating = match.group(1).replace(',', '.')
                                reviews = match.group(2)
                                shop_rating = f"{rating}({reviews})"
                                logger.debug(f"   ✓ Rating: {shop_rating}")
                        # Hoặc rating ở line này, reviews ở line sau
                        elif re.match(r'^\d+[.,]\d+$', line):
                            line_idx = lines.index(line)
                            if line_idx + 1 < len(lines):
                                next_line = lines[line_idx + 1]
                                reviews_match = re.match(r'^\((\d+[.,]?\d*[kKmM]?)\)$', next_line)
                                if reviews_match:
                                    rating = line.replace(',', '.')
                                    reviews = reviews_match.group(1)
                                    shop_rating = f"{rating}({reviews})"
                                    logger.debug(f"   ✓ Rating (from multi-line): {shop_rating}")
                    
                    # Sales: tìm "sales" với số phía trước (vd: "443 sales" hoặc "8.8k\nsales")
                    if not shop_sales and 'sales' in line.lower():
                        # Tìm số gần nhất trước "sales" trong cùng line hoặc line trước
                        sales_match = re.search(r'([\d.,]+[kKmM]?)\s*sales', line, re.IGNORECASE)
                        if sales_match:
                            shop_sales = sales_match.group(1) + ' sales'
                            logger.debug(f"   ✓ Sales: {shop_sales}")
                        else:
                            # Thử tìm số ở line trước (do có newline)
                            line_idx = lines.index(line)
                            if line_idx > 0:
                                prev_line = lines[line_idx - 1]
                                if re.match(r'^[\d.,]+[kKmM]?$', prev_line):
                                    shop_sales = prev_line + ' sales'
                                    logger.debug(f"   ✓ Sales (from prev line): {shop_sales}")
                    
                    # Tenure: tìm "year(s) on Etsy" (vd: "1 year on Etsy", "4 years on Etsy")
                    if not shop_tenure and 'on etsy' in line.lower():
                        # Extract toàn bộ pattern "X year(s) on Etsy"
                        tenure_match = re.search(r'(\d+\s*years?\s+on\s+etsy)', line, re.IGNORECASE)
                        if tenure_match:
                            shop_tenure = tenure_match.group(0)
                            logger.debug(f"   ✓ Tenure: {shop_tenure}")
                
                # Thêm vào shop_parts
                if shop_rating:
                    shop_parts.append(shop_rating)
                if shop_sales:
                    shop_parts.append(shop_sales)
                if shop_tenure:
                    shop_parts.append(shop_tenure)
            
            # Trả về kết quả
            if shop_parts:
                result = ';'.join(shop_parts)
                logger.debug(f"   ✅ Final shop info: {result}")
                return result
            else:
                logger.warning(f"⚠️ Không parse được shop info")
                return ''
                
        except Exception as e:
            logger.warning(f"⚠️ Lỗi khi parse shop info: {str(e)}")
            import traceback
            logger.debug(traceback.format_exc())
            return ''
    
    def scrape_product(self, url: str, fields_to_scrape: List[str] = None) -> Dict[str, Any]:
        """
        Scrape thông tin sản phẩm Etsy
        
        Args:
            url: URL sản phẩm
            fields_to_scrape: List các field cần scrape. Nếu None → scrape tất cả
            
        Returns:
            dict: Thông tin sản phẩm (11 fields)
        """
        product_data = {
            'platform': 'Etsy',   # Nền tảng Etsy
            'id': 'no_data',
            'category': 'no_data',
            'name': 'no_data',
            'original_price': 'no_data',
            'discount': 'no_data',
            'price': 'no_data',
            'sold': 'no_data',
            'rating': 'no_data',
            'description': 'no_data',
            'images': [],
            'shop_info': 'no_data'
        }
        
        try:
            logger.info(f"🔍 Bắt đầu scrape: {url}")
            
            # Mở trang sản phẩm
            if not self._open_product_page(url):
                logger.error("Không thể mở trang")
                return product_data
            
            # ✅ SHOW OVERLAY 1 LẦN (sau khi load trang → Chrome window đã có vị trí đúng)
            try:
                from src.utils.screen_overlay import get_overlay
                overlay = get_overlay()
                if not overlay.is_active:
                    # Chỉ show lần đầu (sau khi navigate → xác định đúng vị trí)
                    overlay.show(message="🤖 Đang scraping... Vui lòng không thao tác!", driver=self.driver)
                    logger.info("✅ Overlay đã hiển thị (xác định vị trí từ Chrome window)")
                    time.sleep(0.2)
            except Exception:
                pass
            
            # Mô phỏng hành vi người dùng - ultra quick mode Etsy (3-5s)
            self.human.ultra_quick_action(mode='etsy')
            
            # Helper: Check xem field có cần scrape không
            def should_scrape(field_name: str) -> bool:
                """Kiểm tra field có trong danh sách cần scrape không"""
                if fields_to_scrape is None:
                    return True  # Scrape tất cả nếu không chỉ định
                return field_name in fields_to_scrape
            
            # Product ID (luôn scrape để identify)
            product_data['id'] = self._extract_product_id(url)
            
            # Category - Parse từ breadcrumb container
            if should_scrape('category'):
                category_text = self.selector_helper.extract_field(
                    SiteType.ETSY, 
                    'category', 
                    default='no_data'
                )
                if category_text and category_text != 'no_data':
                    # Parse breadcrumb text (split by newline, remove empty/separator)
                    breadcrumbs = category_text.split('\n')
                    breadcrumbs = [b.strip() for b in breadcrumbs if b.strip() and b.strip() != '>']
                    if breadcrumbs:
                        product_data['category'] = ';'.join(breadcrumbs)
                        logger.info(f"✓ Category: {product_data['category']}")
                    else:
                        product_data['category'] = 'no_data'
                        
                if product_data['category'] == 'no_data':
                    logger.warning("⚠️ Không tìm thấy category")
            
            # Tên sản phẩm (sử dụng selector helper)
            if should_scrape('name'):
                product_data['name'] = self.selector_helper.extract_field(
                    SiteType.ETSY, 
                    'name', 
                    default='no_data'
                )
                if product_data['name'] and product_data['name'] != 'no_data':
                    logger.info(f"✓ Tên: {product_data['name'][:50]}...")
            
            # Giá gốc (dùng selector helper)
            if should_scrape('original_price'):
                original_price_text = self.selector_helper.extract_field(
                    SiteType.ETSY, 
                    'original_price', 
                    default='no_data'
                )
                if original_price_text and original_price_text != 'no_data':
                    # Xử lý giá: bỏ ₫, $, €, £ và format lại
                    price_clean = original_price_text.replace('₫', '').replace('$', '').replace('€', '').replace('£', '').replace(',', '').strip()
                    numbers = re.findall(r'\d+', price_clean)
                    if numbers:
                        price_num = int(''.join(numbers))
                        product_data['original_price'] = f"{price_num:,}"
                        logger.info(f"✓ Giá gốc: {product_data['original_price']}")
                    else:
                        product_data['original_price'] = 'no_data'
            
            if product_data['original_price'] == 'no_data':
                logger.warning("⚠️ Không tìm thấy giá gốc")
            
            # Giảm giá (%) - dùng selector helper
            discount_text = self.selector_helper.extract_field(
                SiteType.ETSY, 
                'discount', 
                default='no_data'
            )
            if discount_text and discount_text != 'no_data':
                # Extract % (vd: "15% off" → "15%")
                discount_match = re.search(r'(\d+)\s*%', discount_text)
                if discount_match:
                    product_data['discount'] = f"{discount_match.group(1)}%"
                    logger.info(f"✓ Discount: {product_data['discount']}")
            else:
                logger.warning("⚠️ Không tìm thấy giảm giá")
            
            # Giá bán thực tế - dùng selector helper
            price_text = self.selector_helper.extract_field(
                SiteType.ETSY, 
                'price', 
                default='no_data'
            )
            if price_text and price_text != 'no_data':
                # Xử lý giá: bỏ ₫, $, €, £ và format lại
                price_clean = price_text.replace('₫', '').replace('$', '').replace('€', '').replace('£', '').replace(',', '').strip()
                numbers = re.findall(r'\d+', price_clean)
                if numbers:
                    price_num = int(''.join(numbers))
                    product_data['price'] = f"{price_num:,}"
                    logger.info(f"✓ Giá bán thực tế: {product_data['price']}")
                else:
                    product_data['price'] = 'no_data'
            
            if product_data['price'] == 'no_data':
                logger.warning("⚠️ Không tìm thấy giá bán")
            
            # Rating - dùng selector helper với logic kiểm tra
            rating_text = self.selector_helper.extract_field(
                SiteType.ETSY, 
                'rating', 
                default='no_data'
            )
            logger.debug(f"DEBUG Rating text extracted: '{rating_text}'")
            if rating_text and rating_text != 'no_data':
                # Parse rating - Extract số rating (vd: "4.8 trên 5" → "4.8")
                rating_match = re.search(r'(\d+[.,]\d+)', rating_text)
                if rating_match:
                    rating_value_str = rating_match.group(1).replace(',', '.')
                    rating_value = float(rating_value_str)
                    logger.debug(f"DEBUG Rating parsed: {rating_value_str} (float: {rating_value})")
                    if 0 <= rating_value <= 5:
                        product_data['rating'] = rating_value_str
                        logger.info(f"✓ Rating: {product_data['rating']}")
                    else:
                        product_data['rating'] = 'no_data'
                        logger.warning(f"⚠️ Rating ngoài phạm vi 0-5: {rating_value}")
                else:
                    product_data['rating'] = 'no_data'
                    logger.warning(f"⚠️ Không parse được rating từ text: '{rating_text}'")
            
            if product_data['rating'] == 'no_data':
                logger.warning("⚠️ Không tìm thấy rating text")
            
            # Lượt bán - dùng selector helper
            sold_text = self.selector_helper.extract_field(
                SiteType.ETSY, 
                'sold', 
                default='no_data'
            )
            if sold_text and sold_text != 'no_data':
                # Parse lượt bán
                product_data['sold'] = sold_text.strip()
                logger.info(f"✓ Lượt bán: {product_data['sold']}")
            
            # Shop info - dùng selector từ config
            shop_name = self.selector_helper.extract_field(
                SiteType.ETSY,
                'shop_name',
                default='no_data'
            )
            
            # Lấy shop info container - thử nhiều cách
            shop_container_text = self.selector_helper.extract_field(
                SiteType.ETSY,
                'shop_rating',  # Dùng shop_rating selector để lấy container
                default='no_data'
            )
            logger.debug(f"DEBUG shop_container_text (from selector): '{shop_container_text}'")
            
            # Nếu container không chứa "sales" hoặc "year", thử tìm bằng text search
            if shop_container_text and 'sales' not in shop_container_text.lower() and 'year' not in shop_container_text.lower():
                logger.debug("⚠️ Container không chứa 'sales' hoặc 'year', thử tìm bằng XPath text search...")
                try:
                    # Tìm element chứa "sales" hoặc "year on Etsy"
                    from selenium.webdriver.common.by import By
                    sales_elems = self.driver.find_elements(By.XPATH, "//*[contains(text(), 'sales') or contains(text(), 'Sales') or contains(text(), 'year on Etsy')]")
                    
                    for elem in sales_elems:
                        try:
                            # Lấy parent element để có đầy đủ context
                            parent = elem.find_element(By.XPATH, '..')
                            parent_text = parent.text.strip()
                            
                            # Kiểm tra xem có chứa cả sales và years không
                            if parent_text and len(parent_text) < 500:  # Không quá dài
                                logger.debug(f"   Tìm thấy parent text: {parent_text[:200]}")
                                if ('sales' in parent_text.lower() or 'year' in parent_text.lower()):
                                    shop_container_text = parent_text
                                    logger.debug(f"✓ Đã tìm thấy shop container qua text search!")
                                    break
                        except:
                            continue
                except Exception as e:
                    logger.debug(f"Lỗi khi tìm shop container: {e}")
            
            logger.debug(f"DEBUG shop_container_text (final): '{shop_container_text}'")
            logger.debug(f"DEBUG shop_container_text length: {len(shop_container_text) if shop_container_text else 0}")
            
            # Parse shop info
            if (shop_name and shop_name != 'no_data') or (shop_container_text and shop_container_text != 'no_data'):
                parsed_shop_info = self._parse_shop_info(shop_name, shop_container_text)
                logger.debug(f"DEBUG parsed_shop_info: '{parsed_shop_info}'")
                if parsed_shop_info:
                    product_data['shop_info'] = parsed_shop_info
                    logger.info(f"✓ Chi tiết shop: {product_data['shop_info']}")
                else:
                    product_data['shop_info'] = 'no_data'
                    logger.warning(f"⚠️ Không parse được shop info từ shop_name='{shop_name}', container='{shop_container_text[:100] if shop_container_text else 'N/A'}'")
            else:
                product_data['shop_info'] = 'no_data'
                logger.warning(f"⚠️ Không có shop_name và shop_container_text")
            
            if product_data['shop_info'] == 'no_data':
                logger.warning("⚠️ Không tìm thấy chi tiết shop")
            
            # Mô tả - dùng selector helper
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight * 0.6);")
            time.sleep(0.3)  # 0.3s để smooth hơn
            
            description = self.selector_helper.extract_field(
                SiteType.ETSY, 
                'description', 
                default='no_data'
            )
            if description and description != 'no_data':
                # Giới hạn độ dài mô tả
                if len(description) > 500:
                    description = description[:500] + '...'
                product_data['description'] = description
                logger.info(f"✓ Mô tả: {len(description)} ký tự")
            
            if product_data['description'] == 'no_data':
                logger.warning("⚠️ Không tìm thấy mô tả")
            
            # Ảnh - dùng selector helper với extract_images
            self.driver.execute_script("window.scrollTo(0, 0);")
            time.sleep(0.2)  # 0.2s để tránh anti-bot
            
            images_list = self.selector_helper.extract_images(
                SiteType.ETSY,
                filter_func=lambda src: src and ('etsy' in src.lower() or 'etsystatic' in src.lower())
            )
            
            if images_list:
                product_data['images'] = images_list
                logger.info(f"✓ Tìm thấy {len(images_list)} ảnh")
            else:
                product_data['images'] = 'no_data'
                logger.warning("⚠️ Không tìm thấy ảnh")
            
            logger.info(f"✅ Scrape thành công: {product_data['name']}")
            
            # Random delay (0.8-1.5s - cân bằng)
            time.sleep(random.uniform(0.8, 1.5))
            
        except Exception as e:
            logger.error(f"❌ Lỗi khi scrape {url}: {str(e)}")
        
        return product_data
    
    def close(self):
        """Đóng browser - không đóng shared driver"""
        # KHÔNG ẩn overlay ở đây - overlay sẽ được hide ở main.py sau khi xử lý HẾT sản phẩm
        
        # Nếu là shared driver, KHÔNG đóng (sẽ được đóng ở main.py)
        if self.is_shared_driver:
            logger.info("✅ Cleanup Etsy scraper (giữ shared driver)")
            return
        
        # Chỉ đóng driver riêng
        try:
            if hasattr(self, 'driver') and self.driver:
                import warnings
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    try:
                        self.driver.quit()
                    except (OSError, Exception):
                        pass
                self.driver = None
                logger.info("✅ Đã đóng browser")
        except:
            pass
    
    def __del__(self):
        """Destructor - đảm bảo browser được đóng"""
        import sys
        try:
            if hasattr(self, 'driver') and self.driver:
                old_stderr = sys.stderr
                try:
                    sys.stderr = open('nul', 'w') if sys.platform == 'win32' else open('/dev/null', 'w')
                    self.driver.quit()
                except:
                    pass
                finally:
                    if sys.stderr != old_stderr:
                        try:
                            sys.stderr.close()
                        except:
                            pass
                        sys.stderr = old_stderr
                self.driver = None
        except:
            pass

