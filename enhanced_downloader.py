"""
Enhanced downloader that gets both old and new PDFs
Downloads all available documents from IFSCA website
"""

import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Dict, List, Set
import requests
from urllib.parse import urljoin

from scraper import Document, IFSCAScraper
from downloader import PDFDownloader
from storage import DocumentStorage
from excel_reporter import ExcelReporter


class EnhancedDownloader:
    """Enhanced downloader that gets comprehensive document collection"""
    
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.scraper = IFSCAScraper(config.BASE_URL)
        self.pdf_downloader = PDFDownloader(config.DOWNLOADS_DIR, config.MAX_WORKERS)
        self.storage = DocumentStorage(config.DATABASE_PATH)
        self.excel_reporter = ExcelReporter(config)
        
    def download_all_documents(self, force_redownload: bool = False) -> Dict[str, any]:
        """Download all available documents (old and new)"""
        
        self.logger.info("Starting comprehensive document download")
        results = {
            'total_found': 0,
            'new_documents': 0,
            'already_downloaded': 0,
            'successful_downloads': 0,
            'failed_downloads': 0,
            'excel_report': None,
            'downloaded_files': []
        }
        
        try:
            # Step 1: Scrape all available documents
            self.logger.info("Scraping IFSCA website for all documents")
            all_documents = self.scraper.scrape_documents()
            results['total_found'] = len(all_documents)
            
            if not all_documents:
                self.logger.warning("No documents found on website")
                return results
            
            self.logger.info(f"Found {len(all_documents)} documents on website")
            
            # Step 2: Determine what needs to be downloaded
            if force_redownload:
                documents_to_download = all_documents
                self.logger.info("Force redownload enabled - will download all documents")
                results['already_downloaded'] = 0
            else:
                new_documents = self.storage.find_new_documents(all_documents)
                # For "Download All" we want to show existing files too
                results['already_downloaded'] = len(all_documents) - len(new_documents)
                
                # Always try to download, but prioritize new ones
                documents_to_download = new_documents if new_documents else []
            
            results['new_documents'] = len(documents_to_download)
            
            # Step 3: Download documents
            if documents_to_download:
                self.logger.info(f"Downloading {len(documents_to_download)} documents")
                download_results = self.pdf_downloader.download_documents(documents_to_download)
                
                # Process results
                successful_downloads = []
                failed_downloads = []
                
                for doc, success in download_results.items():
                    if success:
                        successful_downloads.append(doc)
                        results['downloaded_files'].append({
                            'title': doc.title,
                            'sr_no': doc.sr_no,
                            'date': doc.date,
                            'download_url': doc.download_url
                        })
                    else:
                        failed_downloads.append(doc)
                
                results['successful_downloads'] = len(successful_downloads)
                results['failed_downloads'] = len(failed_downloads)
                
                # Step 4: Update storage with successful downloads
                if successful_downloads:
                    self.storage.add_documents(successful_downloads)
                    self.logger.info(f"Added {len(successful_downloads)} documents to database")
                
                # Log failed downloads
                if failed_downloads:
                    self.logger.warning(f"Failed to download {len(failed_downloads)} documents:")
                    for doc in failed_downloads:
                        self.logger.warning(f"  - {doc.title}")
            
            else:
                self.logger.info("No new documents to download")
            
            # Step 5: Add all documents to database for tracking (even if not downloaded)
            self.storage.add_documents(all_documents)
            
            # Step 6: Generate Excel report
            self.logger.info("Generating Excel report")
            excel_path = self.excel_reporter.generate_download_report()
            results['excel_report'] = excel_path
            
            # Step 7: Summary
            self.logger.info(f"Download completed: {results['successful_downloads']}/{results['new_documents']} successful")
            if results['excel_report']:
                self.logger.info(f"Excel report generated: {results['excel_report']}")
            
            return results
            
        except Exception as e:
            self.logger.error(f"Error in comprehensive download: {e}")
            raise
    
    def get_historical_documents(self) -> List[Document]:
        """Attempt to find historical documents by exploring website structure"""
        
        self.logger.info("Searching for historical documents")
        historical_docs = []
        
        try:
            # Try to find archive pages or older document listings
            base_session = requests.Session()
            base_session.headers.update({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            })
            
            # Check if there are paginated results or archive sections
            response = base_session.get(self.config.BASE_URL, timeout=30)
            
            if response.status_code == 200:
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(response.content, 'html.parser')
                
                # Look for pagination links, archive links, or "Show All" options
                archive_links = []
                
                # Common patterns for archive/pagination
                for link in soup.find_all('a', href=True):
                    href = link.get('href', '').lower()
                    text = link.get_text().lower()
                    
                    if any(keyword in href or keyword in text for keyword in 
                           ['archive', 'all', 'previous', 'older', 'page', 'more']):
                        full_url = urljoin(self.config.BASE_URL, link['href'])
                        archive_links.append(full_url)
                
                # Explore found archive links
                for archive_url in archive_links[:5]:  # Limit to first 5 to avoid overload
                    try:
                        self.logger.info(f"Exploring archive URL: {archive_url}")
                        archive_scraper = IFSCAScraper(archive_url)
                        archive_docs = archive_scraper.scrape_documents()
                        
                        for doc in archive_docs:
                            if doc not in historical_docs:  # Avoid duplicates
                                historical_docs.append(doc)
                        
                        time.sleep(2)  # Be respectful to server
                        
                    except Exception as e:
                        self.logger.warning(f"Could not scrape archive URL {archive_url}: {e}")
                        continue
            
            self.logger.info(f"Found {len(historical_docs)} additional historical documents")
            return historical_docs
            
        except Exception as e:
            self.logger.error(f"Error searching for historical documents: {e}")
            return []
    
    def cleanup_failed_downloads(self):
        """Clean up partial or failed download files"""
        
        downloads_dir = Path(self.config.DOWNLOADS_DIR)
        if not downloads_dir.exists():
            return
        
        cleaned_count = 0
        
        for file_path in downloads_dir.iterdir():
            if file_path.is_file():
                # Check if file is too small (likely failed download)
                if file_path.stat().st_size < 1024:  # Less than 1KB
                    try:
                        file_path.unlink()
                        cleaned_count += 1
                        self.logger.info(f"Removed failed download: {file_path.name}")
                    except Exception as e:
                        self.logger.warning(f"Could not remove {file_path.name}: {e}")
        
        if cleaned_count > 0:
            self.logger.info(f"Cleaned up {cleaned_count} failed download files")