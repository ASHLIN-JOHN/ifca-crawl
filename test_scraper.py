#!/usr/bin/env python3
"""
Test script to debug the IFSCA website scraping
"""

import requests
from bs4 import BeautifulSoup
import json
import re

def test_website_content():
    """Test what content we actually get from the website"""
    url = "https://ifsca.gov.in/Legal/Index/ogGPf3wx5GE="
    
    print(f"Testing URL: {url}")
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1'
    }
    
    try:
        session = requests.Session()
        session.headers.update(headers)
        
        response = session.get(url, timeout=30)
        response.raise_for_status()
        
        print(f"Response status: {response.status_code}")
        print(f"Content length: {len(response.content)}")
        print(f"Content type: {response.headers.get('content-type', 'Unknown')}")
        
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Look for all tables
        tables = soup.find_all('table')
        print(f"\nFound {len(tables)} table(s)")
        
        for i, table in enumerate(tables):
            print(f"\n--- Table {i+1} ---")
            rows = table.find_all('tr')
            print(f"Rows: {len(rows)}")
            
            if rows:
                # Print first few rows
                for j, row in enumerate(rows[:3]):
                    cells = row.find_all(['td', 'th'])
                    print(f"Row {j+1}: {len(cells)} cells")
                    for k, cell in enumerate(cells):
                        text = cell.get_text(strip=True)[:50]
                        print(f"  Cell {k+1}: '{text}'")
        
        # Look for any elements that might contain regulation data
        print("\n--- Searching for regulation-related content ---")
        
        # Search for text patterns that might indicate regulations
        regulation_patterns = [
            r'IFSCA.*?Regulations',
            r'SR\.?\s*No\.?',
            r'\d{2}/\d{2}/\d{4}',  # Date pattern
            r'\.pdf',
            r'Download',
            r'View'
        ]
        
        content_text = soup.get_text()
        for pattern in regulation_patterns:
            matches = re.findall(pattern, content_text, re.IGNORECASE)
            if matches:
                print(f"Pattern '{pattern}' found {len(matches)} times")
                print(f"  First few matches: {matches[:5]}")
        
        # Look for any links that might be PDF downloads
        all_links = soup.find_all('a', href=True)
        pdf_links = [link for link in all_links if 'pdf' in link.get('href', '').lower()]
        print(f"\nFound {len(pdf_links)} potential PDF links")
        
        for i, link in enumerate(pdf_links[:5]):
            print(f"PDF Link {i+1}: {link.get('href')} - Text: '{link.get_text(strip=True)[:50]}'")
        
        # Check if there are any JavaScript-loaded content indicators
        scripts = soup.find_all('script')
        print(f"\nFound {len(scripts)} script tags")
        
        # Look for DataTables or AJAX patterns
        for script in scripts:
            script_text = script.get_text() if script.get_text() else ''
            if any(keyword in script_text.lower() for keyword in ['datatable', 'ajax', 'json', 'api']):
                print("Found potential dynamic loading script")
                print(script_text[:200] + "..." if len(script_text) > 200 else script_text)
                break
                
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_website_content()