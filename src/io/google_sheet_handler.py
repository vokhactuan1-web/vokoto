import gspread
from google.oauth2.service_account import Credentials
import logging
import time

logger = logging.getLogger('TikTokScraper')

# Cache required_columns dictionary để tránh tạo lại nhiều lần
REQUIRED_COLUMNS = {
    'platform': 1,     # Cột B
    'id': 2,           # Cột C
    'category': 3,     # Cột D
    'name': 4,         # Cột E
    'original_price': 5,  # Cột F
    'discount': 6,     # Cột G
    'price': 7,        # Cột H
    'sold': 8,         # Cột I
    'rating': 9,       # Cột J
    'description': 10, # Cột K
    'images': 11,      # Cột L
    'shop_info': 12    # Cột M
}

class GoogleSheetHandler:
    """Class xử lý Google Sheet"""
    
    def __init__(
        self,
        credentials_file,
        sheet_name=None,
        worksheet_name=None,
        sheet_id=None,
        gid=None,
    ):
        """
        Khởi tạo Google Sheet Handler
        
        Args:
            credentials_file: Đường dẫn file credentials JSON
            sheet_name: Tên Google Sheet (optional nếu có sheet_id)
            worksheet_name: Tên worksheet (tab) - optional nếu có gid
            sheet_id: Spreadsheet ID (ưu tiên hơn sheet_name nếu có)
            gid: Worksheet GID (ưu tiên hơn worksheet_name nếu có)
        """
        self.credentials_file = credentials_file
        self.sheet_name = (sheet_name or '').strip()
        self.worksheet_name = (worksheet_name or '').strip()
        self.sheet_id = (sheet_id or '').strip()
        self.gid = None
        if gid not in (None, ''):
            try:
                self.gid = int(str(gid).replace('gid=', '').strip())
            except ValueError:
                raise ValueError(f"GID không hợp lệ: {gid}")
        self.worksheet = None
        self._data_cache = None  # Cache dữ liệu để tránh gọi API nhiều lần
        self._cache_timestamp = 0
        self._connect()
    
    def _connect(self):
        """Kết nối đến Google Sheet"""
        try:
            # Định nghĩa scopes
            scopes = [
                'https://www.googleapis.com/auth/spreadsheets',
                'https://www.googleapis.com/auth/drive'
            ]
            
            # Xác thực
            creds = Credentials.from_service_account_file(
                self.credentials_file, 
                scopes=scopes
            )
            client = gspread.authorize(creds)
            
            # Ưu tiên mở bằng sheet_id nếu có
            if self.sheet_id:
                sheet = client.open_by_key(self.sheet_id)
                logger.info(f"Đã kết nối bằng sheet_id: {self.sheet_id}")
            elif self.sheet_name:
                sheet = client.open(self.sheet_name)
                logger.info(f"Đã kết nối đến Google Sheet: {self.sheet_name}")
            else:
                raise ValueError("Cần cung cấp sheet_name hoặc sheet_id trong config")
            
            # Ưu tiên gid nếu có
            if self.gid is not None:
                self.worksheet = sheet.get_worksheet_by_id(self.gid)
                logger.info(f"Đã kết nối đến worksheet với gid={self.gid}")
            elif self.worksheet_name:
                if self.worksheet_name.startswith('gid='):
                    gid_str = self.worksheet_name.replace('gid=', '')
                    gid = int(gid_str)
                    self.worksheet = sheet.get_worksheet_by_id(gid)
                    logger.info(f"Đã kết nối đến worksheet với gid={gid}")
                else:
                    self.worksheet = sheet.worksheet(self.worksheet_name)
            else:
                self.worksheet = sheet.sheet1
                logger.info("Không cấu hình worksheet_name/gid, mặc định sheet đầu tiên (sheet1)")
            
        except Exception as e:
            logger.error(f"Lỗi khi kết nối Google Sheet: {str(e)}")
            raise
    
    def get_all_links(self, skip_processed=True):
        """
        Lấy tất cả links từ cột A (bắt đầu từ dòng 2)
        
        Args:
            skip_processed: Bỏ qua các link đã xử lý (có dấu ✓ ở cột M)
        
        Returns:
            list: Danh sách các link và row index
        """
        try:
            # Lấy tất cả giá trị từ cột A (links)
            all_links = self.worksheet.col_values(1)
            
            # Lấy tất cả giá trị từ cột M (status) nếu cần kiểm tra
            status_col = []
            if skip_processed:
                try:
                    status_col = self.worksheet.col_values(13)  # Cột M (13)
                except:
                    status_col = []
            
            # Bỏ qua header (dòng 1)
            links = []
            for idx, link in enumerate(all_links[1:], start=2):
                if link and link.strip():
                    # Kiểm tra status nếu cần
                    if skip_processed:
                        # Lấy status của dòng này (nếu có)
                        status = status_col[idx - 1] if (idx - 1) < len(status_col) else ''
                        
                        # Bỏ qua nếu đã xử lý (có dấu ✓)
                        if status.strip() == '✓':
                            logger.info(f"Bỏ qua dòng {idx} (đã xử lý): {link[:50]}...")
                            continue
                    
                    links.append({
                        'row': idx,
                        'link': link.strip()
                    })
            
            if skip_processed:
                logger.info(f"Đã lấy {len(links)} links chưa xử lý từ Google Sheet")
            else:
                logger.info(f"Đã lấy {len(links)} links từ Google Sheet")
            return links
            
        except Exception as e:
            logger.error(f"Lỗi khi lấy links từ Google Sheet: {str(e)}")
            return []
    
    def get_links_with_missing_data(self):
        """
        Lấy các links còn thiếu dữ liệu
        
        Returns:
            list: Danh sách các link cần cập nhật và các cột còn thiếu
        """
        try:
            # Lấy tất cả dữ liệu từ sheet (với cache)
            all_data = self._get_all_data_cached()
            
            links_to_process = []
            
            # Bỏ qua header (dòng 1)
            for idx, row_data in enumerate(all_data[1:], start=2):
                # Kiểm tra có link không (cột A)
                if not row_data or not row_data[0].strip():
                    continue
                
                link = row_data[0].strip()
                
                # Kiểm tra cột nào còn thiếu (sử dụng cached dictionary)
                missing_fields = []
                for field_name, col_idx in REQUIRED_COLUMNS.items():
                    # Kiểm tra nếu cột chưa có dữ liệu
                    if col_idx >= len(row_data) or not row_data[col_idx].strip():
                        missing_fields.append(field_name)
                
                # Nếu có cột thiếu, thêm vào danh sách
                if missing_fields:
                    links_to_process.append({
                        'row': idx,
                        'link': link,
                        'missing_fields': missing_fields
                    })
                    logger.info(f"Dòng {idx} thiếu: {', '.join(missing_fields)}")
            
            logger.info(f"Tìm thấy {len(links_to_process)} links thiếu dữ liệu")
            return links_to_process
            
        except Exception as e:
            logger.error(f"Lỗi khi kiểm tra dữ liệu thiếu: {str(e)}")
            return []
    
    def update_product_info(self, row, product_data, missing_fields=None):
        """
        Cập nhật thông tin sản phẩm vào Google Sheet
        
        Args:
            row: Số dòng cần cập nhật
            product_data: Dictionary chứa thông tin sản phẩm
            missing_fields: List các field còn thiếu (nếu None thì update tất cả)
        """
        try:
            # Mapping dữ liệu vào các cột:
            # A: Link (không update)
            # B: Nền tảng
            # C: ID
            # D: Category
            # E: Name
            # F: Giá gốc
            # G: Giảm giá
            # H: Giá bán thực tế
            # I: Lượt bán
            # J: Điểm đánh giá
            # K: Mô tả
            # L: Link ảnh (ngăn cách bằng ;)
            # M: Chi tiết shop (tên; điểm đánh giá; Món bán ra; Followers)
            
            # Lấy danh sách ảnh và nối lại bằng dấu ;
            images = product_data.get('images', [])
            images_str = ';'.join(images) if images else ''
            
            # Mapping field name -> column và value
            all_updates = {
                'platform': {'range': f'B{row}', 'values': [[product_data.get('platform', '')]]},
                'id': {'range': f'C{row}', 'values': [[product_data.get('id', '')]]},
                'category': {'range': f'D{row}', 'values': [[product_data.get('category', '')]]},
                'name': {'range': f'E{row}', 'values': [[product_data.get('name', '')]]},
                'original_price': {'range': f'F{row}', 'values': [[product_data.get('original_price', '')]]},
                'discount': {'range': f'G{row}', 'values': [[product_data.get('discount', '')]]},
                'price': {'range': f'H{row}', 'values': [[product_data.get('price', '')]]},
                'sold': {'range': f'I{row}', 'values': [[product_data.get('sold', '')]]},
                'rating': {'range': f'J{row}', 'values': [[product_data.get('rating', '')]]},
                'description': {'range': f'K{row}', 'values': [[product_data.get('description', '')]]},
                'images': {'range': f'L{row}', 'values': [[images_str]]},
                'shop_info': {'range': f'M{row}', 'values': [[product_data.get('shop_info', '')]]}
            }
            
            # Nếu có danh sách missing_fields, chỉ update những cột đó
            if missing_fields:
                updates = [all_updates[field] for field in missing_fields if field in all_updates]
                logger.info(f"Cập nhật {len(updates)} cột thiếu vào dòng {row}: {', '.join(missing_fields)}")
            else:
                # Update tất cả
                updates = list(all_updates.values())
                logger.info(f"Cập nhật toàn bộ thông tin vào dòng {row}")
            
            # Batch update để tối ưu
            if updates:
                self.worksheet.batch_update(updates)
                # Invalidate cache sau khi cập nhật
                self._data_cache = None
                logger.info(f"Đã cập nhật thành công dòng {row}")
            
        except Exception as e:
            logger.error(f"Lỗi khi cập nhật dòng {row}: {str(e)}")
            raise
    
    def _get_all_data_cached(self, force_refresh=False):
        """
        Lấy tất cả dữ liệu với cache để tránh gọi API nhiều lần
        
        Args:
            force_refresh: Nếu True, bỏ qua cache và lấy dữ liệu mới
            
        Returns:
            list: Tất cả dữ liệu từ sheet
        """
        # Cache trong 5 giây để tránh gọi API quá nhiều
        cache_duration = 5
        current_time = time.time()
        
        if force_refresh or self._data_cache is None or (current_time - self._cache_timestamp) > cache_duration:
            self._data_cache = self.worksheet.get_all_values()
            self._cache_timestamp = current_time
        
        return self._data_cache
    
    def get_next_row_with_missing_data(self, skip_rows=None):
        """
        Lấy hàng tiếp theo còn thiếu dữ liệu (xử lý từng hàng một)
        
        Args:
            skip_rows: Set các dòng cần bỏ qua (đã xử lý trong session này)
            
        Returns:
            dict: Thông tin hàng tiếp theo hoặc None nếu không còn
        """
        try:
            if skip_rows is None:
                skip_rows = set()
            
            # Lấy tất cả dữ liệu từ sheet (với cache)
            all_data = self._get_all_data_cached()
            
            # Bỏ qua header (dòng 1)
            for idx, row_data in enumerate(all_data[1:], start=2):
                # Bỏ qua nếu đã xử lý trong session này
                if idx in skip_rows:
                    continue
                
                # Kiểm tra có link không (cột A)
                if not row_data or not row_data[0].strip():
                    continue
                
                link = row_data[0].strip()
                
                # Kiểm tra cột nào còn thiếu (sử dụng cached dictionary)
                missing_fields = []
                for field_name, col_idx in REQUIRED_COLUMNS.items():
                    if col_idx >= len(row_data) or not row_data[col_idx].strip():
                        missing_fields.append(field_name)
                
                # Nếu có cột thiếu, trả về hàng này
                if missing_fields:
                    logger.info(f"Tìm thấy dòng {idx} thiếu: {', '.join(missing_fields)}")
                    return {
                        'row': idx,
                        'link': link,
                        'missing_fields': missing_fields
                    }
            
            # Không còn hàng nào thiếu dữ liệu
            return None
            
        except Exception as e:
            logger.error(f"Lỗi khi tìm hàng tiếp theo: {str(e)}")
            return None
    
    def mark_as_processed(self, row, status='✓'):
        """
        Đánh dấu dòng đã xử lý
        
        Args:
            row: Số dòng
            status: Ký tự đánh dấu
        """
        try:
            self.worksheet.update_cell(row, 14, status)  # Cột N (14) - sau khi thêm platform, status column chuyển sang N
            logger.info(f"Đã đánh dấu dòng {row} là đã xử lý")
        except Exception as e:
            logger.error(f"Lỗi khi đánh dấu dòng {row}: {str(e)}")

