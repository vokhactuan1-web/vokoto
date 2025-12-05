#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Browser Manager - Quản lý trình duyệt với anti-detect cho tất cả scrapers
"""

import time
import random
import logging
import subprocess
import re
from typing import Dict, Any, Optional
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from fake_useragent import UserAgent
import undetected_chromedriver as uc

logger = logging.getLogger('BrowserManager')


def get_chrome_version() -> Optional[int]:
    """
    Tự động detect Chrome version từ hệ thống
    
    Returns:
        Chrome major version number (e.g., 142) hoặc None nếu không detect được
    """
    try:
        # Windows: reg query để lấy Chrome version
        result = subprocess.run(
            ['reg', 'query', 'HKEY_CURRENT_USER\\Software\\Google\\Chrome\\BLBeacon', '/v', 'version'],
            capture_output=True,
            text=True,
            timeout=5
        )
        
        if result.returncode == 0:
            # Parse version từ output: "version    REG_SZ    142.0.7444.176"
            match = re.search(r'(\d+)\.\d+\.\d+\.\d+', result.stdout)
            if match:
                version = int(match.group(1))
                logger.info(f"✅ Detected Chrome version: {version}")
                return version
        
        # Fallback: Thử cách khác
        result = subprocess.run(
            ['powershell', '-Command', '(Get-Item "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe").VersionInfo.FileVersion'],
            capture_output=True,
            text=True,
            timeout=5
        )
        
        if result.returncode == 0:
            match = re.search(r'(\d+)\.\d+\.\d+\.\d+', result.stdout)
            if match:
                version = int(match.group(1))
                logger.info(f"✅ Detected Chrome version (fallback): {version}")
                return version
                
    except Exception as e:
        logger.debug(f"Could not detect Chrome version: {e}")
    
    return None


class BrowserManager:
    """
    Quản lý Chrome driver với anti-detect
    Sử dụng chung cho tất cả scrapers
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize Browser Manager

        Args:
            config: Config dict với keys:
                - headless: bool
                - use_chrome_profile: bool
                - chrome_user_data_dir: str
                - chrome_profile_directory: str
                - page_load_timeout: int
        """
        self.config = config
        self.driver = None

    def create_driver(self) -> uc.Chrome:
        """
        Tạo Chrome driver với full anti-detect features

        Returns:
            Chrome driver instance
            
        Raises:
            RuntimeError: Nếu không thể khởi tạo driver
        """
        max_retries = 3
        retry_delay = 2
        
        for attempt in range(max_retries):
            try:
                options = self._build_chrome_options()

                # Tự động detect Chrome version
                chrome_version = get_chrome_version()
                
                # Khởi tạo undetected-chromedriver với auto version detection
                logger.info(f"🔧 Initializing Chrome driver (attempt {attempt + 1}/{max_retries})...")
                if chrome_version:
                    logger.info(f"📌 Using Chrome version: {chrome_version}")
                
                self.driver = uc.Chrome(
                    options=options,
                    use_subprocess=True,  # Dùng subprocess để tránh lỗi version mismatch
                    version_main=chrome_version if chrome_version else None,  # Set version nếu detect được
                    driver_executable_path=None,  # Tự động download ChromeDriver
                    browser_executable_path=None  # Tự động detect Chrome path
                )

                # Đợi driver khởi động
                time.sleep(2)

                # Set timeout
                timeout = self.config.get('page_load_timeout', 30)
                if not isinstance(timeout, (int, float)) or timeout <= 0:
                    timeout = 30
                self.driver.set_page_load_timeout(timeout)

                logger.info("✅ Chrome driver initialized successfully")
                return self.driver

            except Exception as e:
                error_msg = str(e).lower()
                
                # Kiểm tra nếu là lỗi version mismatch
                is_version_error = (
                    'version' in error_msg and 
                    ('supports chrome version' in error_msg or 'chromedriver only supports' in error_msg)
                )
                
                if is_version_error and attempt < max_retries - 1:
                    logger.warning(f"⚠️ Version mismatch detected (attempt {attempt + 1}/{max_retries})")
                    logger.info(f"⏳ Waiting {retry_delay}s before retry...")
                    logger.info("💡 Trying to auto-update ChromeDriver...")
                    
                    # Cleanup driver nếu có
                    if self.driver:
                        try:
                            self.driver.quit()
                        except:
                            pass
                        self.driver = None
                    
                    # Xóa cached ChromeDriver để force re-download
                    try:
                        import os
                        import shutil
                        cache_dir = os.path.join(os.path.expanduser('~'), 'AppData', 'Roaming', 'undetected_chromedriver')
                        if os.path.exists(cache_dir):
                            logger.info(f"🗑️ Clearing ChromeDriver cache: {cache_dir}")
                            shutil.rmtree(cache_dir, ignore_errors=True)
                    except Exception as cleanup_error:
                        logger.debug(f"Could not clear cache: {cleanup_error}")
                    
                    time.sleep(retry_delay)
                    continue
                else:
                    error_msg_full = f"Failed to initialize driver: {str(e)}"
                    logger.error(f"❌ ERROR: {error_msg_full}")
                    if attempt == max_retries - 1:
                        raise RuntimeError(error_msg_full) from e
                    raise RuntimeError(error_msg_full) from e

    def _build_chrome_options(self) -> uc.ChromeOptions:
        """Build Chrome options với anti-detect"""
        options = uc.ChromeOptions()

        # Headless mode
        if self.config.get('headless', False):
            options.add_argument('--headless=new')
            logger.info("Running in headless mode")

        # Chrome profile (để giữ cookies, login state)
        if self.config.get('use_chrome_profile', False):
            user_data_dir = self.config.get('chrome_user_data_dir')
            profile_dir = self.config.get('chrome_profile_directory', 'Default')

            if user_data_dir:
                options.add_argument(f'--user-data-dir={user_data_dir}')
                options.add_argument(f'--profile-directory={profile_dir}')
                logger.info(f"Using Chrome profile: {profile_dir}")
                logger.warning("Note: Close all Chrome windows before running!")

        # Anti-detect arguments
        anti_detect_args = [
            '--disable-blink-features=AutomationControlled',  # Tắt automation flag
            '--disable-dev-shm-usage',                        # Tránh lỗi memory
            '--no-sandbox',                                   # Bỏ sandbox
            '--disable-gpu',                                  # Tắt GPU
            '--disable-notifications',                        # Tắt thông báo
            '--disable-popup-blocking',                       # Cho phép popup
            '--start-maximized',                              # Full screen
            '--disable-web-security',                         # Bỏ web security
            '--disable-features=IsolateOrigins,site-per-process',
            '--remote-debugging-port=9222',                   # Debug port
        ]

        for arg in anti_detect_args:
            options.add_argument(arg)

        # Random User-Agent
        try:
            ua = UserAgent().random
            options.add_argument(f'user-agent={ua}')
            logger.debug(f"Using User-Agent: {ua[:50]}...")
        except Exception as e:
            # Fallback UA nếu UserAgent() fail
            logger.warning(f"Không thể tạo random User-Agent: {e}, sử dụng fallback")
            options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')

        return options

    def random_delay(self, min_sec: float = 1.0, max_sec: float = 3.0) -> None:
        """
        Delay ngẫu nhiên để giả lập hành vi người dùng

        Args:
            min_sec: Thời gian tối thiểu (giây)
            max_sec: Thời gian tối đa (giây)
            
        Raises:
            ValueError: Nếu min_sec > max_sec hoặc giá trị âm
        """
        if min_sec < 0 or max_sec < 0:
            raise ValueError("Thời gian delay không thể âm")
        if min_sec > max_sec:
            raise ValueError(f"min_sec ({min_sec}) không thể lớn hơn max_sec ({max_sec})")
        
        delay = random.uniform(min_sec, max_sec)
        time.sleep(delay)

    def scroll_page(self, scroll_pause: float = 0.5, times: int = 1) -> None:
        """
        Cuộn trang từ từ để load dynamic content

        Args:
            scroll_pause: Thời gian dừng sau mỗi lần cuộn
            times: Số lần cuộn (1 = cuộn xuống bottom 1 lần)
        """
        if not self.driver:
            logger.warning("Driver chưa được khởi tạo, không thể cuộn trang")
            return

        if times < 1:
            logger.warning(f"Số lần cuộn không hợp lệ: {times}")
            return

        try:
            for _ in range(times):
                # Lấy chiều cao trang
                total_height = self.driver.execute_script("return document.body.scrollHeight")

                # Cuộn xuống bottom
                self.driver.execute_script(f"window.scrollTo(0, {total_height});")

                # Đợi load content
                time.sleep(scroll_pause)

        except Exception as e:
            logger.debug(f"Scroll failed: {str(e)}")

    def scroll_to_element(self, element: WebElement) -> None:
        """
        Cuộn tới element cụ thể

        Args:
            element: WebElement cần cuộn tới
        """
        if not self.driver:
            logger.warning("Driver chưa được khởi tạo, không thể cuộn tới element")
            return

        if not element:
            logger.warning("Element không hợp lệ")
            return

        try:
            self.driver.execute_script("arguments[0].scrollIntoView(true);", element)
            time.sleep(0.3)
        except Exception as e:
            logger.debug(f"Scroll to element failed: {str(e)}")

    def move_mouse_randomly(self) -> None:
        """
        Di chuyển chuột ngẫu nhiên để giả lập người dùng
        """
        if not self.driver:
            logger.debug("Driver chưa được khởi tạo, không thể di chuyển chuột")
            return

        try:
            from selenium.webdriver.common.action_chains import ActionChains

            # Di chuyển chuột tới vị trí ngẫu nhiên
            x_offset = random.randint(100, 500)
            y_offset = random.randint(100, 500)

            actions = ActionChains(self.driver)
            actions.move_by_offset(x_offset, y_offset)
            actions.perform()

        except Exception as e:
            logger.debug(f"Move mouse randomly failed: {str(e)}")

    def simulate_human_typing(self, element: WebElement, text: str) -> None:
        """
        Gõ text từ từ như người thật

        Args:
            element: WebElement input field
            text: Text cần gõ
        """
        if not self.driver:
            logger.warning("Driver chưa được khởi tạo, không thể gõ text")
            return

        if not element:
            logger.warning("Element không hợp lệ")
            return

        if not isinstance(text, str):
            logger.warning(f"Text phải là string, nhận được: {type(text)}")
            return

        try:
            element.clear()

            for char in text:
                element.send_keys(char)
                time.sleep(random.uniform(0.05, 0.15))  # Delay giữa các ký tự

        except Exception as e:
            logger.debug(f"Typing simulation failed: {str(e)}")
            # Fallback: Gõ bình thường
            try:
                element.clear()
                element.send_keys(text)
            except Exception as fallback_error:
                logger.error(f"Fallback typing cũng thất bại: {str(fallback_error)}")

    def inject_stealth_js(self) -> None:
        """
        Inject JavaScript để ẩn dấu vết automation
        """
        if not self.driver:
            logger.warning("Driver chưa được khởi tạo, không thể inject stealth JS")
            return

        stealth_js = """
        // Ghi đè webdriver property
        Object.defineProperty(navigator, 'webdriver', {
            get: () => undefined
        });

        // Fake permissions
        const originalQuery = window.navigator.permissions.query;
        window.navigator.permissions.query = (parameters) => (
            parameters.name === 'notifications' ?
                Promise.resolve({ state: Notification.permission }) :
                originalQuery(parameters)
        );

        // Fake plugins
        Object.defineProperty(navigator, 'plugins', {
            get: () => [1, 2, 3, 4, 5]
        });

        // Fake languages
        Object.defineProperty(navigator, 'languages', {
            get: () => ['en-US', 'en']
        });
        """

        try:
            self.driver.execute_script(stealth_js)
            logger.debug("Stealth JS injected")
        except Exception as e:
            logger.debug(f"Stealth JS injection failed: {str(e)}")

    def close(self) -> None:
        """
        Đóng driver
        
        Handles exceptions gracefully để không crash khi cleanup
        """
        if self.driver:
            try:
                self.driver.quit()
                logger.info("Driver closed")
            except Exception as e:
                logger.debug(f"Error closing driver: {str(e)}")
            finally:
                self.driver = None

    def __enter__(self):
        """Context manager support"""
        self.create_driver()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager cleanup"""
        self.close()

