#!/usr/bin/env python3
"""
Comprehensive IFSCA Document Downloader
Downloads all available documents and generates Excel report
"""

import argparse
import logging
import sys
from pathlib import Path

from config import Config
from enhanced_downloader import EnhancedDownloader
from utils import setup_logging


def main():
    """Main function to run comprehensive download"""
    
    parser = argparse.ArgumentParser(description='IFSCA Comprehensive Document Downloader')
    parser.add_argument('--force-redownload', action='store_true', 
                       help='Force redownload of all documents')
    parser.add_argument('--log-level', choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'], 
                       default='INFO', help='Logging level')
    
    args = parser.parse_args()
    
    # Setup configuration
    config = Config()
    
    # Setup logging
    setup_logging(log_level=args.log_level)
    logger = logging.getLogger(__name__)
    
    logger.info("Starting comprehensive IFSCA document download")
    
    try:
        # Initialize enhanced downloader
        enhanced_downloader = EnhancedDownloader(config)
        
        # Run comprehensive download
        results = enhanced_downloader.download_all_documents(args.force_redownload)
        
        # Print results
        print("\n" + "="*60)
        print("IFSCA COMPREHENSIVE DOWNLOAD RESULTS")
        print("="*60)
        print(f"Total documents found:      {results['total_found']}")
        print(f"New documents to download:  {results['new_documents']}")
        print(f"Already downloaded:         {results['already_downloaded']}")
        print(f"Successfully downloaded:    {results['successful_downloads']}")
        print(f"Failed downloads:           {results['failed_downloads']}")
        
        if results['successful_downloads'] > 0:
            print(f"\nSuccess rate: {(results['successful_downloads']/results['new_documents']*100):.1f}%")
        
        if results['excel_report']:
            print(f"\nExcel report generated: {results['excel_report']}")
        
        if results['downloaded_files']:
            print(f"\nNewly downloaded files:")
            for file_info in results['downloaded_files']:
                print(f"  - {file_info['title'][:60]}... (SR#{file_info['sr_no']})")
        
        print("="*60)
        
        # Clean up failed downloads
        enhanced_downloader.cleanup_failed_downloads()
        
        logger.info("Comprehensive download completed successfully")
        
    except Exception as e:
        logger.error(f"Error in comprehensive download: {e}")
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()