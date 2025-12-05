"""
Human Behavior Simulator - Mô phỏng hành vi người dùng tránh anti-bot
"""
import time
import random
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException, ElementNotInteractableException
import logging

logger = logging.getLogger(__name__)

TYPING_SPEED_MIN = 0.05
TYPING_SPEED_MAX = 0.15
SCROLL_SMOOTH_STEPS = 20
READ_TIME_PER_SECTION = (2.0, 5.0)
READ_SECTIONS_RANGE = (3, 5)
HOVER_PROBABILITY = 0.6
SCROLL_BACK_PROBABILITY = 0.3
POPUP_CHECK_DELAY = (0.5, 1.0)


class HumanBehavior:
    """Mô phỏng hành vi người dùng thật"""
    
    def __init__(self, driver):
        self.driver = driver
        self.actions = ActionChains(driver)
        
    def random_delay(self, min_seconds=1.0, max_seconds=3.0):
        delay = random.uniform(min_seconds, max_seconds)
        logger.debug(f"⏳ Đợi {delay:.1f}s...")
        time.sleep(delay)
        
    def human_type(self, element, text, typing_speed_range=(TYPING_SPEED_MIN, TYPING_SPEED_MAX)):
        logger.debug(f"⌨️  Gõ text: '{text[:30]}...'")
        element.clear()
        for idx, char in enumerate(text, 1):
            element.send_keys(char)
            if idx % 10 == 0:
                logger.debug(f"   ➜ Đã gõ {idx}/{len(text)} ký tự...")
            time.sleep(random.uniform(*typing_speed_range))
        logger.debug(f"   ✓ Hoàn thành")
            
    def smooth_scroll(self, scroll_amount, duration=1.0):
        """Scroll mượt giống người thật - không đều, có dao động"""
        direction = "xuống" if scroll_amount > 0 else "lên"
        logger.debug(f"📜 Scroll {direction} {abs(int(scroll_amount))}px...")
        
        # Tăng số bước để mượt hơn
        steps = random.randint(25, 35)
        base_step = scroll_amount / steps
        base_delay = duration / steps
        
        for i in range(steps):
            # Thêm dao động ngẫu nhiên vào mỗi bước (giống chuột người thật)
            variation = random.uniform(0.7, 1.3)
            actual_step = base_step * variation
            
            # Đôi khi dừng giữa chừng
            if i > 0 and i % random.randint(8, 12) == 0:
                time.sleep(random.uniform(0.05, 0.15))
            
            self.driver.execute_script(f"window.scrollBy(0, {actual_step});")
            
            # Delay cũng dao động
            delay_variation = random.uniform(0.8, 1.2)
            time.sleep(base_delay * delay_variation)
            
    def random_scroll_page(self):
        """Scroll như người dùng thật - chậm rãi, có nghỉ, có lướt ngược"""
        logger.info("📜 Scroll trang ngẫu nhiên...")
        page_height = self.driver.execute_script("return document.body.scrollHeight")
        viewport_height = self.driver.execute_script("return window.innerHeight")
        
        # Scroll xuống chậm hơn, chia thành nhiều đoạn nhỏ
        num_scrolls = random.randint(2, 3)
        for i in range(num_scrolls):
            scroll_down = random.randint(int(viewport_height * 0.15), int(viewport_height * 0.3))
            duration = random.uniform(1.2, 2.0)  # Chậm hơn
            self.smooth_scroll(scroll_down, duration=duration)
            
            # Nghỉ giữa các lần scroll
            time.sleep(random.uniform(0.3, 0.8))
            
            # Đôi khi di chuột
            if random.random() < 0.4:
                self.move_mouse_randomly()
                time.sleep(random.uniform(0.2, 0.4))
        
        # Pause đọc nội dung
        self.random_delay(0.8, 1.5)
        
        # Scroll lên lại (tăng tỷ lệ)
        if random.random() < 0.5:
            logger.info("🔄 Scroll lên lại...")
            scroll_up = random.randint(int(viewport_height * 0.15), int(viewport_height * 0.4))
            self.smooth_scroll(-scroll_up, duration=random.uniform(0.8, 1.5))
            self.random_delay(0.4, 1.0)
            
    def move_mouse_randomly(self, smooth=True):
        """Di chuyển chuột giống người thật - có đường cong, không nhảy cóc"""
        try:
            width = self.driver.execute_script("return window.innerWidth")
            height = self.driver.execute_script("return window.innerHeight")
            
            if smooth:
                # Lấy vị trí hiện tại (giả định)
                start_x = random.randint(100, width - 100)
                start_y = random.randint(100, height - 100)
                
                # Vị trí đích
                end_x = random.randint(100, width - 100)
                end_y = random.randint(100, height - 100)
                
                logger.debug(f"🖱️ Di chuyển chuột ({start_x},{start_y}) → ({end_x},{end_y})")
                
                # Di chuyển từng bước nhỏ (tạo đường cong)
                steps = random.randint(8, 15)
                for i in range(steps + 1):
                    progress = i / steps
                    # Thêm biến động để tạo đường cong tự nhiên
                    noise_x = random.uniform(-10, 10) if i > 0 and i < steps else 0
                    noise_y = random.uniform(-10, 10) if i > 0 and i < steps else 0
                    
                    current_x = int(start_x + (end_x - start_x) * progress + noise_x)
                    current_y = int(start_y + (end_y - start_y) * progress + noise_y)
                    
                    script = f"""
                    var event = new MouseEvent('mousemove', {{
                        'view': window, 'bubbles': true, 'cancelable': true,
                        'clientX': {current_x}, 'clientY': {current_y}
                    }});
                    document.dispatchEvent(event);
                    """
                    self.driver.execute_script(script)
                    time.sleep(random.uniform(0.01, 0.03))
            else:
                # Di chuyển nhanh (dùng cho TikTok)
                x = random.randint(100, width - 100)
                y = random.randint(100, height - 100)
                logger.debug(f"🖱️ Di chuyển chuột đến ({x}, {y})")
                script = f"""
                var event = new MouseEvent('mousemove', {{
                    'view': window, 'bubbles': true, 'cancelable': true,
                    'clientX': {x}, 'clientY': {y}
                }});
                document.dispatchEvent(event);
                """
                self.driver.execute_script(script)
        except Exception as e:
            logger.debug(f"⚠️ Không thể di chuyển chuột: {e}")
            
    def hover_random_elements(self, max_hovers=2):
        logger.debug("👀 Hover qua các phần tử...")
        try:
            selectors = ["h1", "h2", "h3", "p", "span", ".product-title", ".product-name", ".price"]
            all_elements = []
            for selector in selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    visible_elements = [e for e in elements if e.is_displayed() and e.text.strip()]
                    all_elements.extend(visible_elements[:3])
                except:
                    continue
                    
            if all_elements:
                num_hovers = random.randint(1, min(max_hovers, len(all_elements)))
                elements_to_hover = random.sample(all_elements, num_hovers)
                for idx, element in enumerate(elements_to_hover, 1):
                    try:
                        ActionChains(self.driver).move_to_element(element).perform()
                        logger.debug(f"   ✓ Hover {idx}/{num_hovers}")
                        self.random_delay(0.3, 0.8)
                    except:
                        continue
            else:
                logger.debug("   ⚠️ Không tìm thấy element")
        except Exception as e:
            logger.debug(f"⚠️ Không thể hover: {e}")
            
    def click_empty_space(self):
        logger.info("👆 Click vào khoảng trống...")
        try:
            self.driver.execute_script("""
                var event = new MouseEvent('click', {
                    'view': window, 'bubbles': true, 'cancelable': true
                });
                document.body.dispatchEvent(event);
            """)
            self.random_delay(0.2, 0.5)
        except Exception as e:
            logger.warning(f"⚠️ Không thể click: {e}")
    
    def read_title_area(self):
        logger.debug("   📰 Đọc tiêu đề...")
        try:
            title_selectors = ["h1", "h2.title", ".product-name", ".article-title"]
            for selector in title_selectors:
                try:
                    title = self.driver.find_element(By.CSS_SELECTOR, selector)
                    if title.is_displayed():
                        self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", title)
                        self.random_delay(0.5, 1.0)
                        title_length = len(title.text)
                        read_time = min(3.0, max(1.0, title_length / 20))
                        logger.debug(f"      ➜ '{title.text[:50]}...' ({read_time:.1f}s)")
                        self.random_delay(read_time * 0.8, read_time * 1.2)
                        break
                except:
                    continue
        except Exception as e:
            logger.debug(f"Không đọc được title: {e}")
    
    def look_at_images(self):
        logger.debug("   🖼️  Xem hình ảnh...")
        try:
            images = self.driver.find_elements(By.CSS_SELECTOR, "img[src]:not([width='1']):not([height='1'])")
            visible_images = [img for img in images if img.is_displayed() and img.size['height'] > 50]
            
            if visible_images:
                num_to_view = min(random.randint(1, 2), len(visible_images))
                images_to_view = random.sample(visible_images, num_to_view)
                for idx, img in enumerate(images_to_view, 1):
                    try:
                        self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", img)
                        logger.debug(f"      ➜ Nhìn ảnh {idx}/{num_to_view}")
                        self.random_delay(1.0, 2.5)
                        if random.random() < 0.6:
                            ActionChains(self.driver).move_to_element(img).perform()
                            self.random_delay(0.3, 0.7)
                    except:
                        continue
            else:
                logger.debug("      ⊘ Không có ảnh")
        except Exception as e:
            logger.debug(f"Không xem được ảnh: {e}")
    
    def simulate_reading(self):
        logger.info("📖 BẮT ĐẦU ĐỌC NỘI DUNG...")
        logger.info("─" * 60)
        try:
            page_height = self.driver.execute_script("return document.body.scrollHeight")
            viewport_height = self.driver.execute_script("return window.innerHeight")
            
            logger.info("\n[BƯỚC 1] 📰 ĐỌC TIÊU ĐỀ")
            self.read_title_area()
            
            if random.random() < 0.7:
                logger.info("\n[BƯỚC 2] 🖼️  XEM HÌNH ẢNH")
                self.look_at_images()
            
            logger.info("\n[BƯỚC 3] 📝 ĐỌC NỘI DUNG")
            self.driver.execute_script("window.scrollTo({top: 0, behavior: 'smooth'});")
            self.random_delay(0.5, 1.0)
            
            num_sections = random.randint(*READ_SECTIONS_RANGE)
            logger.info(f"   ➜ Đọc {num_sections} đoạn...")
            
            for i in range(num_sections):
                section_num = i + 1
                logger.info(f"\n   📄 [ĐOẠN {section_num}/{num_sections}]")
                
                # Scroll chậm hơn, tự nhiên hơn
                scroll_amount = random.randint(200, 400)
                duration = random.uniform(1.8, 2.5)  # Tăng từ 1.2-2.0 lên 1.8-2.5
                logger.info(f"      ↓ Scroll {scroll_amount}px (trong {duration:.1f}s)")
                self.smooth_scroll(scroll_amount, duration=duration)
                
                # Đọc lâu hơn
                read_time = random.uniform(*READ_TIME_PER_SECTION)
                logger.info(f"      ⏱️  Đọc {read_time:.1f}s")
                self.random_delay(read_time * 0.9, read_time * 1.1)
                
                # Tăng tỷ lệ các hành động tự nhiên
                action_chance = random.random()
                if action_chance < 0.4:  # Tăng từ 0.3 lên 0.4
                    logger.info(f"      🔄 Scroll lại (đọc kỹ)")
                    self.smooth_scroll(-100, duration=random.uniform(1.0, 1.5))
                    self.random_delay(1.0, 2.0)
                    self.smooth_scroll(100, duration=random.uniform(1.0, 1.5))
                elif action_chance < 0.7:  # Tăng từ 0.5 lên 0.7
                    logger.info(f"      🖱️  Di chuột")
                    self.move_mouse_randomly(smooth=True)
                    time.sleep(random.uniform(0.2, 0.4))
                elif action_chance < 0.85:  # Tăng từ 0.65 lên 0.85
                    logger.info(f"      👆 Hover text")
                    try:
                        paragraphs = self.driver.find_elements(By.CSS_SELECTOR, "p, .content, .description")
                        visible_p = [p for p in paragraphs if p.is_displayed() and len(p.text) > 20]
                        if visible_p:
                            ActionChains(self.driver).move_to_element(random.choice(visible_p)).perform()
                            self.random_delay(0.5, 1.0)
                    except:
                        pass
                
                if section_num < num_sections:
                    logger.info(f"      ⏸️  Nghỉ")
                    self.random_delay(0.8, 2.0)  # Tăng từ 0.5-1.5 lên 0.8-2.0
            
            logger.info("\n[BƯỚC 4] ⬇️  XEM CUỐI")
            logger.info("   ➜ Scroll cuối trang")
            target_position = page_height * random.uniform(0.6, 0.8)
            current = self.driver.execute_script("return window.pageYOffset")
            scroll_needed = target_position - current
            if scroll_needed > 0:
                duration = random.uniform(2.0, 3.5)  # Tăng từ 1.5-2.5 lên 2.0-3.5
                self.smooth_scroll(scroll_needed, duration=duration)
                view_time = random.uniform(2.0, 4.0)  # Tăng từ 1.5-3.0 lên 2.0-4.0
                logger.info(f"   ⏱️  Xem {view_time:.1f}s")
                self.random_delay(view_time * 0.9, view_time * 1.1)
            
            logger.info("\n" + "─" * 60)
            logger.info("✅ HOÀN THÀNH")
        except Exception as e:
            logger.warning(f"⚠️ Lỗi đọc: {e}")
    
    def check_and_close_popups(self):
        logger.info("🔍 Kiểm tra popup...")
        try:
            close_selectors = [
                "button.close", "button[aria-label='Close']", ".modal-close",
                ".popup-close", "[class*='close']", ".dismiss"
            ]
            found_popup = False
            for selector in close_selectors:
                try:
                    close_buttons = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    visible_buttons = [btn for btn in close_buttons if btn.is_displayed()]
                    if visible_buttons:
                        logger.info(f"   ⚠️  Phát hiện popup")
                        self.random_delay(*POPUP_CHECK_DELAY)
                        close_btn = visible_buttons[0]
                        logger.info(f"   ✖️  Đóng popup")
                        ActionChains(self.driver).move_to_element(close_btn).perform()
                        self.random_delay(0.2, 0.5)
                        close_btn.click()
                        logger.info(f"   ✓ Đã đóng")
                        self.random_delay(0.3, 0.7)
                        found_popup = True
                        break
                except:
                    continue
            if not found_popup:
                logger.info("   ✓ Không có popup")
        except Exception as e:
            logger.debug(f"Lỗi popup: {e}")
    
    def accept_cookies(self):
        logger.info("🍪 Kiểm tra cookies...")
        try:
            accept_selectors = [
                "button[id*='accept']", "button[class*='accept']",
                ".cookie-accept", "#cookie-accept"
            ]
            found_banner = False
            for selector in accept_selectors:
                try:
                    buttons = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    visible_buttons = [btn for btn in buttons if btn.is_displayed()]
                    if visible_buttons:
                        logger.info(f"   🍪 Phát hiện banner")
                        self.random_delay(0.5, 1.0)
                        accept_btn = visible_buttons[0]
                        logger.info(f"   ✓ Accept cookies")
                        ActionChains(self.driver).move_to_element(accept_btn).perform()
                        self.random_delay(0.2, 0.4)
                        accept_btn.click()
                        logger.info(f"   ✓ Đã chấp nhận")
                        self.random_delay(0.3, 0.6)
                        found_banner = True
                        break
                except:
                    continue
            if not found_banner:
                logger.info("   ✓ Không có banner")
        except Exception as e:
            logger.debug(f"Lỗi cookies: {e}")
    
    def act_confused(self):
        logger.info("😕 Hành động bối rối...")
        try:
            self.smooth_scroll(random.randint(100, 200), duration=0.5)
            self.random_delay(0.3, 0.6)
            self.smooth_scroll(-random.randint(150, 250), duration=0.6)
            self.random_delay(0.2, 0.5)
            self.smooth_scroll(random.randint(50, 100), duration=0.4)
            logger.info("   ✓ Hoàn thành")
        except Exception as e:
            logger.debug(f"Lỗi: {e}")
    
    def simulate_tab_switch(self, duration=2.0):
        logger.info("🔄 Mô phỏng chuyển tab...")
        try:
            # Mở tab Google thay vì about:blank để tự nhiên hơn
            self.driver.execute_script("window.open('https://www.google.com', '_blank');")
            self.driver.switch_to.window(self.driver.window_handles[-1])
            logger.info(f"   ➜ Chuyển tab khác")
            time.sleep(duration)
            self.driver.close()
            self.driver.switch_to.window(self.driver.window_handles[0])
            logger.info(f"   ➜ Quay lại")
            self.random_delay(0.3, 0.7)
        except Exception as e:
            logger.warning(f"⚠️  Lỗi: {e}")
            try:
                self.driver.switch_to.window(self.driver.window_handles[0])
            except:
                pass
    
    def simulate_browser_back_forward(self):
        logger.info("⏮️  Mô phỏng back/forward...")
        try:
            logger.info("   ⬅️  Back")
            self.driver.back()
            self.random_delay(1.0, 2.0)
            logger.info("   ➡️  Forward")
            self.driver.forward()
            self.random_delay(1.0, 2.0)
            logger.info("   ✓ Hoàn thành")
        except Exception as e:
            logger.warning(f"⚠️  Lỗi: {e}")
    
    def natural_pause(self, context=""):
        pause_time = random.uniform(0.8, 2.0)
        if context:
            logger.debug(f"⏸️  {context} ({pause_time:.1f}s)")
        else:
            logger.debug(f"⏸️  Dừng ({pause_time:.1f}s)")
        time.sleep(pause_time)
    
    def wait_for_element_visible(self, selector, by=By.CSS_SELECTOR, timeout=10):
        logger.info(f"⏳ Đợi element: {selector}")
        start_time = time.time()
        check_interval = 0.5
        while time.time() - start_time < timeout:
            try:
                element = self.driver.find_element(by, selector)
                if element.is_displayed():
                    logger.info(f"   ✓ Đã xuất hiện")
                    self.random_delay(0.3, 0.7)
                    return element
            except:
                pass
            time.sleep(check_interval)
            logger.debug(f"   ⌛ Đang đợi... ({time.time()-start_time:.1f}s)")
        logger.warning(f"   ⚠️  Timeout {timeout}s")
        return None
    
    def scroll_to_element(self, element, align="center"):
        logger.debug(f"🎯 Scroll đến element...")
        try:
            self.driver.execute_script(
                f"arguments[0].scrollIntoView({{behavior: 'smooth', block: '{align}'}});", 
                element
            )
            self.random_delay(0.5, 1.0)
            logger.debug(f"   ✓ Đã scroll")
        except Exception as e:
            logger.debug(f"   ⚠️  Lỗi: {e}")
    
    def click_like_human(self, element, description="element"):
        logger.info(f"👆 Click: {description}")
        try:
            self.scroll_to_element(element)
            logger.info(f"   ➜ Di chuột đến")
            ActionChains(self.driver).move_to_element(element).perform()
            self.random_delay(0.2, 0.5)
            logger.info(f"   ➜ Click")
            element.click()
            self.random_delay(0.3, 0.7)
            logger.info(f"   ✓ Đã click")
        except Exception as e:
            logger.error(f"   ✖️  Lỗi: {e}")
            raise
    
    def get_realistic_user_agent(self):
        user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        ]
        return random.choice(user_agents)
    
    def log_bot_score(self):
        try:
            score = self.driver.execute_script("""
                if (typeof window.botScore !== 'undefined') return window.botScore;
                if (typeof window._botScore !== 'undefined') return window._botScore;
                if (typeof window.antiBot !== 'undefined') return window.antiBot;
                return null;
            """)
            if score is not None:
                logger.info(f"🤖 Bot Score: {score}")
            else:
                logger.debug("Không phát hiện bot score")
        except Exception as e:
            logger.debug(f"Không check bot score: {e}")
    
    def get_page_info(self):
        try:
            info = {
                'url': self.driver.current_url,
                'title': self.driver.title,
                'page_height': self.driver.execute_script("return document.body.scrollHeight"),
                'viewport_height': self.driver.execute_script("return window.innerHeight"),
                'scroll_position': self.driver.execute_script("return window.pageYOffset"),
            }
            return info
        except Exception as e:
            logger.warning(f"Lỗi get page info: {e}")
            return {}
    
    def log_page_info(self):
        info = self.get_page_info()
        logger.info("📄 Thông tin trang:")
        logger.info(f"   URL: {info.get('url', 'N/A')}")
        logger.info(f"   Title: {info.get('title', 'N/A')[:60]}...")
        logger.info(f"   Height: {info.get('page_height', 'N/A')}px")
    
    def act_like_human_before_scrape(self):
        """HÀM CHÍNH - Mô phỏng hành vi người thật trước khi scrape (20-40s)"""
        logger.info("")
        logger.info("=" * 80)
        logger.info("🤖 BẮT ĐẦU MÔ PHỎNG HÀNH VI NGƯỜI DÙNG")
        logger.info("=" * 80)
        
        try:
            logger.info("\n" + "▼" * 80)
            logger.info("📍 GIAI ĐOẠN 1: VỪA VÀO TRANG")
            logger.info("▼" * 80)
            
            logger.info("\n[1.1] ⏳ Đợi trang tải...")
            self.random_delay(1.5, 2.5)
            self.accept_cookies()
            
            logger.info("\n[1.2] 👀 Nhìn tổng quan...")
            self.random_delay(1.0, 2.0)
            
            logger.info("\n[1.3] 🖱️  Di chuột")
            self.move_mouse_randomly()
            self.random_delay(0.5, 1.0)
            
            logger.info("\n" + "▼" * 80)
            logger.info("📍 GIAI ĐOẠN 2: KHÁM PHÁ")
            logger.info("▼" * 80)
            
            logger.info("\n[2.1] 📜 Scroll xem")
            self.random_scroll_page()
            
            logger.info("\n[2.2] 👁️  Hover phần tử")
            self.hover_random_elements(max_hovers=2)
            self.random_delay(0.5, 1.0)
            
            if random.random() < 0.3:
                logger.info("\n[2.3] 💭 Click khoảng trống")
                self.click_empty_space()
            else:
                logger.info("\n[2.3] ⊘ Bỏ qua click")
            
            logger.info("\n" + "▼" * 80)
            logger.info("📍 GIAI ĐOẠN 3: ĐỌC NỘI DUNG")
            logger.info("▼" * 80)
            
            logger.info("\n[3.1] 📖 Đọc chi tiết")
            self.simulate_reading()
            
            logger.info("\n" + "▼" * 80)
            logger.info("📍 GIAI ĐOẠN 4: HOÀN TẤT")
            logger.info("▼" * 80)
            
            logger.info("\n[4.1] ⬆️  Scroll lên đầu")
            self.driver.execute_script("window.scrollTo({top: 0, behavior: 'smooth'});")
            self.random_delay(0.8, 1.5)
            
            logger.info("\n[4.2] 🖱️  Di chuột cuối")
            self.move_mouse_randomly()
            self.random_delay(0.3, 0.7)
            
            logger.info("\n[4.3] ⏸️  Pause cuối")
            self.random_delay(0.5, 1.0)
            
            logger.info("\n" + "=" * 80)
            logger.info("✅ HOÀN THÀNH - SẴN SÀNG SCRAPE")
            logger.info("=" * 80)
            logger.info(f"⏱️  Tổng thời gian: ~20-40s")
            logger.info("🎯 Website nghĩ bạn là người thật")
            logger.info("=" * 80 + "\n")
            
        except Exception as e:
            logger.warning(f"⚠️ Lỗi mô phỏng: {e}")
            
    def quick_human_action(self):
        """Hành động nhanh cho lần scrape tiếp theo (3-5s)"""
        logger.info("")
        logger.info("─" * 70)
        logger.info("⚡ QUICK HUMAN ACTION")
        logger.info("─" * 70)
        
        try:
            logger.info("\n[1/5] 🔍 Check popup")
            self.check_and_close_popups()
            
            logger.info("\n[2/5] 📜 Scroll")
            self.random_scroll_page()
            
            if random.random() < 0.6:
                logger.info("\n[3/5] 🖱️  Di chuột")
                self.move_mouse_randomly()
            else:
                logger.info("\n[3/5] ⊘ Bỏ qua")
            
            if random.random() < 0.4:
                logger.info("\n[4/5] 👁️  Hover")
                self.hover_random_elements(max_hovers=1)
            else:
                logger.info("\n[4/5] ⊘ Bỏ qua")
            
            logger.info("\n[5/5] ⏱️  Pause")
            self.random_delay(0.5, 1.5)
            
            logger.info("─" * 70)
            logger.info("✓ Hoàn thành")
            logger.info("─" * 70 + "\n")
            
        except Exception as e:
            logger.debug(f"Lỗi: {e}")
    
    def ultra_quick_action(self, mode='etsy'):
        """
        Hành động cực nhanh nhưng vẫn tự nhiên
        - mode='etsy': 3-5s (tránh anti-bot Etsy, cẩn trọng hơn)
        - mode='tiktok': 1-1.5s (nhanh cho TikTok)
        """
        try:
            # Check popup
            self.check_and_close_popups()
            
            if mode == 'tiktok':
                # TikTok: nhanh nhưng tự nhiên (2-3s)
                self.random_delay(0.5, 0.8)
                
                # Scroll nhẹ để đọc
                num_scrolls = random.randint(1, 2)
                for _ in range(num_scrolls):
                    scroll_amount = random.randint(80, 150)
                    duration = random.uniform(0.7, 1.0)
                    self.smooth_scroll(scroll_amount, duration=duration)
                    time.sleep(random.uniform(0.3, 0.6))
                
                # Pause đọc
                self.random_delay(0.5, 1.0)
                
                # Đôi khi scroll lên lại
                if random.random() < 0.4:
                    scroll_up = random.randint(50, 100)
                    self.smooth_scroll(-scroll_up, duration=random.uniform(0.5, 0.8))
                    time.sleep(0.3)
            else:
                # Etsy: hành vi cẩn trọng hơn (3-5s)
                logger.debug("🛡️ Etsy mode - hành vi cẩn trọng")
                
                # 1. Đợi và di chuột (giống người thật vừa vào)
                self.random_delay(0.5, 0.8)
                self.move_mouse_randomly(smooth=True)
                time.sleep(random.uniform(0.3, 0.5))
                
                # 2. Scroll xuống chậm rãi (chia nhỏ thành 2-3 lần)
                num_scrolls = random.randint(2, 3)
                for _ in range(num_scrolls):
                    scroll_amount = random.randint(80, 150)
                    duration = random.uniform(0.8, 1.2)
                    self.smooth_scroll(scroll_amount, duration=duration)
                    time.sleep(random.uniform(0.2, 0.4))
                
                # 3. Đọc nội dung
                self.random_delay(0.8, 1.5)
                
                # 4. Đôi khi scroll lên lại (như đang xem kỹ)
                if random.random() < 0.4:
                    scroll_up = random.randint(50, 100)
                    self.smooth_scroll(-scroll_up, duration=random.uniform(0.6, 1.0))
                    time.sleep(random.uniform(0.3, 0.6))
                
                # 5. Di chuột lần cuối
                if random.random() < 0.6:
                    self.move_mouse_randomly(smooth=True)
                    time.sleep(0.2)
                
                # 6. Pause cuối cùng
                self.random_delay(0.5, 1.0)
                
        except Exception as e:
            logger.debug(f"Lỗi ultra quick: {e}")

