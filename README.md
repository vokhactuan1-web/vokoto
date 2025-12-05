# 🚀 Multi-Platform Product Scraper (TikTok + Etsy)

Scrape sản phẩm đa nền tảng và ghi trực tiếp vào Google Sheets. Cấu hình qua JSON, driver tự khớp phiên bản Chrome.

## 1) Cấu trúc gọn
```
src/
  core/        # browser_manager, platform_detector, scraper_factory, selector_loader, base_scraper
  scrapers/    # tiktok_shop_scraper.py, etsy_scraper.py
  io/          # google_sheet_handler.py, cache_handler.py
  utils/       # selector_helper.py, human_behavior.py, screen_overlay.py
  config/      # selectors.json, selectors_config.py
  logging/     # logger_setup.py
main.py        # entrypoint
config.json    # cấu hình chính (JSON)
requirements.txt
```

Đã bỏ: `config.ini`, `settings.py`, `runtime_utils.py`, các thư mục rỗng.

## 2) Yêu cầu
- Python 3.10+
- Chrome đã cài sẵn (browser_manager tự detect version & tải đúng ChromeDriver).
- `credentials.json` (Google Service Account) đặt cùng thư mục gốc, đã share sheet với service account.

## 3) Cài đặt nhanh
```bash
pip install -r requirements.txt
```

## 4) Cấu hình (`config.json`)
```json
{
  "google_sheet": {
    "sheet_id": "YOUR_SHEET_ID",
    "gid": "0",
    "credentials_file": "credentials.json",
    "sheet_name": "",
    "worksheet_name": "",
    "sheet_url": ""
  },
  "scraper": {
    "page_load_timeout": 30,
    "delay_between_requests": 3,
    "headless": false,
    "use_chrome_profile": false,
    "chrome_user_data_dir": "",
    "chrome_profile_directory": "Default"
  },
  "logging": {
    "log_level": "INFO",
    "log_file": "logs/spy_product.log"
  }
}
```

## 5) Chạy
```bash
python main.py
```
- Tool tự nhận diện platform, dùng 1 shared Chrome driver cho tất cả scrapers, hiển thị overlay, lưu kết quả vào Google Sheet.

## 6) Google Sheet (các cột chính)
- A: Link
- B: Platform
- C: Id
- D: Name
- E: Giá bán
- F: Lượt bán/Reviews
- G: Rating
- H: Mô tả
- I: Link ảnh (nhiều URL, xuống dòng)
- J: Status

## 7) Selectors
- TikTok & Etsy trong `src/config/selectors.json`.
- Đã bổ sung thêm selector cho TikTok `shop_info`. Nếu thiếu, chỉnh tại `tiktok.shop_info`.
- Muốn thêm platform mới: thêm selectors, thêm enum `SiteType`, tạo scraper mới, đăng ký trong `scraper_factory`.

## 8) Bảo mật
- Không commit: `credentials.json`, `logs/`, `output/`.

## 9) Khắc phục driver
- Nếu lỗi version mismatch: nâng cấp Chrome, hoặc xóa cache:  
  `Remove-Item "$env:APPDATA\undetected_chromedriver" -Recurse -Force`

## 10) Trạng thái hiện tại
- Đã scrape mẫu TikTok & Etsy thành công (success 100% trên run gần nhất).

---
*Developed for multi-platform scraping with anti-detect + Google Sheets integration.*