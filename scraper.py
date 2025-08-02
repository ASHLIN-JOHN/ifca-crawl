"""
Web scraper for IFSCA regulations website
Extracts PDF download links and document metadata from the regulations table
"""

import logging
import re
from datetime import datetime
from typing import List, Dict, Optional
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from utils import retry_on_failure, clean_filename


class Document:
    """Represents a regulation document with metadata"""
    
    def __init__(self, sr_no: str, date: str, title: str, view_url: str, download_url: str):
        self.sr_no = sr_no.strip()
        self.date = date.strip()
        self.title = title.strip()
        self.view_url = view_url.strip() if view_url else ""
        self.download_url = download_url.strip() if download_url else ""
        self.parsed_date = self._parse_date(date)
        self.clean_title = clean_filename(title)
        
    def _parse_date(self, date_str: str) -> Optional[datetime]:
        """Parse date string to datetime object"""
        try:
            # Expected format: DD/MM/YYYY
            return datetime.strptime(date_str, "%d/%m/%Y")
        except ValueError:
            logging.warning(f"Could not parse date: {date_str}")
            return None
    
    def to_dict(self) -> Dict:
        """Convert document to dictionary for storage"""
        return {
            'sr_no': self.sr_no,
            'date': self.date,
            'title': self.title,
            'view_url': self.view_url,
            'download_url': self.download_url,
            'clean_title': self.clean_title,
            'scraped_at': datetime.now().isoformat()
        }
    
    def __str__(self):
        return f"Document(sr_no={self.sr_no}, title={self.title[:50]}...)"
    
    def __repr__(self):
        return self.__str__()


class IFSCAScraper:
    """Scraper for IFSCA regulations website"""
    
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        self.logger = logging.getLogger(__name__)
    
    @retry_on_failure(max_retries=3, delay=2)
    def scrape_documents(self) -> List[Document]:
        """Scrape all documents from the regulations page"""
        self.logger.info(f"Scraping documents from {self.base_url}")
        
        try:
            response = self.session.get(self.base_url, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            documents = self._parse_documents_table(soup)
            
            self.logger.info(f"Successfully scraped {len(documents)} documents")
            return documents
            
        except requests.RequestException as e:
            self.logger.error(f"Network error while scraping: {e}")
            raise
        except Exception as e:
            self.logger.error(f"Error parsing document table: {e}")
            raise
    
    def _parse_documents_table(self, soup: BeautifulSoup) -> List[Document]:
        """Parse the documents table and extract document information"""
        documents = []
        
        # Find the main table containing document data
        table = soup.find('table') or soup.find('tbody')
        if not table:
            self.logger.warning("Could not find documents table")
            return documents
        
        # Find all table rows (skip header row)
        rows = table.find_all('tr')[1:] if table.find_all('tr') else []
        
        for row in rows:
            try:
                document = self._parse_document_row(row)
                if document and (document.view_url or document.download_url):
                    documents.append(document)
                    self.logger.debug(f"Parsed document: {document}")
                else:
                    self.logger.debug(f"Skipped row with no PDF links: {row.get_text(strip=True)[:100]}")
                    
            except Exception as e:
                self.logger.warning(f"Error parsing table row: {e}")
                continue
        
        return documents
    
    def _parse_document_row(self, row) -> Optional[Document]:
        """Parse a single table row to extract document information"""
        cells = row.find_all(['td', 'th'])
        
        if len(cells) < 5:
            return None
        
        # Extract basic information
        sr_no = cells[0].get_text(strip=True)
        date = cells[1].get_text(strip=True)
        title = cells[2].get_text(strip=True)
        
        # Extract view and download URLs
        view_url = self._extract_pdf_url(cells[3]) if len(cells) > 3 else ""
        download_url = self._extract_pdf_url(cells[4]) if len(cells) > 4 else ""
        
        # Skip if no title or URLs
        if not title or (not view_url and not download_url):
            return None
        
        return Document(sr_no, date, title, view_url, download_url)
    
    def _extract_pdf_url(self, cell) -> str:
        """Extract PDF URL from a table cell"""
        if not cell:
            return ""
        
        # Look for links
        link = cell.find('a')
        if link and link.get('href'):
            url = link.get('href')
            
            # Convert relative URLs to absolute
            if url.startswith('/'):
                url = urljoin(self.base_url, url)
            elif not url.startswith('http'):
                url = urljoin(self.base_url, url)
            
            # Verify this looks like a PDF URL
            if self._is_pdf_url(url):
                return url
        
        return ""
    
    def _is_pdf_url(self, url: str) -> bool:
        """Check if URL appears to be a PDF link"""
        if not url:
            return False
        
        # Check file extension
        parsed_url = urlparse(url.lower())
        if parsed_url.path.endswith('.pdf'):
            return True
        
        # Check for PDF-related keywords in URL
        pdf_keywords = ['pdf', 'download', 'view', 'regulation']
        url_lower = url.lower()
        
        return any(keyword in url_lower for keyword in pdf_keywords)
    
    def test_connection(self) -> bool:
        """Test if the website is accessible"""
        try:
            response = self.session.get(self.base_url, timeout=10)
            response.raise_for_status()
            self.logger.info("Website connection test successful")
            return True
        except Exception as e:
            self.logger.error(f"Website connection test failed: {e}")
            return False
