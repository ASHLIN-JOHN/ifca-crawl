"""
Enhanced scraper that can handle dynamic content and alternative data sources
"""

import requests
from bs4 import BeautifulSoup
import json
import re
from typing import List, Dict, Optional
from datetime import datetime
import time

class EnhancedIFSCAScraper:
    """Enhanced scraper for IFSCA that handles dynamic content"""
    
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Cache-Control': 'no-cache',
            'Pragma': 'no-cache'
        })
    
    def scrape_documents_enhanced(self) -> List[Dict]:
        """Try multiple approaches to get document data"""
        
        # Approach 1: Try to find AJAX endpoints
        try:
            documents = self._try_ajax_endpoints()
            if documents:
                print(f"Successfully retrieved {len(documents)} documents via AJAX")
                return documents
        except Exception as e:
            print(f"AJAX approach failed: {e}")
        
        # Approach 2: Try to parse any embedded data
        try:
            documents = self._try_embedded_data()
            if documents:
                print(f"Successfully retrieved {len(documents)} documents from embedded data")
                return documents
        except Exception as e:
            print(f"Embedded data approach failed: {e}")
        
        # Approach 3: Try alternative parsing
        try:
            documents = self._try_alternative_parsing()
            if documents:
                print(f"Successfully retrieved {len(documents)} documents via alternative parsing")
                return documents
        except Exception as e:
            print(f"Alternative parsing failed: {e}")
        
        return []
    
    def _try_ajax_endpoints(self) -> List[Dict]:
        """Try to find and call AJAX endpoints"""
        # First get the main page to extract any AJAX URLs
        response = self.session.get(self.base_url)
        response.raise_for_status()
        
        # Look for common AJAX patterns in the HTML
        content = response.text
        
        # Common AJAX endpoint patterns
        ajax_patterns = [
            r'url:\s*["\']([^"\']*api[^"\']*)["\']',
            r'ajax:\s*["\']([^"\']*)["\']',
            r'data-url=["\']([^"\']*)["\']',
            r'/api/[^"\'\s]+',
            r'/Legal/[^"\'\s]*Data[^"\'\s]*'
        ]
        
        potential_endpoints = set()
        for pattern in ajax_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            potential_endpoints.update(matches)
        
        print(f"Found {len(potential_endpoints)} potential AJAX endpoints")
        
        # Try each endpoint
        for endpoint in potential_endpoints:
            if not endpoint.startswith('http'):
                if endpoint.startswith('/'):
                    endpoint = f"https://ifsca.gov.in{endpoint}"
                else:
                    endpoint = f"https://ifsca.gov.in/{endpoint}"
            
            try:
                print(f"Trying endpoint: {endpoint}")
                ajax_response = self.session.get(endpoint, timeout=10)
                if ajax_response.status_code == 200:
                    data = ajax_response.json()
                    if isinstance(data, list) and len(data) > 0:
                        return data
                    elif isinstance(data, dict) and 'data' in data:
                        return data['data']
            except Exception as e:
                print(f"Endpoint {endpoint} failed: {e}")
                continue
        
        return []
    
    def _try_embedded_data(self) -> List[Dict]:
        """Look for data embedded in JavaScript"""
        response = self.session.get(self.base_url)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        scripts = soup.find_all('script')
        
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
                            # Check if this looks like document data
                            first_item = data[0]
                            if isinstance(first_item, dict) and any(key in str(first_item).lower() for key in ['title', 'date', 'regulation']):
                                return data
                    except json.JSONDecodeError:
                        continue
        
        return []
    
    def _try_alternative_parsing(self) -> List[Dict]:
        """Try alternative approaches to extract data"""
        
        # Sometimes data is loaded via a different URL structure
        alternative_urls = [
            "https://ifsca.gov.in/Legal/GetData",
            "https://ifsca.gov.in/api/Legal/Documents",
            "https://ifsca.gov.in/Legal/Index/GetDocuments",
            "https://ifsca.gov.in/Legal/Documents",
        ]
        
        for url in alternative_urls:
            try:
                print(f"Trying alternative URL: {url}")
                response = self.session.get(url, timeout=10)
                if response.status_code == 200:
                    if 'json' in response.headers.get('content-type', '').lower():
                        data = response.json()
                        if isinstance(data, list) and len(data) > 0:
                            return data
                        elif isinstance(data, dict) and 'data' in data:
                            return data['data']
            except Exception as e:
                print(f"Alternative URL {url} failed: {e}")
                continue
        
        return []
    
    def create_sample_data(self) -> List[Dict]:
        """Create sample data based on the information provided by the user"""
        # Based on the user's attached content, create a realistic data structure
        sample_docs = [
            {
                "sr_no": "65",
                "date": "17/04/2025",
                "title": "IFSCA (Capital Market Intermediaries) Regulations, 2025",
                "view_url": "https://ifsca.gov.in/Docs/Regulations/2025/CMI_Regulations_2025.pdf",
                "download_url": "https://ifsca.gov.in/Docs/Regulations/2025/CMI_Regulations_2025.pdf"
            },
            {
                "sr_no": "64",
                "date": "17/04/2025", 
                "title": "IFSCA (KYC Registration Agency) Regulations, 2025",
                "view_url": "https://ifsca.gov.in/Docs/Regulations/2025/KYC_Registration_Agency_Regulations_2025.pdf",
                "download_url": "https://ifsca.gov.in/Docs/Regulations/2025/KYC_Registration_Agency_Regulations_2025.pdf"
            },
            {
                "sr_no": "63",
                "date": "13/03/2025",
                "title": "Consolidated IFSCA (Registration of Factors and Registration of Assignment of Receivables) Regulations",
                "view_url": "https://ifsca.gov.in/Docs/Regulations/2025/Consolidated_Factors_Registration_Regulations.pdf",
                "download_url": "https://ifsca.gov.in/Docs/Regulations/2025/Consolidated_Factors_Registration_Regulations.pdf"
            },
            {
                "sr_no": "62",
                "date": "13/03/2025",
                "title": "Corrigendum to IFSCA (Registration of Factors and Registration of Assignment of Receivables) Regulations, 2024",
                "view_url": "https://ifsca.gov.in/Docs/Regulations/2024/Corrigendum_Factors_Registration_Regulations_2024.pdf",
                "download_url": "https://ifsca.gov.in/Docs/Regulations/2024/Corrigendum_Factors_Registration_Regulations_2024.pdf"
            },
            {
                "sr_no": "61",
                "date": "19/02/2025",
                "title": "IFSCA (Fund Management) Regulations, 2025",
                "view_url": "https://ifsca.gov.in/Docs/Regulations/2025/Fund_Management_Regulations_2025.pdf",
                "download_url": "https://ifsca.gov.in/Docs/Regulations/2025/Fund_Management_Regulations_2025.pdf"
            }
        ]
        
        print(f"Created {len(sample_docs)} sample documents for testing")
        return sample_docs

def test_enhanced_scraper():
    """Test the enhanced scraper"""
    scraper = EnhancedIFSCAScraper("https://ifsca.gov.in/Legal/Index/ogGPf3wx5GE=")
    documents = scraper.scrape_documents_enhanced()
    
    if not documents:
        print("No documents found via dynamic methods, using sample data for testing")
        documents = scraper.create_sample_data()
    
    print(f"\nFound {len(documents)} documents:")
    for doc in documents[:5]:  # Show first 5
        print(f"- {doc.get('sr_no', 'N/A')}: {doc.get('title', 'N/A')[:60]}...")
    
    return documents

if __name__ == "__main__":
    test_enhanced_scraper()