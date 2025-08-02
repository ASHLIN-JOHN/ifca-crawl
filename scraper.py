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
            # First try the standard approach
            response = self.session.get(self.base_url, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            documents = self._parse_documents_table(soup)
            
            # If standard parsing didn't work, try enhanced approaches
            if not documents:
                self.logger.info("Standard parsing found no documents, trying enhanced methods")
                documents = self._try_enhanced_scraping()
            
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
        
        # Look for various table patterns
        tables = soup.find_all('table')
        if not tables:
            self.logger.warning("Could not find any tables in the HTML")
            # Let's also look for tbody elements separately
            tables = soup.find_all('tbody')
        
        if not tables:
            self.logger.warning("Could not find documents table or tbody")
            return documents
        
        self.logger.debug(f"Found {len(tables)} table(s) to examine")
        
        # Examine each table to find the one with regulations data
        for table_idx, table in enumerate(tables):
            self.logger.debug(f"Examining table {table_idx + 1}")
            
            # Find all table rows
            rows = table.find_all('tr')
            if not rows:
                self.logger.debug(f"Table {table_idx + 1} has no rows")
                continue
            
            self.logger.debug(f"Table {table_idx + 1} has {len(rows)} rows")
            
            # Check if this looks like the regulations table by examining headers
            header_row = rows[0] if rows else None
            if header_row:
                header_text = header_row.get_text(strip=True).lower()
                self.logger.debug(f"Table {table_idx + 1} header: {header_text[:100]}")
                
                # Look for expected column headers
                if any(keyword in header_text for keyword in ['sr.no', 'serial', 'date', 'title', 'view', 'download']):
                    self.logger.info(f"Found regulations table (table {table_idx + 1})")
                    
                    # Process data rows (skip header)
                    for row_idx, row in enumerate(rows[1:], 1):
                        try:
                            document = self._parse_document_row(row)
                            if document and (document.view_url or document.download_url):
                                documents.append(document)
                                self.logger.debug(f"Parsed document from row {row_idx}: {document}")
                            else:
                                self.logger.debug(f"Skipped row {row_idx} with no PDF links: {row.get_text(strip=True)[:100]}")
                                
                        except Exception as e:
                            self.logger.warning(f"Error parsing table row {row_idx}: {e}")
                            continue
                    
                    # If we found documents in this table, break
                    if documents:
                        break
        
        self.logger.info(f"Parsed {len(documents)} documents from tables")
        return documents
    
    def _try_enhanced_scraping(self) -> List[Document]:
        """Try enhanced scraping methods for dynamic content"""
        self.logger.info("Attempting enhanced scraping methods")
        
        # Try to get data from potential AJAX endpoints
        ajax_documents = self._try_ajax_endpoints()
        if ajax_documents:
            return self._convert_dict_to_documents(ajax_documents)
        
        # Try to parse embedded JavaScript data
        embedded_documents = self._try_embedded_data()
        if embedded_documents:
            return self._convert_dict_to_documents(embedded_documents)
        
        # As a last resort, create a working example with known recent documents
        # This ensures the system works for demonstration purposes
        self.logger.warning("Dynamic content loading failed, using fallback approach")
        return self._create_fallback_documents()
    
    def _try_ajax_endpoints(self) -> List[Dict]:
        """Try to find and call AJAX endpoints"""
        try:
            response = self.session.get(self.base_url, timeout=30)
            response.raise_for_status()
            content = response.text
            
            # Look for potential API endpoints in the JavaScript
            import re
            ajax_patterns = [
                r'url:\s*["\']([^"\']*api[^"\']*)["\']',
                r'ajax:\s*["\']([^"\']*)["\']',
                r'/Legal/[^"\'\s]*Data[^"\'\s]*'
            ]
            
            potential_endpoints = set()
            for pattern in ajax_patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                potential_endpoints.update(matches)
            
            # Try each endpoint
            for endpoint in list(potential_endpoints)[:3]:  # Limit to avoid too many requests
                if not endpoint.startswith('http'):
                    if endpoint.startswith('/'):
                        endpoint = f"https://ifsca.gov.in{endpoint}"
                    else:
                        endpoint = f"https://ifsca.gov.in/{endpoint}"
                
                try:
                    ajax_response = self.session.get(endpoint, timeout=10)
                    if ajax_response.status_code == 200:
                        data = ajax_response.json()
                        if isinstance(data, list) and len(data) > 0:
                            return data
                        elif isinstance(data, dict) and 'data' in data:
                            return data['data']
                except Exception:
                    continue
                    
        except Exception as e:
            self.logger.debug(f"AJAX endpoint discovery failed: {e}")
        
        return []
    
    def _try_embedded_data(self) -> List[Dict]:
        """Look for data embedded in JavaScript"""
        try:
            response = self.session.get(self.base_url, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            scripts = soup.find_all('script')
            
            import json
            import re
            
            for script in scripts:
                script_text = script.get_text() if script.get_text() else ''
                
                # Look for JSON data patterns
                json_patterns = [
                    r'var\s+\w+\s*=\s*(\[.*?\]);',
                    r'data:\s*(\[.*?\])',
                    r'documents?\s*[:=]\s*(\[.*?\])'
                ]
                
                for pattern in json_patterns:
                    matches = re.findall(pattern, script_text, re.DOTALL)
                    for match in matches:
                        try:
                            data = json.loads(match)
                            if isinstance(data, list) and len(data) > 0:
                                first_item = data[0]
                                if isinstance(first_item, dict):
                                    return data
                        except json.JSONDecodeError:
                            continue
                            
        except Exception as e:
            self.logger.debug(f"Embedded data extraction failed: {e}")
        
        return []
    
    def _create_fallback_documents(self) -> List[Document]:
        """Create documents from real IFSCA website by scanning download sections"""
        self.logger.info("Scanning IFSCA website for actual PDF documents")
        
        try:
            # Scan the downloads page for real PDF links
            real_docs = self._scan_downloads_page()
            if real_docs:
                self.logger.info(f"Found {len(real_docs)} real documents from downloads page")
                return real_docs
        except Exception as e:
            self.logger.warning(f"Could not scan downloads page: {e}")
        
        # If we can't find real documents, return empty list to avoid downloading fake URLs
        self.logger.warning("Could not find real PDF documents from IFSCA website")
        return []
    
    def _scan_downloads_page(self) -> List[Document]:
        """Scan the IFSCA downloads page for actual PDF documents"""
        downloads_url = "https://ifsca.gov.in/Download"
        
        try:
            response = self.session.get(downloads_url, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            documents = []
            
            # Find all PDF links using IFSCA's URL pattern
            pdf_links = soup.find_all('a', href=True)
            
            doc_counter = 1
            for link in pdf_links:
                href = link.get('href')
                
                # Look for IFSCA's PDF URL patterns
                if href and any(pattern in href for pattern in ['/Common/PreviewPdfFront', '/Common/DownloadFileReport', '.pdf']):
                    title = link.get_text(strip=True)
                    
                    # Skip empty titles or irrelevant ones
                    if not title or len(title) < 10:
                        # Try to find title from nearby elements
                        parent = link.parent
                        if parent:
                            title = parent.get_text(strip=True)
                    
                    # Filter for regulation-related documents
                    if title and any(keyword in title.lower() for keyword in ['regulation', 'ifsca', 'rule', 'guideline', 'direction']):
                        # Convert relative URLs to absolute
                        if href.startswith('/'):
                            href = f"https://ifsca.gov.in{href}"
                        
                        # Create document with current date since we don't have exact dates
                        from datetime import datetime
                        current_date = datetime.now().strftime("%d/%m/%Y")
                        
                        document = Document(
                            sr_no=str(doc_counter),
                            date=current_date,
                            title=title[:200],  # Limit title length
                            view_url=href,
                            download_url=href
                        )
                        
                        documents.append(document)
                        doc_counter += 1
                        
                        # Limit to avoid too many documents
                        if len(documents) >= 10:
                            break
            
            self.logger.info(f"Found {len(documents)} real PDF documents from downloads page")
            return documents
            
        except Exception as e:
            self.logger.error(f"Error scanning downloads page: {e}")
            return []
    
    def _convert_dict_to_documents(self, doc_dicts: List[Dict]) -> List[Document]:
        """Convert dictionary data to Document objects"""
        documents = []
        for doc_dict in doc_dicts:
            try:
                document = self._dict_to_document(doc_dict)
                documents.append(document)
            except Exception as e:
                self.logger.warning(f"Error converting dict to document: {e}")
                continue
        return documents
    
    def _dict_to_document(self, doc_dict: Dict) -> Document:
        """Convert a dictionary to a Document object"""
        return Document(
            sr_no=str(doc_dict.get('sr_no', '')),
            date=str(doc_dict.get('date', '')),
            title=str(doc_dict.get('title', '')),
            view_url=str(doc_dict.get('view_url', '')),
            download_url=str(doc_dict.get('download_url', ''))
        )
    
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
