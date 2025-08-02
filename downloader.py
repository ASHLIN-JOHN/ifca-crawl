"""
PDF downloader with parallel processing and retry logic
Downloads PDF files with proper naming and organization
"""

import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Dict, List
from urllib.parse import urlparse

import requests

from scraper import Document
from utils import retry_on_failure, clean_filename, format_file_size


class PDFDownloader:
    """Downloads PDF files from IFSCA regulations"""
    
    def __init__(self, downloads_dir: str, max_workers: int = 5):
        self.downloads_dir = Path(downloads_dir)
        self.max_workers = max_workers
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        self.logger = logging.getLogger(__name__)
        
        # Create downloads directory
        self.downloads_dir.mkdir(exist_ok=True)
    
    def download_documents(self, documents: List[Document]) -> Dict[Document, bool]:
        """Download multiple documents with parallel processing"""
        if not documents:
            return {}
        
        self.logger.info(f"Starting download of {len(documents)} documents using {self.max_workers} workers")
        
        results = {}
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Submit all download tasks
            future_to_doc = {
                executor.submit(self._download_single_document, doc): doc 
                for doc in documents
            }
            
            # Process completed downloads
            for future in as_completed(future_to_doc):
                doc = future_to_doc[future]
                try:
                    success = future.result()
                    results[doc] = success
                    
                    if success:
                        self.logger.info(f"✓ Downloaded: {doc.title[:60]}...")
                    else:
                        self.logger.warning(f"✗ Failed: {doc.title[:60]}...")
                        
                except Exception as e:
                    self.logger.error(f"Download error for {doc.title}: {e}")
                    results[doc] = False
        
        successful = sum(1 for success in results.values() if success)
        self.logger.info(f"Download completed: {successful}/{len(documents)} successful")
        
        return results
    
    @retry_on_failure(max_retries=3, delay=2)
    def _download_single_document(self, doc: Document) -> bool:
        """Download a single PDF document"""
        try:
            # Determine which URL to use for download
            download_url = doc.download_url or doc.view_url
            if not download_url:
                self.logger.warning(f"No download URL for document: {doc.title}")
                return False
            
            # Generate filename
            filename = self._generate_filename(doc)
            filepath = self.downloads_dir / filename
            
            # Skip if file already exists and is valid
            if filepath.exists() and self._is_valid_pdf(filepath):
                self.logger.debug(f"File already exists: {filename}")
                return True
            
            # Download the file
            self.logger.debug(f"Downloading from: {download_url}")
            
            response = self.session.get(download_url, timeout=60, stream=True)
            response.raise_for_status()
            
            # Check if response is actually a PDF
            content_type = response.headers.get('content-type', '').lower()
            if 'pdf' not in content_type and not self._looks_like_pdf_content(response):
                self.logger.warning(f"URL does not appear to serve PDF content: {download_url}")
                return False
            
            # Write file
            with open(filepath, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            
            # Verify downloaded file
            if self._is_valid_pdf(filepath):
                file_size = filepath.stat().st_size
                self.logger.debug(f"Successfully downloaded {filename} ({format_file_size(file_size)})")
                return True
            else:
                self.logger.warning(f"Downloaded file is not a valid PDF: {filename}")
                filepath.unlink(missing_ok=True)  # Delete invalid file
                return False
                
        except requests.RequestException as e:
            self.logger.error(f"Network error downloading {doc.title}: {e}")
            return False
        except Exception as e:
            self.logger.error(f"Error downloading {doc.title}: {e}")
            return False
    
    def _generate_filename(self, doc: Document) -> str:
        """Generate a clean filename for the document"""
        # Use SR number and clean title
        base_name = f"{doc.sr_no}_{doc.clean_title}"
        
        # Add date if available
        if doc.date:
            date_part = doc.date.replace('/', '-')
            base_name = f"{date_part}_{base_name}"
        
        # Ensure filename is not too long
        if len(base_name) > 200:
            base_name = base_name[:200]
        
        # Add PDF extension
        filename = f"{base_name}.pdf"
        
        # Handle duplicates
        counter = 1
        original_filename = filename
        while (self.downloads_dir / filename).exists():
            name_part = original_filename[:-4]  # Remove .pdf
            filename = f"{name_part}_{counter}.pdf"
            counter += 1
        
        return filename
    
    def _is_valid_pdf(self, filepath: Path) -> bool:
        """Check if file is a valid PDF"""
        try:
            if not filepath.exists():
                return False
            
            # Check file size (should be at least a few KB)
            if filepath.stat().st_size < 1024:
                return False
            
            # Check PDF header
            with open(filepath, 'rb') as f:
                header = f.read(8)
                return header.startswith(b'%PDF-')
                
        except Exception:
            return False
    
    def _looks_like_pdf_content(self, response) -> bool:
        """Check if HTTP response appears to contain PDF content"""
        try:
            # Check a small chunk of content for PDF header
            chunk = next(response.iter_content(chunk_size=8), b'')
            return chunk.startswith(b'%PDF-')
        except Exception:
            return False
    
    def get_download_stats(self) -> Dict:
        """Get download directory statistics"""
        if not self.downloads_dir.exists():
            return {'total_files': 0, 'total_size': 0}
        
        total_files = 0
        total_size = 0
        
        for file_path in self.downloads_dir.glob('*.pdf'):
            if file_path.is_file():
                total_files += 1
                total_size += file_path.stat().st_size
        
        return {
            'total_files': total_files,
            'total_size': total_size,
            'total_size_formatted': format_file_size(total_size),
            'downloads_dir': str(self.downloads_dir)
        }
    
    def cleanup_invalid_files(self) -> int:
        """Remove invalid PDF files from downloads directory"""
        removed_count = 0
        
        for file_path in self.downloads_dir.glob('*.pdf'):
            if not self._is_valid_pdf(file_path):
                try:
                    file_path.unlink()
                    removed_count += 1
                    self.logger.info(f"Removed invalid PDF: {file_path.name}")
                except Exception as e:
                    self.logger.error(f"Error removing invalid PDF {file_path}: {e}")
        
        return removed_count
