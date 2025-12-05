"""
Tab Overlay - THÔNG MINH v4: Chặn HOÀN TOÀN mọi tương tác + Chrome Window Detection
- Overlay tự động ẩn/hiện dựa trên:
  + Chrome window có active không (KHÔNG check tab visibility để tránh nhấp nháy)
- Khi chuyển sang app khác → overlay tắt topmost (không che)
- Khi quay lại Chrome → overlay bật topmost lại (chặn tương tác)
- GIỮ NGUYÊN overlay khi navigate giữa các trang (TikTok → Etsy)
- Chặn TẤT CẢ click/keyboard vào Chrome khi đang scrape
"""
import logging
import threading
import time
import tkinter as tk
from tkinter import ttk
from typing import Optional

try:
    import win32gui
    import win32con
    import win32process
    HAS_WIN32 = True
except ImportError:
    HAS_WIN32 = False
    logging.warning("⚠️ Cần cài: pip install pywin32")

logger = logging.getLogger(__name__)


class ScreenOverlay:
    """
    Overlay THÔNG MINH v3 - TAB DETECTION + CHẶN HOÀN TOÀN
    - Tự động ẩn/hiện dựa trên Chrome window + Tab visibility (document.hidden)
    - Khi tab đang scrape visible: topmost ON → overlay phủ lên
    - Khi chuyển tab khác hoặc app khác: topmost OFF → không che
    """
    
    def __init__(self):
        self.root = None
        self.is_active = False
        self.overlay_thread = None
        self.monitor_thread = None
        self.should_monitor = False
        
        self.status_label = None
        self.progress_label = None
        self.progress_bar = None
        self.main_frame = None  # Lưu main_frame để có thể update
        
        self.chrome_hwnd = None
        self.chrome_process_id = None
        self.browser_window_rect = None
        
        self.is_topmost = False  # Trạng thái topmost
        self.driver = None  # Lưu driver để check tab active
        
        self._root_initialized = False  # Flag để track xem root đã được tạo chưa
        
    def _find_chrome_window(self, driver):
        """Tìm window handle của Chrome đang chạy"""
        if not HAS_WIN32:
            logger.warning("⚠️ Không có win32gui, không tìm được Chrome window")
            return None
        
        if not driver:
            logger.warning("⚠️ Không có driver, không tìm được Chrome window")
            return None
        
        try:
            current_title = driver.title
            
            def find_window_by_title(hwnd, extra):
                if win32gui.IsWindowVisible(hwnd):
                    window_title = win32gui.GetWindowText(hwnd)
                    class_name = win32gui.GetClassName(hwnd)
                    
                    if "Chrome_WidgetWin" in class_name and current_title in window_title:
                        extra.append(hwnd)
                return True
            
            windows = []
            win32gui.EnumWindows(find_window_by_title, windows)
            
            if windows:
                hwnd = windows[0]
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                self.chrome_process_id = pid
                return hwnd
            else:
                logger.warning(f"⚠️ Không tìm thấy Chrome window với title: '{current_title}'")
                return None
                
        except Exception as e:
            logger.error(f"❌ Lỗi tìm Chrome window: {e}")
            return None
    
    def _get_window_rect(self, hwnd):
        """Lấy vị trí và kích thước của window"""
        if not HAS_WIN32 or not hwnd:
            return None
        
        try:
            if not win32gui.IsWindow(hwnd):
                logger.warning("⚠️ Window không còn tồn tại")
                return None
            
            rect = win32gui.GetWindowRect(hwnd)
            return {
                'x': rect[0],
                'y': rect[1],
                'width': rect[2] - rect[0],
                'height': rect[3] - rect[1]
            }
        except Exception as e:
            return None
    
    def _is_chrome_window_active(self):
        """
        Kiểm tra xem Chrome window có đang active không
        KHÔNG kiểm tra tab visibility (để tránh nhấp nháy khi navigate)
        """
        if not HAS_WIN32 or not self.chrome_hwnd:
            return False
        
        try:
            # Kiểm tra Chrome window có đang active không
            if not win32gui.IsWindow(self.chrome_hwnd):
                # Window đã đóng → dừng monitor
                if self.should_monitor:
                    self.should_monitor = False
                return False
            
            active_hwnd = win32gui.GetForegroundWindow()
            
            # Kiểm tra active window có phải Chrome không
            if active_hwnd == self.chrome_hwnd:
                return True
            
            # Kiểm tra nếu là tab khác trong cùng Chrome process
            try:
                _, active_pid = win32process.GetWindowThreadProcessId(active_hwnd)
                if active_pid == self.chrome_process_id:
                    return True
            except:
                pass
            
            return False
            
        except Exception:
            return False
    
    def _is_scrape_tab_active(self):
        """
        Kiểm tra xem TAB đang scrape có đang active không
        - Kiểm tra Chrome window active
        - Kiểm tra driver vẫn còn trỏ đúng tab (không bị switch sang tab khác)
        """
        if not HAS_WIN32 or not self.chrome_hwnd:
            return False
        
        try:
            # 1. Kiểm tra Chrome window có đang active không
            if not win32gui.IsWindow(self.chrome_hwnd):
                # Window đã đóng → dừng monitor
                if self.should_monitor:
                    self.should_monitor = False
                return False
            
            active_hwnd = win32gui.GetForegroundWindow()
            
            chrome_window_active = False
            if active_hwnd == self.chrome_hwnd:
                chrome_window_active = True
            else:
                # Kiểm tra nếu là tab khác trong cùng Chrome process
                try:
                    _, active_pid = win32process.GetWindowThreadProcessId(active_hwnd)
                    if active_pid == self.chrome_process_id:
                        chrome_window_active = True
                except:
                    pass
            
            # 2. Nếu Chrome window KHÔNG active → return False luôn
            if not chrome_window_active:
                return False
            
            # 3. Chrome window active → Kiểm tra tab có visible không (dùng JS)
            if self.driver:
                try:
                    # Dùng document.hidden để check tab có bị ẩn (switch sang tab khác) không
                    is_tab_visible = self.driver.execute_script("return !document.hidden;")
                    if not is_tab_visible:
                        # Tab bị ẩn (user chuyển sang tab khác trong Chrome)
                        return False
                    return True
                except:
                    # Driver không khả dụng hoặc lỗi → fallback về Chrome window active
                    return chrome_window_active
            
            # Fallback: Chỉ dựa vào Chrome window active
            return chrome_window_active
            
        except Exception as e:
            return False
    
    def _is_chrome_active(self):
        """
        DEPRECATED: Dùng _is_scrape_tab_active() thay thế
        Giữ lại để backward compatibility
        """
        return self._is_scrape_tab_active()
    
    def show(self, message="🤖 Đang scraping... Vui lòng không thao tác!", blocking=False, driver=None):
        """
        Hiển thị overlay THÔNG MINH - TÁI SỬ DỤNG Tk() INSTANCE
        
        Args:
            message: Thông báo hiển thị
            blocking: True = chạy trong main thread, False = chạy thread riêng
            driver: Selenium WebDriver (BẮT BUỘC để tìm Chrome window)
        """
        if not driver:
            logger.error("❌ Không có driver, không thể hiện overlay!")
            return
        
        try:
            _ = driver.current_window_handle
        except Exception as e:
            logger.error(f"❌ Driver không khả dụng: {e}")
            return
        
        # Lưu driver để check tab active
        self.driver = driver
        
        # Tìm Chrome window
        self.chrome_hwnd = self._find_chrome_window(driver)
        
        # Lấy vị trí Chrome window
        if self.chrome_hwnd:
            self.browser_window_rect = self._get_window_rect(self.chrome_hwnd)
        elif driver:
            try:
                self.browser_window_rect = {
                    'x': driver.get_window_position()['x'],
                    'y': driver.get_window_position()['y'],
                    'width': driver.get_window_size()['width'],
                    'height': driver.get_window_size()['height']
                }
            except Exception as e:
                logger.warning(f"⚠️ Không lấy được vị trí browser: {e}")
                self.browser_window_rect = None
        
        if not self.chrome_hwnd:
            logger.warning("⚠️ KHÔNG TÌM THẤY Chrome window - Smart monitor sẽ KHÔNG hoạt động!")
            logger.warning("⚠️ Overlay sẽ hiển thị ở chế độ fallback (không tự động ẩn/hiện)")
        
        # ⭐ QUAN TRỌNG: Kiểm tra xem root đã được tạo chưa
        if self._root_initialized and self.root is not None:
            try:
                # Kiểm tra root có còn tồn tại và valid không
                if self.root.winfo_exists():
                    # Root đã tồn tại, chỉ cập nhật nội dung (thread-safe)
                    
                    # ⭐ QUAN TRỌNG: Dùng root.after() để schedule update từ thread chạy mainloop()
                    def update_overlay():
                        try:
                            # Cập nhật message
                            if self.status_label:
                                self.status_label.config(text=message)
                            
                            # ⭐ QUAN TRỌNG: LUÔN cập nhật geometry khi tái sử dụng overlay
                            # để đảm bảo kích thước đúng (tránh overlay nhỏ xíu)
                            if self.browser_window_rect:
                                x = self.browser_window_rect['x']
                                y = self.browser_window_rect['y']
                                width = self.browser_window_rect['width']
                                height = self.browser_window_rect['height']
                                self.root.geometry(f"{width}x{height}+{x}+{y}")
                            
                            # Cập nhật geometry từ Chrome window nếu có
                            if self.chrome_hwnd:
                                new_rect = self._get_window_rect(self.chrome_hwnd)
                                if new_rect:
                                    self.browser_window_rect = new_rect
                                    x = new_rect['x']
                                    y = new_rect['y']
                                    width = new_rect['width']
                                    height = new_rect['height']
                                    self.root.geometry(f"{width}x{height}+{x}+{y}")
                            
                            # Hiển thị lại nếu đang bị ẩn
                            if not self.is_active:
                                self.root.deiconify()
                                self.root.lift()
                                self.root.attributes('-topmost', True)
                                self.is_topmost = True
                                self.is_active = True
                            
                            # Force update
                            self.root.update_idletasks()
                        except Exception as e:
                            logger.warning(f"⚠️ Lỗi khi cập nhật overlay: {e}")
                    
                    # Schedule update từ thread chạy mainloop()
                    self.root.after(0, update_overlay)
                    
                    # Khởi động monitor nếu chưa chạy
                    if self.chrome_hwnd and HAS_WIN32 and (not self.monitor_thread or not self.monitor_thread.is_alive()):
                        self._start_smart_monitor_v2()
                    
                    # Đánh dấu active
                    self.is_active = True
                    
                    return
            except Exception as e:
                logger.warning(f"⚠️ Root không còn valid: {e}, sẽ tạo mới...")
                # Reset flag để tạo mới
                self._root_initialized = False
                self.root = None
        
        # Root chưa được tạo hoặc không còn valid, tạo mới
        if blocking:
            self._create_overlay(message)
            # Kiểm tra sau khi tạo xong
            self._verify_overlay_displayed()
        else:
            # Chỉ tạo thread mới nếu chưa có thread đang chạy
            if not self.overlay_thread or not self.overlay_thread.is_alive():
                self.overlay_thread = threading.Thread(
                    target=self._create_overlay,
                    args=(message,),
                    daemon=True
                )
                self.overlay_thread.start()
                
                # Đợi một chút rồi kiểm tra overlay có được tạo không
                time.sleep(0.3)
                self._verify_overlay_displayed()
    
    def _update_overlay_content(self, message):
        """Cập nhật nội dung overlay (thread-safe)"""
        if not self.root or not self.root.winfo_exists():
            logger.warning("⚠️ Không thể cập nhật overlay: root không tồn tại")
            return
        
        try:
            # Cập nhật message
            if self.status_label:
                self.root.after(0, lambda: self.status_label.config(text=message))
            
            # Force update
            self.root.after(0, lambda: self.root.update_idletasks())
        except Exception as e:
            logger.warning(f"⚠️ Lỗi khi cập nhật overlay content: {e}")
    
    def _update_overlay_geometry(self):
        """Cập nhật vị trí và kích thước overlay (thread-safe)"""
        if not self.root or not self.root.winfo_exists() or not self.browser_window_rect:
            return
        
        try:
            x = self.browser_window_rect['x']
            y = self.browser_window_rect['y']
            width = self.browser_window_rect['width']
            height = self.browser_window_rect['height']
            
            self.root.after(0, lambda: self.root.geometry(f"{width}x{height}+{x}+{y}"))
            self.root.after(0, lambda: self.root.lift())
            self.root.after(0, lambda: self.root.attributes('-topmost', True))
            self.is_topmost = True
        except Exception as e:
            logger.warning(f"⚠️ Lỗi khi cập nhật overlay geometry: {e}")
    
    def _verify_overlay_displayed(self):
        """Kiểm tra overlay có thực sự hiển thị không (thread-safe)"""
        try:
            # Kiểm tra state cơ bản (thread-safe)
            if self.root is None:
                return False
            
            # Kiểm tra tkinter window (cần cẩn thận với threading)
            try:
                # Tkinter không thread-safe, nhưng winfo_exists() thường an toàn
                if not self.root.winfo_exists():
                    return False
                
                return True
            except RuntimeError:
                # Có thể xảy ra nếu gọi từ thread khác
                return self.is_active  # Dựa vào is_active nếu không kiểm tra được tkinter
        except Exception as e:
            logger.error(f"❌ [VERIFY] Lỗi khi kiểm tra overlay: {e}")
            import traceback
            logger.error(f"   Traceback: {traceback.format_exc()}")
            return False
    
    def _create_overlay(self, message):
        """Tạo cửa sổ overlay THÔNG MINH v2 - TÁI SỬ DỤNG Tk() INSTANCE"""
        try:
            # ⭐ QUAN TRỌNG: Chỉ tạo Tk() một lần duy nhất
            if not self._root_initialized or self.root is None:
                self.root = tk.Tk()
                self.root.title("Scraping in Progress")
                
                # Xóa border/title bar
                self.root.overrideredirect(True)
                
                # Nền đen mờ
                self.root.configure(bg='#000000')
                self.root.attributes('-alpha', 0.90)
                
                # ⭐ CHẶN TẤT CẢ CLICK/INPUT vào overlay
                def block_all_input(event):
                    """Chặn mọi input và không cho pass-through"""
                    return "break"
                
                # Bind tất cả event
                self.root.bind('<Button>', block_all_input)
                self.root.bind('<ButtonPress>', block_all_input)
                self.root.bind('<ButtonRelease>', block_all_input)
                self.root.bind('<Motion>', block_all_input)
                self.root.bind('<Key>', block_all_input)
                self.root.bind('<KeyPress>', block_all_input)
                self.root.bind('<KeyRelease>', block_all_input)
                self.root.bind('<Double-Button>', block_all_input)
                
                # Bind phím tắt
                self.root.bind('<Control-c>', lambda e: self.hide())
                self.root.bind('<Escape>', lambda e: self.hide())
                
                # Tạo UI elements
                self._create_ui_elements()
                
                self._root_initialized = True
            
            # ⭐ QUAN TRỌNG: Bắt đầu với topmost=True
            self.root.attributes('-topmost', True)
            self.is_topmost = True
            
            # Cập nhật geometry
            if self.browser_window_rect:
                x = self.browser_window_rect['x']
                y = self.browser_window_rect['y']
                width = self.browser_window_rect['width']
                height = self.browser_window_rect['height']
                
                self.root.geometry(f"{width}x{height}+{x}+{y}")
            else:
                # Fallback: toàn màn hình
                screen_width = self.root.winfo_screenwidth()
                screen_height = self.root.winfo_screenheight()
                self.root.geometry(f"{screen_width}x{screen_height}+0+0")
                logger.warning("⚠️ Không xác định được vị trí Chrome, dùng toàn màn hình")
            
            # Cập nhật message
            if self.status_label:
                self.status_label.config(text=message)
            
            # ⭐ Set focus vào overlay để chặn keyboard
            self.root.focus_force()
            self.root.lift()
            
            self.is_active = True
            
            # ⭐ KIỂM TRA overlay có thực sự hiển thị không
            try:
                self.root.update_idletasks()  # Force update để đảm bảo window được tạo
            except Exception:
                pass
            
            # 🔥 BẮT ĐẦU SMART MONITOR v2
            if self.chrome_hwnd and HAS_WIN32:
                self._start_smart_monitor_v2()
            
            # ⭐ QUAN TRỌNG: Chỉ chạy mainloop() nếu đây là lần đầu tạo root
            # mainloop() sẽ block thread này, nhưng đó là điều mong muốn
            # Khi root đã được tạo trước đó, mainloop() đã chạy rồi trong thread cũ
            if not hasattr(self, '_mainloop_running'):
                self._mainloop_running = True
                self.root.mainloop()
            
        except Exception as e:
            logger.error(f"❌ Lỗi tạo overlay: {e}")
            import traceback
            logger.error(f"❌ Traceback: {traceback.format_exc()}")
            self.is_active = False
            self._root_initialized = False
    
    def _create_ui_elements(self):
        """Tạo các UI elements của overlay (chỉ gọi một lần)"""
        if self.main_frame is not None:
            # UI đã được tạo, bỏ qua
            return
        
        # Frame chính
        self.main_frame = tk.Frame(self.root, bg='#1a1a1a', bd=2, relief='raised')
        self.main_frame.place(relx=0.5, rely=0.5, anchor='center', width=600, height=320)
        
        # Icon robot
        icon_label = tk.Label(
            self.main_frame,
            text="🤖",
            font=("Segoe UI Emoji", 48),
            bg='#1a1a1a',
            fg='#ffffff'
        )
        icon_label.pack(pady=15)
        
        # Tiêu đề
        title_label = tk.Label(
            self.main_frame,
            text="ĐANG SCRAPING",
            font=("Arial", 24, "bold"),
            bg='#1a1a1a',
            fg='#00ff00'
        )
        title_label.pack(pady=10)
        
        # Thông báo chính
        self.status_label = tk.Label(
            self.main_frame,
            text="🤖 Đang scraping...",
            font=("Arial", 13),
            bg='#1a1a1a',
            fg='#ffffff',
            wraplength=550,
            justify='center'
        )
        self.status_label.pack(pady=12)
        
        # Progress
        self.progress_label = tk.Label(
            self.main_frame,
            text="",
            font=("Arial", 11),
            bg='#1a1a1a',
            fg='#aaaaaa'
        )
        self.progress_label.pack(pady=5)
        
        # Progress bar
        style = ttk.Style()
        style.theme_use('default')
        style.configure(
            "Custom.Horizontal.TProgressbar",
            background='#00ff00',
            troughcolor='#333333',
            borderwidth=0,
            thickness=20
        )
        
        self.progress_bar = ttk.Progressbar(
            self.main_frame,
            style="Custom.Horizontal.TProgressbar",
            mode='indeterminate',
            length=500
        )
        self.progress_bar.pack(pady=12)
        self.progress_bar.start(10)
        
        # Hướng dẫn THÔNG MINH v4
        instruction_label = tk.Label(
            self.main_frame,
            text="✅ Overlay GIỮ NGUYÊN khi scraping\n"
                 "✅ Chuyển app khác → Overlay tắt topmost\n"
                 "✅ Quay lại Chrome → Overlay hiện lại",
            font=("Arial", 10),
            bg='#1a1a1a',
            fg='#00cc00',
            justify='center'
        )
        instruction_label.pack(pady=8)
        
        # Nút đóng khẩn cấp
        close_btn = tk.Button(
            self.main_frame,
            text="⛔ Đóng khẩn cấp (Ctrl+C)",
            font=("Arial", 9),
            bg='#ff0000',
            fg='#ffffff',
            command=self.hide,
            relief='flat'
        )
        close_btn.pack(pady=5)
    
    def _start_smart_monitor_v2(self):
        """
        🔥 SMART MONITOR v4 - CHROME WINDOW DETECTION (không check tab visibility)
        - Khi Chrome đang active: topmost ON → overlay phủ lên (GIỮ NGUYÊN khi navigate)
        - Khi chuyển app khác: topmost OFF → không che
        - KHÔNG kiểm tra tab visibility để tránh overlay nhấp nháy khi navigate
        """
        self.should_monitor = True
        
        def smart_monitor_v2():
            check_interval = 0.3
            
            while self.is_active and self.should_monitor and self.root:
                try:
                    # ⚠️ THAY ĐỔI: Chỉ kiểm tra Chrome window có active không
                    # KHÔNG kiểm tra tab visibility để tránh overlay nhấp nháy khi navigate
                    chrome_is_active = self._is_chrome_window_active()
                    
                    if chrome_is_active:
                        # Chrome đang active → BẬT topmost (overlay phủ lên)
                        if not self.is_topmost:
                            self.root.attributes('-topmost', True)
                            self.root.lift()
                            self.root.focus_force()  # Force focus để chặn input
                            self.is_topmost = True
                        
                        # Cập nhật vị trí nếu Chrome di chuyển
                        new_rect = self._get_window_rect(self.chrome_hwnd)
                        if new_rect and new_rect != self.browser_window_rect:
                            self.browser_window_rect = new_rect
                            x = new_rect['x']
                            y = new_rect['y']
                            width = new_rect['width']
                            height = new_rect['height']
                            self.root.geometry(f"{width}x{height}+{x}+{y}")
                    
                    else:
                        # Chrome KHÔNG active (chuyển app khác) → TẮT topmost
                        if self.is_topmost:
                            self.root.attributes('-topmost', False)
                            self.is_topmost = False
                    
                    time.sleep(check_interval)
                    
                except Exception:
                    break
        
        self.monitor_thread = threading.Thread(target=smart_monitor_v2, daemon=True)
        self.monitor_thread.start()
    
    def update_status(self, message):
        """Cập nhật thông báo trên overlay (thread-safe)"""
        if self.root and self.root.winfo_exists() and self.status_label:
            try:
                # Dùng root.after() để schedule update từ thread chạy mainloop()
                self.root.after(0, lambda: self.status_label.config(text=message))
            except:
                pass
    
    def update_progress(self, current, total, message=""):
        """Cập nhật progress (thread-safe)"""
        if self.root and self.root.winfo_exists() and self.progress_label:
            try:
                percent = int((current / total) * 100) if total > 0 else 0
                text = f"📊 Tiến độ: {current}/{total} ({percent}%)"
                if message:
                    text += f" - {message}"
                # Dùng root.after() để schedule update từ thread chạy mainloop()
                self.root.after(0, lambda: self.progress_label.config(text=text))
            except:
                pass
    
    def hide(self):
        """Ẩn overlay - TÁI SỬ DỤNG Tk() INSTANCE (không destroy)"""
        if not self.is_active:
            return
        
        # 1. Stop monitor TRƯỚC để tránh race condition
        self.should_monitor = False
        
        # 2. Đợi monitor thread kết thúc
        if self.monitor_thread and self.monitor_thread.is_alive():
            try:
                self.monitor_thread.join(timeout=2.0)
            except:
                pass
            self.monitor_thread = None
        
        # 3. ⭐ QUAN TRỌNG: Chỉ withdraw() thay vì destroy() để tái sử dụng
        if self.root and self.root.winfo_exists():
            try:
                # Withdraw ẩn window nhưng không destroy
                self.root.withdraw()
            except Exception:
                pass
        
        # 4. Reset state (nhưng GIỮ LẠI root, UI elements VÀ browser_window_rect)
        self.is_active = False
        # ⚠️ GIỮ LẠI: chrome_hwnd, chrome_process_id, browser_window_rect để tái sử dụng
        # self.chrome_hwnd = None  ← KHÔNG reset
        # self.chrome_process_id = None  ← KHÔNG reset
        # self.browser_window_rect = None  ← KHÔNG reset - GIỮ LẠI VỊ TRÍ!
        self.is_topmost = False
        # self.driver = None  ← GIỮ LẠI driver reference
        
        # ⭐ QUAN TRỌNG: KHÔNG reset root, status_label, progress_label, progress_bar, main_frame
        # để có thể tái sử dụng
    
    def is_showing(self):
        """Kiểm tra overlay có đang hiển thị không"""
        return self.is_active


# Global instance để dùng chung
_overlay_instance = None


def get_overlay():
    """Lấy instance overlay (singleton pattern)
    
    Nếu overlay hiện tại đang active, sẽ tự động giấu nó đi trước.
    Điều này giúp tránh việc một overlay đè lên overlay khác.  
    """
    global _overlay_instance
    
    # Nếu đã có instance, kiểm tra và cleanup nếu cần
    if _overlay_instance is not None:
        # Kiểm tra xem overlay có thực sự đang active và valid không
        overlay_valid = False
        if _overlay_instance.is_active and _overlay_instance.root is not None:
            try:
                if _overlay_instance.root.winfo_exists():
                    if _overlay_instance.overlay_thread and _overlay_instance.overlay_thread.is_alive():
                        overlay_valid = True
            except:
                pass
        
        # Nếu overlay không valid, cleanup
        if not overlay_valid:
            try:
                _overlay_instance.hide()
                time.sleep(0.3)  # Đợi cleanup hoàn toàn
            except Exception:
                pass
            finally:
                # Force reset instance
                _overlay_instance = None
    
    # Tạo mới nếu cần
    if _overlay_instance is None:
        _overlay_instance = ScreenOverlay()
        
    return _overlay_instance


def reset_overlay():
    """Reset global overlay instance (dùng khi cleanup)"""
    # Đảm bảo import time
    import time
    
    global _overlay_instance
    if _overlay_instance:
        try:
            # Cố gắng ẩn overlay hiện tại (nếu có)
            if _overlay_instance.is_active or _overlay_instance.root is not None:
                _overlay_instance.hide()
                
                # ⭐ QUAN TRỌNG: Đợi lâu hơn để đảm bảo thread dừng hoàn toàn
                time.sleep(0.5)
                
                # Đợi overlay thread kết thúc hoàn toàn
                if _overlay_instance.overlay_thread and _overlay_instance.overlay_thread.is_alive():
                    _overlay_instance.overlay_thread.join(timeout=3.0)
        except Exception:
            # Force cleanup nếu có lỗi
            try:
                if _overlay_instance.root is not None:
                    try:
                        _overlay_instance.root.quit()
                        _overlay_instance.root.destroy()
                    except:
                        pass
            except:
                pass
        
        # Xóa hoàn toàn instance cũ
        _overlay_instance = None


def show_overlay(message="🤖 Đang scraping... Vui lòng không thao tác!", driver=None):
    """Shortcut để hiển thị overlay"""
    overlay = get_overlay()
    overlay.show(message, driver=driver)


def hide_overlay():
    """Shortcut để ẩn overlay"""
    overlay = get_overlay()
    overlay.hide()


def update_overlay_status(message):
    """Shortcut để cập nhật status"""
    overlay = get_overlay()
    overlay.update_status(message)


def update_overlay_progress(current, total, message=""):
    """Shortcut để cập nhật progress"""
    overlay = get_overlay()
    overlay.update_progress(current, total, message)


class OverlayContext:
    """
    Context manager để tự động mở/đóng overlay
    
    Usage:
        with OverlayContext("Đang scraping...", driver=driver):
            # scraping code here
            pass
    """
    
    def __init__(self, message="🤖 Đang scraping...", driver=None):
        self.message = message
        self.driver = driver
        self.overlay = get_overlay()
    
    def __enter__(self):
        self.overlay.show(self.message, driver=self.driver)
        return self.overlay
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.overlay.hide()
        return False

