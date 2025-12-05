#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Multi-Platform Product Scraper - Complete Version
Scrape product info from TikTok Shop, Etsy and save to Google Sheets
"""

import json
import sys
import os
import warnings
import signal
import argparse
import time
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional, Set, Tuple
from contextlib import contextmanager

# UTF-8 encoding for Windows
if sys.platform == 'win32':
    try:
        if hasattr(sys.stdout, 'reconfigure'):
            sys.stdout.reconfigure(encoding='utf-8')
            sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        os.environ['PYTHONIOENCODING'] = 'utf-8'

# Suppress warnings
warnings.filterwarnings('ignore')
os.environ['PYTHONWARNINGS'] = 'ignore'

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.logging.logger_setup import setup_logger
from src.io.google_sheet_handler import GoogleSheetHandler
from src.core.platform_detector import PlatformDetector
from src.core.scraper_factory import ScraperFactory
from src.core.browser_manager import BrowserManager

logger = logging.getLogger(__name__)


class ConfigManager:
    """Centralized configuration management with validation"""
    
    def __init__(self, config_file: Optional[str] = None):
        """
        Initialize config manager
        
        Args:
            config_file: Path to config file (None = auto-detect config.json or config.ini)
        """
        # Auto-detect config file if not provided
        if config_file is None:
            config_json = Path('config.json')
            config_ini = Path('config.ini')
            
            if config_json.exists():
                config_file = 'config.json'
            elif config_ini.exists():
                config_file = 'config.ini'
            else:
                raise FileNotFoundError("Config file not found: config.json or config.ini")
        
        self.config_file = Path(config_file)
        if not self.config_file.exists():
            raise FileNotFoundError(f"Config file not found: {config_file}")
        
        self._config = self._load_and_validate()
    
    def _load_and_validate(self) -> Dict[str, Any]:
        """Load and validate configuration from JSON or INI"""
        # Load JSON config
        if self.config_file.suffix == '.json':
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
            except json.JSONDecodeError as e:
                raise ValueError(f"Invalid JSON in config file: {e}")
            except Exception as e:
                raise RuntimeError(f"Cannot read config file: {e}")
            
            # Validate structure
            if not isinstance(config, dict):
                raise ValueError("Config must be a JSON object")
            
            # Ensure all required sections exist with defaults
            parsed = {
                'google_sheet': config.get('google_sheet', {}),
                'scraper': config.get('scraper', {}),
                'logging': config.get('logging', {})
            }
            
            # Set defaults for google_sheet
            parsed['google_sheet'].setdefault('sheet_name', '')
            parsed['google_sheet'].setdefault('worksheet_name', '')
            parsed['google_sheet'].setdefault('sheet_id', '')
            parsed['google_sheet'].setdefault('gid', '')
            parsed['google_sheet'].setdefault('sheet_url', '')
            
            # Set defaults for scraper
            parsed['scraper'].setdefault('page_load_timeout', 30)
            parsed['scraper'].setdefault('delay_between_requests', 3)
            parsed['scraper'].setdefault('headless', False)
            parsed['scraper'].setdefault('use_chrome_profile', False)
            parsed['scraper'].setdefault('chrome_user_data_dir', '')
            parsed['scraper'].setdefault('chrome_profile_directory', 'Default')
            
            # Set defaults for logging
            parsed['logging'].setdefault('log_level', 'INFO')
            parsed['logging'].setdefault('log_file', 'logs/spy_product.log')
        
        # Load INI config (fallback)
        else:
            import configparser
            config = configparser.ConfigParser()
            config.read(self.config_file, encoding='utf-8')
            
            parsed = {
                'google_sheet': {
                    'sheet_name': config.get('GOOGLE_SHEET', 'sheet_name', fallback=''),
                    'worksheet_name': config.get('GOOGLE_SHEET', 'worksheet_name', fallback=''),
                    'sheet_id': config.get('GOOGLE_SHEET', 'sheet_id', fallback=''),
                    'gid': config.get('GOOGLE_SHEET', 'gid', fallback=''),
                    'credentials_file': config.get('GOOGLE_SHEET', 'credentials_file'),
                    'sheet_url': config.get('GOOGLE_SHEET', 'sheet_url', fallback='')
                },
                'scraper': {
                    'page_load_timeout': config.getint('SCRAPER', 'page_load_timeout', fallback=30),
                    'delay_between_requests': config.getint('SCRAPER', 'delay_between_requests', fallback=3),
                    'headless': config.getboolean('SCRAPER', 'headless', fallback=False),
                    'use_chrome_profile': config.getboolean('SCRAPER', 'use_chrome_profile', fallback=False),
                    'chrome_user_data_dir': config.get('SCRAPER', 'chrome_user_data_dir', fallback=''),
                    'chrome_profile_directory': config.get('SCRAPER', 'chrome_profile_directory', fallback='Default')
                },
                'logging': {
                    'log_level': config.get('LOGGING', 'log_level', fallback='INFO'),
                    'log_file': config.get('LOGGING', 'log_file', fallback='logs/spy_product.log')
                }
            }
        
        # Validate required fields
        if not parsed['google_sheet'].get('credentials_file'):
            raise ValueError("credentials_file is required in google_sheet section")
        
        credentials_path = Path(parsed['google_sheet']['credentials_file'])
        if not credentials_path.exists():
            raise FileNotFoundError(f"Credentials file not found: {credentials_path}")
        
        return parsed
    
    def __getitem__(self, key: str) -> Any:
        """Dict-like access to config"""
        return self._config[key]
    
    def get(self, section: str, key: str, default: Any = None) -> Any:
        """Get config value with default"""
        try:
            return self._config[section][key]
        except KeyError:
            return default


class ScraperManager:
    """Manage scrapers lifecycle and shared resources"""
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize scraper manager
        
        Args:
            config: Scraper configuration dictionary
        """
        self.config = config
        self.shared_driver = None
        self.scrapers: Dict[str, Any] = {}
        self._initialized = False
    
    def initialize_driver(self) -> None:
        """Initialize shared driver once"""
        if self._initialized:
            return
        
        # Warning for Chrome profile
        if self.config.get('use_chrome_profile', False):
            print("\n" + "=" * 70)
            print("🚨 VUI LÒNG ĐÓNG TẤT CẢ CỬA SỔ CHROME TRƯỚC KHI TIẾP TỤC!")
            print("=" * 70)
            print("⏳ Đợi 3 giây để bạn đóng Chrome...")
            time.sleep(3)
        
        try:
            logger.info("🔧 Initializing shared browser driver...")
            browser_manager = BrowserManager(self.config)
            self.shared_driver = browser_manager.create_driver()
            browser_manager.inject_stealth_js()
            
            # Set window size
            self.shared_driver.set_window_size(1200, 900)
            self.shared_driver.set_window_position(100, 50)
            
            self._initialized = True
            logger.info("✅ Shared driver initialized successfully")
        except Exception as e:
            error_msg = f"Cannot initialize driver: {e}"
            logger.error(f"❌ {error_msg}")
            raise RuntimeError(error_msg)
    
    def get_scraper(self, site_type: str):
        """
        Get or create scraper for site type
        
        Args:
            site_type: Platform type (tiktok, etsy, etc.)
            
        Returns:
            Scraper instance or None
        """
        # Return existing scraper if available
        if site_type in self.scrapers:
            return self.scrapers[site_type]
        
        # Initialize driver if needed
        if self.shared_driver is None:
            self.initialize_driver()
        
        # Create new scraper
        try:
            scraper = ScraperFactory.create_scraper_by_platform(
                platform=site_type,
                config=self.config,
                cache_file=None,
                shared_driver=self.shared_driver
            )
            
            if scraper:
                self.scrapers[site_type] = scraper
                logger.info(f"✅ Created {site_type} scraper")
            
            return scraper
            
        except (LookupError, RuntimeError) as e:
            logger.warning(f"⚠️ Cannot create scraper for {site_type}: {e}")
            return None
    
    def cleanup(self) -> None:
        """Cleanup all scrapers and driver"""
        # Cleanup scrapers
        for site_type, scraper in list(self.scrapers.items()):
            try:
                scraper.close()
                logger.debug(f"Closed {site_type} scraper")
            except Exception as e:
                logger.error(f"Error closing {site_type} scraper: {e}")
        
        self.scrapers.clear()
        
        # Cleanup shared driver
        if self.shared_driver:
            try:
                logger.info("🔧 Closing shared driver...")
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    try:
                        self.shared_driver.quit()
                    except (OSError, Exception):
                        pass
                
                self.shared_driver = None
                self._initialized = False
                logger.info("✅ Shared driver closed")
                
            except Exception as e:
                logger.error(f"Error closing driver: {e}")


@contextmanager
def overlay_context():
    """Context manager for overlay lifecycle"""
    from src.utils.screen_overlay import get_overlay
    
    overlay = get_overlay()
    try:
        yield overlay
    finally:
        try:
            if overlay and overlay.is_active:
                logger.info("🔒 Hiding overlay...")
                overlay.hide()
                time.sleep(0.3)
        except Exception as e:
            logger.debug(f"Cannot hide overlay: {e}")


def process_rows_sequential(
    sheet_handler: GoogleSheetHandler,
    config: Dict[str, Any],
    logger: logging.Logger
) -> Tuple[int, int]:
    """
    Process rows sequentially: scan → scrape → update
    
    Args:
        sheet_handler: Google Sheets handler
        config: Scraper configuration
        logger: Logger instance
        
    Returns:
        Tuple of (success_count, failure_count)
    """
    print("\n" + "=" * 70)
    print("🚀 Starting Multi-Platform Scraper")
    print("=" * 70)
    
    total_success = 0
    total_failed = 0
    processed_rows: Set[int] = set()
    
    scraper_mgr = ScraperManager(config)
    
    try:
        with overlay_context() as overlay:
            while True:
                # Get next row with missing data
                next_row = sheet_handler.get_next_row_with_missing_data(processed_rows)
                
                if not next_row:
                    logger.info("✓ No more rows with missing data")
                    break
                
                row = next_row['row']
                url = next_row['link']
                missing_fields = next_row['missing_fields']
                
                # Detect platform
                site_type = PlatformDetector.detect(url)
                
                if not site_type or site_type == 'unknown':
                    logger.warning(f"❌ Row {row}: Unknown platform - {url}")
                    processed_rows.add(row)
                    total_failed += 1
                    continue
                
                platform_name = site_type.capitalize()
                logger.info(f"\n{'='*70}")
                logger.info(f"📦 Processing Row {row} [{platform_name}]")
                logger.info(f"🔗 URL: {url[:80]}...")
                logger.info(f"📋 Missing: {', '.join(missing_fields)}")
                logger.info(f"{'='*70}")
                
                # Get scraper
                scraper = scraper_mgr.get_scraper(site_type)
                if not scraper:
                    logger.error(f"❌ Cannot create scraper for {site_type}")
                    processed_rows.add(row)
                    total_failed += 1
                    continue
                
                # Show overlay on first product
                if not overlay.is_active:
                    try:
                        overlay.show(
                            message="🤖 Đang scraping... Vui lòng không thao tác!",
                            driver=scraper_mgr.shared_driver
                        )
                        logger.info("✅ Overlay activated")
                    except Exception as e:
                        logger.warning(f"⚠️ Cannot show overlay: {e}")
                
                # Scrape product
                try:
                    product_data = scraper.scrape_product(url, fields_to_scrape=missing_fields)
                    
                    # Ensure platform is set
                    if product_data and not product_data.get('platform'):
                        product_data['platform'] = platform_name
                    
                    # Add platform to missing fields if not present
                    if 'platform' not in missing_fields:
                        missing_fields.append('platform')
                    
                    # Update sheet if data is valid
                    if product_data and product_data.get('name') != 'no_data':
                        sheet_handler.update_product_info(row, product_data, missing_fields)
                        logger.info(f"✅ Row {row} scraped successfully")
                        total_success += 1
                    else:
                        logger.warning(f"⚠️ Row {row}: No valid data")
                        total_failed += 1
                    
                    # Optimize: Close old tab and open new one
                    try:
                        driver = scraper.driver
                        if driver and len(driver.window_handles) > 0:
                            current_handle = driver.current_window_handle
                            driver.execute_script("window.open('about:blank', '_blank');")
                            
                            handles = driver.window_handles
                            if len(handles) > 1:
                                new_handle = handles[-1] if handles[-1] != current_handle else handles[0]
                                driver.switch_to.window(new_handle)
                                driver.switch_to.window(current_handle)
                                driver.close()
                                driver.switch_to.window(new_handle)
                                
                                # Update overlay driver reference
                                if overlay and overlay.is_active:
                                    overlay.driver = driver
                    
                    except Exception as e:
                        logger.warning(f"⚠️ Tab management error: {e}")
                
                except Exception as e:
                    logger.error(f"❌ Error processing row {row}: {e}")
                    import traceback
                    logger.debug(traceback.format_exc())
                    total_failed += 1
                
                # Mark as processed
                processed_rows.add(row)
    
    finally:
        scraper_mgr.cleanup()
    
    return total_success, total_failed


def update_platforms_only(
    sheet_handler: GoogleSheetHandler,
    logger: logging.Logger
) -> int:
    """
    Update platform column only (no scraping)
    
    Args:
        sheet_handler: Google Sheets handler
        logger: Logger instance
        
    Returns:
        Number of rows updated
    """
    logger.info("🔄 Platform update mode - No scraping")
    
    updated_count = 0
    processed_rows: Set[int] = set()
    
    while True:
        next_row = sheet_handler.get_next_row_with_missing_data(processed_rows)
        
        if not next_row:
            break
        
        row = next_row['row']
        url = next_row['link']
        missing_fields = next_row['missing_fields']
        
        # Only update if platform is missing
        if 'platform' in missing_fields:
            site_type = PlatformDetector.detect(url)
            platform_name = site_type.capitalize() if site_type else 'Unknown'
            
            if platform_name != 'Unknown':
                try:
                    sheet_handler.worksheet.update_cell(row, 2, platform_name)
                    logger.info(f"✓ Row {row}: Set platform to {platform_name}")
                    updated_count += 1
                except Exception as e:
                    logger.error(f"❌ Row {row}: Update error - {e}")
        
        processed_rows.add(row)
    
    return updated_count


def cleanup_logs(log_dir: str = 'logs') -> None:
    """Clean up log files"""
    # Close all handlers
    try:
        root_logger = logging.getLogger()
        for handler in root_logger.handlers[:]:
            handler.close()
            root_logger.removeHandler(handler)
    except:
        pass
    
    # Remove log files
    if not os.path.exists(log_dir):
        return
    
    try:
        for log_file in os.listdir(log_dir):
            if log_file.endswith('.log'):
                log_path = os.path.join(log_dir, log_file)
                try:
                    time.sleep(0.1)
                    os.remove(log_path)
                except:
                    pass
    except:
        pass


def main() -> None:
    """Main entry point"""
    # Parse arguments
    parser = argparse.ArgumentParser(
        description='Multi-platform Product Scraper',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                          # Full scraping mode
  python main.py --update-platforms-only  # Only update platform column
        """
    )
    parser.add_argument(
        '--update-platforms-only',
        action='store_true',
        help='Only update platform info, no scraping'
    )
    args = parser.parse_args()
    
    # Signal handler for graceful shutdown
    def signal_handler(signum, frame):
        """Handle Ctrl+C gracefully"""
        print("\n\n⚠️ Interrupted by user")
        try:
            from src.utils.screen_overlay import reset_overlay
            reset_overlay()
        except:
            pass
        try:
            cleanup_logs()
        except:
            pass
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    
    # Load config
    try:
        config = ConfigManager()
    except Exception as e:
        print(f"❌ Configuration error: {e}")
        return
    
    # Setup logger
    global logger
    logger = setup_logger(
        log_level=config['logging']['log_level'],
        log_file=config['logging']['log_file']
    )
    
    logger.info("=" * 70)
    logger.info("🚀 Multi-Platform Product Scraper Started")
    logger.info("=" * 70)
    
    # Initialize Google Sheets
    try:
        sheet_handler = GoogleSheetHandler(
            credentials_file=config['google_sheet']['credentials_file'],
            sheet_name=config['google_sheet'].get('sheet_name'),
            worksheet_name=config['google_sheet'].get('worksheet_name'),
            sheet_id=config['google_sheet'].get('sheet_id'),
            gid=config['google_sheet'].get('gid')
        )
        logger.info("✅ Connected to Google Sheets")
    except Exception as e:
        logger.error(f"❌ Cannot connect to Google Sheets: {e}")
        print(f"\n❌ Google Sheets error: {e}")
        return
    
    # Execute based on mode
    if args.update_platforms_only:
        # Platform update mode
        try:
            updated_count = update_platforms_only(sheet_handler, logger)
            
            print("\n" + "=" * 70)
            print(f"✅ Platform Update Complete")
            print(f"📊 Updated: {updated_count} rows")
            print("=" * 70)
            
            logger.info(f"✅ Platform update complete: {updated_count} rows")
        
        except Exception as e:
            logger.error(f"❌ Platform update error: {e}")
            print(f"\n❌ Error: {e}")
    
    else:
        # Full scraping mode
        logger.info("🔍 Starting full scraping mode")
        
        try:
            total_success, total_failed = process_rows_sequential(
                sheet_handler,
                config['scraper'],
                logger
            )
            
            # Summary
            print("\n" + "=" * 70)
            print("📊 SCRAPING SUMMARY")
            print("=" * 70)
            print(f"✅ Success: {total_success}")
            print(f"❌ Failed:  {total_failed}")
            print(f"📈 Total:   {total_success + total_failed}")
            print(f"📊 Success Rate: {(total_success/(total_success + total_failed)*100):.1f}%" if (total_success + total_failed) > 0 else "N/A")
            print("=" * 70)
            
            logger.info(f"✅ Scraping complete: {total_success} success, {total_failed} failed")
        
        except Exception as e:
            logger.error(f"❌ Scraping error: {e}")
            import traceback
            logger.debug(traceback.format_exc())
            print(f"\n❌ Error: {e}")
    
    # Cleanup overlay
    try:
        from src.utils.screen_overlay import reset_overlay
        reset_overlay()
    except:
        pass
    
    # Cleanup logs
    cleanup_logs()
    
    logger.info("=" * 70)
    logger.info("🏁 Program finished")
    logger.info("=" * 70)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️ Interrupted by user")
    except Exception as e:
        logging.error(f"❌ Unexpected error: {e}")
        import traceback
        logging.debug(traceback.format_exc())
    finally:
        try:
            from src.utils.screen_overlay import reset_overlay
            reset_overlay()
        except:
            pass
        try:
            cleanup_logs()
        except:
            pass
        sys.stderr = open(os.devnull, 'w')