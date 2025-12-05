# Changelog (recent updates)

## 2025-12-05
- **Config**
  - Chuyển cấu hình chính sang `config.json`, xóa `config.ini`.
- **Dọn cấu trúc**
  - Xóa file thừa: `src/config/settings.py`, `src/utils/runtime_utils.py`, các thư mục rỗng domain/integrations/services.
- **Selectors**
  - Bổ sung thêm biến thể selector cho `tiktok.shop_info` trong `src/config/selectors.json`.
- **Browser/Driver**
  - `browser_manager.py` tự detect version Chrome và tự tải ChromeDriver phù hợp, thêm retry + clear cache khi mismatch.
- **README**
  - Viết lại README ngắn gọn cho scraper TikTok + Etsy, cập nhật cấu trúc dự án, hướng dẫn cài đặt/chạy, cấu hình JSON, lưu ý bảo mật và khắc phục driver.


