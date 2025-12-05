#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
TikTok Shop Scraper - Direct Mode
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
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC

from src.core.base_scraper import BaseScraper
from src.utils.human_behavior import HumanBehavior
from src.utils.screen_overlay import get_overlay
from src.utils.selector_helper import SelectorHelper
from src.config.selectors_config import SiteType

warnings.filterwarnings('ignore')

logger = logging.getLogger('TikTokScraper')


class TikTokShopScraper(BaseScraper):
    """Scraper cho TikTok Shop - Direct Mode"""
    
    def __init__(self, config: Dict[str, Any], cache_file: Any = 'output/tiktok_cache.json', shared_driver=None):
        super().__init__(config, cache_file, shared_driver=shared_driver)
        
        # Chỉ setup driver mới nếu không có shared driver
        if not self.is_shared_driver:
            self._setup_driver()
        
        # Khởi tạo human behavior simulator
        self.human = HumanBehavior(self.driver)
        
        # Khởi tạo selector helper với timeout dài hơn cho TikTok (5s)
        self.selector_helper = SelectorHelper(self.driver, timeout=5, fast_fail=False)
    
    def _setup_driver(self):
        """Thiết lập Chrome driver với anti-detect và retry logic"""
        max_retries = 3
        retry_delay = 2
        
        for attempt in range(max_retries):
            try:
                # ⚠️ QUAN TRỌNG: Kiểm tra Chrome profile có đang mở không
                if self.config.get('use_chrome_profile', False):
                    logger.warning("=" * 60)
                    logger.warning("🚨 ĐANG SỬ DỤNG CHROME PROFILE")
                    logger.warning("Vui lòng ĐÓNG TẤT CẢ CỬA SỔ CHROME trước khi chạy!")
                    logger.warning("Nếu không, driver sẽ gặp lỗi 'target window already closed'")
                    logger.warning("=" * 60)
                    print("\n" + "=" * 60)
                    print("🚨 VUI LÒNG ĐÓNG TẤT CẢ CỬA SỔ CHROME!")
                    print("=" * 60)
                    print("⏳ Đợi 3 giây để bạn đóng Chrome...")
                    time.sleep(3)
                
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
                self.driver = uc.Chrome(options=options, use_subprocess=True)
                
                # Chờ driver ổn định
                time.sleep(5)
                
                # Kiểm tra window handle và driver có hoạt động không
                try:
                    # Kiểm tra window handles
                    window_handles = self.driver.window_handles
                    if not window_handles:
                        raise Exception("Không có window handle nào")
                    
                    # Chuyển sang window chính
                    self.driver.switch_to.window(window_handles[0])
                    
                    # Kiểm tra driver có phản hồi không
                    _ = self.driver.current_url
                    
                except Exception as check_error:
                    logger.warning(f"⚠️ Lỗi kiểm tra driver: {check_error}")
                    # Thử cleanup và retry
                    try:
                        self.driver.quit()
                    except:
                        pass
                    self.driver = None
                    
                    if attempt < max_retries - 1:
                        time.sleep(retry_delay)
                        continue
                    else:
                        raise Exception(f"Driver không khả dụng sau {max_retries} lần thử: {check_error}")
                
                # Set timeout
                self.driver.set_page_load_timeout(self.config.get('page_load_timeout', 30))
                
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
                    time.sleep(retry_delay)
                    continue
                else:
                    logger.error(f"❌ Lỗi khi khởi tạo driver (lần thử {attempt + 1}/{max_retries}): {str(e)}")
                    if attempt == max_retries - 1:
                        raise Exception(f"Không thể khởi tạo driver sau {max_retries} lần thử: {str(e)}")
    
    def _open_product_page(self, url: str) -> bool:
        """
        Mở trang sản phẩm và đợi trang load hoàn toàn
        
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
            self.driver.get(url)
            
            # ⭐ Đợi trang load hoàn toàn (document.readyState === 'complete')
            WebDriverWait(self.driver, 20).until(
                lambda d: d.execute_script('return document.readyState') == 'complete'
            )
            
            
            time.sleep(4)
            
            # ⭐ Đợi ít nhất một element quan trọng xuất hiện (tên sản phẩm hoặc giá)
            # Điều này đảm bảo nội dung chính đã được render
            try:
                # Đợi tên sản phẩm hoặc giá xuất hiện
                WebDriverWait(self.driver, 15).until(
                    EC.any_of(
                        EC.presence_of_element_located((By.CSS_SELECTOR, 'span[data-fmp="true"]')),
                        EC.presence_of_element_located((By.XPATH, '/html/body/div[1]/div/div/div/div[2]/div/div[2]/div[2]/div/div[1]/div[1]/span[2]'))
                    )
                )
            except Exception:
                # Vẫn tiếp tục, có thể elements sẽ xuất hiện sau
                pass
            
            # Scroll nhẹ để trigger lazy loading (nếu có)
            self.driver.execute_script("window.scrollTo(0, 200);")
            time.sleep(0.5)
            self.driver.execute_script("window.scrollTo(0, 0);")
            time.sleep(0.5)
            
            # Đợi thêm một chút để đảm bảo mọi thứ đã ổn định
            time.sleep(6)
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Lỗi khi mở trang: {str(e)}")
            return False
    
    def _extract_product_id(self, url: str) -> str:
        """Trích xuất product ID từ URL"""
        try:
            match = re.search(r'/([0-9]+)\?', url)
            if match:
                return match.group(1)
            match = re.search(r'/([0-9]+)', url)
            if match:
                return match.group(1)
            return ""
        except:
            return ""
    
    def _parse_shop_info(self, shop_text: str) -> str:
        """
        Parse shop info text thành format: "Tên;Rating;Món bán;Followers"
        
        Args:
            shop_text: Text đầy đủ từ shop container
            
        Returns:
            String format "Tên;Rating;Món bán;Followers" hoặc '' nếu không parse được
        """
        try:
            lines = [l.strip() for l in shop_text.split('\n') if l.strip()]
            
            shop_name = ''
            shop_rating = ''
            items_sold = ''
            followers = ''
            
            i = 0
            while i < len(lines):
                line = lines[i]
                
                # Bỏ qua các button
                if line in ['Xem Shop', 'Chat ngay', 'View Shop', 'Chat Now']:
                    i += 1
                    continue
                
                # Tên shop (dòng đầu tiên không phải button, không phải số)
                if not shop_name:
                    # Không phải rating, không phải label
                    if not re.match(r'^\d+\.\d+$', line) and 'Món bán ra' not in line and 'Followers' not in line:
                        shop_name = line
                        i += 1
                        continue
                
                # Rating (số dạng X.X, xuất hiện sau tên shop)
                if shop_name and not shop_rating:
                    if re.match(r'^\d+\.\d+$', line):
                        shop_rating = line
                        i += 1
                        continue
                
                # Món bán ra - format: "53.1K Món bán ra"
                if not items_sold:
                    if 'Món bán ra' in line or 'Items Sold' in line:
                        items_match = re.search(r'([\d.]+[kKmM]?\+?)\s*(?:Món bán ra|Items Sold)', line)
                        if items_match:
                            items_sold = items_match.group(1)
                            i += 1
                            continue
                
                # Followers - format: "2.9K+ Followers"
                if not followers:
                    if 'Followers' in line:
                        followers_match = re.search(r'([\d.]+[kKmM]?\+?)\s*Followers', line)
                        if followers_match:
                            followers = followers_match.group(1)
                            i += 1
                            continue
                
                i += 1
            
            # Ghép thông tin: Tên; Rating; Món bán; Followers
            shop_parts = []
            if shop_name:
                shop_parts.append(shop_name)
            if shop_rating:
                shop_parts.append(shop_rating)
            if items_sold:
                shop_parts.append(items_sold)
            if followers:
                shop_parts.append(followers)
            
            if shop_parts:
                return ';'.join(shop_parts)
            else:
                logger.warning(f"⚠️ Không parse được shop info từ: {lines}")
                return ''
                
        except Exception as e:
            logger.warning(f"⚠️ Lỗi khi parse shop info: {str(e)}")
            return ''
    
    def scrape_product(self, url: str, fields_to_scrape: List[str] = None) -> Dict[str, Any]:
        """
        Scrape thông tin sản phẩm TikTok Shop
        
        Args:
            url: URL sản phẩm
            fields_to_scrape: List các field cần scrape. Nếu None → scrape tất cả
            
        Returns:
            dict: Thông tin sản phẩm (12 fields)
        """
        product_data = {
            'platform': 'TikTok',  # Nền tảng TikTok Shop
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
                    time.sleep(0.3)
            except Exception:
                pass
            
            # Mô phỏng hành vi người dùng - ultra quick mode TikTok (2-3s)
            self.human.ultra_quick_action(mode='tiktok')
            
            # Helper: Check xem field có cần scrape không
            def should_scrape(field_name: str) -> bool:
                """Kiểm tra field có trong danh sách cần scrape không"""
                if fields_to_scrape is None:
                    return True  # Scrape tất cả nếu không chỉ định
                return field_name in fields_to_scrape
            
            # Product ID (luôn scrape để identify)
            product_data['id'] = self._extract_product_id(url)
            
            # Category (dùng selector helper)
            if should_scrape('category'):
                category_text = self.selector_helper.extract_field(
                    SiteType.TIKTOK, 
                    'category', 
                    default='no_data'
                )
                if category_text and category_text != 'no_data':
                    categories = [c.strip() for c in category_text.split('\n') if c.strip()]
                    if categories:
                        product_data['category'] = ';'.join(categories)
                    else:
                        product_data['category'] = 'no_data'
            
            # Tên sản phẩm (sử dụng selector helper)
            if should_scrape('name'):
                product_data['name'] = self.selector_helper.extract_field(
                    SiteType.TIKTOK, 
                    'name', 
                    default='no_data'
                )
            
            # Giá gốc (dùng selector helper)
            if should_scrape('original_price'):
                original_price_text = self.selector_helper.extract_field(
                    SiteType.TIKTOK, 
                    'original_price', 
                    default='no_data'
                )
                if original_price_text and original_price_text != 'no_data':
                    numbers = re.findall(r'\d+', original_price_text.replace('d', '').replace('dong', ''))
                    if numbers:
                        product_data['original_price'] = '.'.join(numbers[:2]) if len(numbers) >= 2 else numbers[0]
                    else:
                        product_data['original_price'] = 'no_data'
            
            # Giảm giá (%) - dùng selector helper
            if should_scrape('discount'):
                discount_text = self.selector_helper.extract_field(
                    SiteType.TIKTOK, 
                    'discount', 
                    default='no_data'
                )
                if discount_text and discount_text != 'no_data':
                    discount_match = re.search(r'(\d+)%', discount_text)
                    if discount_match:
                        product_data['discount'] = discount_match.group(1) + '%'
                    else:
                        product_data['discount'] = 'no_data'
            
            # Giá bán thực tế - dùng selector helper
            if should_scrape('price'):
                price_text = self.selector_helper.extract_field(
                    SiteType.TIKTOK, 
                    'price', 
                    default='no_data'
                )
                if price_text and price_text != 'no_data':
                    # Parse price - bỏ ký hiệu ₫, d, dong và các ký tự không phải số
                    price_clean = price_text.replace('₫', '').replace('d', '').replace('dong', '').strip()
                    numbers = re.findall(r'\d+', price_clean)
                    if len(numbers) >= 2:
                        product_data['price'] = '.'.join(numbers[:2])
                    elif len(numbers) == 1:
                        product_data['price'] = numbers[0]
                    else:
                        product_data['price'] = 'no_data'
            
            # Rating - dùng selector helper với logic kiểm tra
            if should_scrape('rating'):
                rating_text = self.selector_helper.extract_field(
                    SiteType.TIKTOK, 
                    'rating', 
                    default='no_data'
                )
                if rating_text and rating_text != 'no_data':
                    # Parse rating - loại bỏ khoảng trắng và kiểm tra format số
                    rating_text = rating_text.strip()
                    # Pattern: 4.6, 4.5, 5.0, etc.
                    if re.match(r'^\d+\.\d+$', rating_text):
                        rating_value = float(rating_text)
                        if 0 <= rating_value <= 5:
                            product_data['rating'] = rating_text
                        else:
                            product_data['rating'] = 'no_data'
                    else:
                        product_data['rating'] = 'no_data'
            
            # Lượt bán - dùng selector helper
            if should_scrape('sold'):
                sold_text = self.selector_helper.extract_field(
                    SiteType.TIKTOK, 
                    'sold', 
                    default='no_data'
                )
                if sold_text and sold_text != 'no_data':
                    # Parse lượt bán - tìm số có thể có dấu chấm/phẩy và đơn vị K/M
                    # Pattern: 35.9K, 35,9K, 1.2M, 123K, etc.
                    sold_match = re.search(r'(\d+(?:[.,]\d+)?[kKmM]?)', sold_text)
                    if sold_match:
                        product_data['sold'] = sold_match.group(1)
                    else:
                        product_data['sold'] = 'no_data'
            
            # Shop info - dùng selector từ config
            if should_scrape('shop_info'):
                shop_info_text = self.selector_helper.extract_field(
                    SiteType.TIKTOK,
                    'shop_info',
                    default='no_data'
                )
                
                if shop_info_text and shop_info_text != 'no_data':
                    # Parse shop info từ text (logic custom)
                    parsed_shop_info = self._parse_shop_info(shop_info_text)
                    if parsed_shop_info:
                        product_data['shop_info'] = parsed_shop_info
                    else:
                        product_data['shop_info'] = 'no_data'
                else:
                    product_data['shop_info'] = 'no_data'
            
            # Mô tả - dùng selector helper
            if should_scrape('description'):
                self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight * 0.6);")
                time.sleep(0.3)
                
                description = self.selector_helper.extract_field(
                    SiteType.TIKTOK, 
                    'description', 
                    default='no_data'
                )
                if description and description != 'no_data':
                    # Lọc mô tả sạch hơn
                    for marker in ['Mô tả sản phẩm', 'Product description']:
                        if marker in description:
                            parts = description.split(marker, 1)
                            if len(parts) > 1:
                                clean_desc = parts[1].strip()
                                if clean_desc.endswith('Video'):
                                    clean_desc = clean_desc[:-5].strip()
                                if len(clean_desc) > 30:
                                    description = clean_desc
                                    break
                    
                    product_data['description'] = description
            
            # Ảnh - dùng selector helper với extract_images
            if should_scrape('images'):
                self.driver.execute_script("window.scrollTo(0, 0);")
                time.sleep(0.2)
                
                images_list = self.selector_helper.extract_images(
                    SiteType.TIKTOK,
                    filter_func=lambda src: src and ('ibyteimg.com' in src or 'tiktok' in src.lower())
                )
                
                if images_list:
                    product_data['images'] = images_list
                else:
                    product_data['images'] = 'no_data'
            
            # ⭐ DEBUG: Kiểm tra xem có bao nhiêu field bị "no_data"
            no_data_fields = [k for k, v in product_data.items() if v == 'no_data' or (isinstance(v, list) and not v)]
            if len(no_data_fields) > 5:  # Nếu hơn 5 fields bị no_data
                logger.error(f"❌ CẢNH BÁO: {len(no_data_fields)} fields bị 'no_data': {no_data_fields}")
                logger.error(f"   URL: {url}")
                logger.error(f"   Current URL: {self.driver.current_url}")
                
                # Lưu page source để debug
                try:
                    import os
                    debug_dir = "debug_pages"
                    os.makedirs(debug_dir, exist_ok=True)
                    product_id = product_data.get('id', 'unknown')
                    debug_file = os.path.join(debug_dir, f"tiktok_{product_id}_{int(time.time())}.html")
                    with open(debug_file, 'w', encoding='utf-8') as f:
                        f.write(self.driver.page_source)
                    logger.error(f"   💾 Đã lưu page source vào: {debug_file}")
                    
                    # Lưu screenshot
                    screenshot_file = debug_file.replace('.html', '.png')
                    self.driver.save_screenshot(screenshot_file)
                    logger.error(f"   📸 Đã lưu screenshot vào: {screenshot_file}")
                except Exception as debug_error:
                    logger.error(f"   ⚠️ Không thể lưu debug files: {debug_error}")
            
            # Random delay (0.5-1s)
            delay = self.config.get('delay_between_requests', 0.5)
            actual_delay = delay + random.uniform(0, 0.5)
            time.sleep(actual_delay)
            
            # KHÔNG ẩn overlay ở đây - giữ overlay liên tục cho đến khi close()
            
        except Exception as e:
            logger.error(f"❌ Lỗi khi scrape {url}: {str(e)}")
        
        return product_data
    
    def close(self):
        """Đóng browser - không đóng shared driver"""
        # KHÔNG ẩn overlay ở đây - overlay sẽ được hide ở main.py sau khi xử lý HẾT sản phẩm
        
        # Nếu là shared driver, KHÔNG đóng (sẽ được đóng ở main.py)
        if self.is_shared_driver:
            logger.info("✅ Cleanup TikTok scraper (giữ shared driver)")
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

