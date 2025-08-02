#!/usr/bin/env python3
"""
IFSCA Regulations PDF Monitor
Main application entry point for monitoring and downloading IFSCA regulation PDFs
"""

import argparse
import logging
import sys
from pathlib import Path

from scraper import IFSCAScraper
from storage import DocumentStorage
from downloader import PDFDownloader
from notifier import NotificationService
from scheduler import SchedulerService
from config import Config
from utils import setup_logging


def main():
    """Main application entry point"""
    parser = argparse.ArgumentParser(description='IFSCA Regulations PDF Monitor')
    parser.add_argument('--run-once', action='store_true', 
                       help='Run once instead of continuous monitoring')
    parser.add_argument('--download-all', action='store_true',
                       help='Download all PDFs regardless of tracking status')
    parser.add_argument('--config', type=str, default='config.py',
                       help='Configuration file path')
    parser.add_argument('--log-level', type=str, default='INFO',
                       choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
                       help='Logging level')
    
    args = parser.parse_args()
    
    # Setup logging
    setup_logging(args.log_level)
    logger = logging.getLogger(__name__)
    
    try:
        # Initialize configuration
        config = Config()
        
        # Create downloads directory if it doesn't exist
        downloads_dir = Path(config.DOWNLOADS_DIR)
        downloads_dir.mkdir(exist_ok=True)
        
        # Initialize services
        storage = DocumentStorage(config.DATABASE_PATH)
        scraper = IFSCAScraper(config.BASE_URL)
        downloader = PDFDownloader(config.DOWNLOADS_DIR, config.MAX_WORKERS)
        notifier = NotificationService(config)
        
        logger.info("Starting IFSCA Regulations PDF Monitor")
        
        if args.run_once:
            # Run once mode
            run_single_check(scraper, storage, downloader, notifier, args.download_all)
        else:
            # Continuous monitoring mode
            scheduler = SchedulerService(config.CHECK_INTERVAL_HOURS)
            scheduler.start_monitoring(scraper, storage, downloader, notifier)
            
    except KeyboardInterrupt:
        logger.info("Application interrupted by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Application error: {e}", exc_info=True)
        sys.exit(1)


def run_single_check(scraper, storage, downloader, notifier, download_all=False):
    """Run a single check for new documents"""
    logger = logging.getLogger(__name__)
    
    try:
        logger.info("Starting document check...")
        
        # Scrape current documents
        current_docs = scraper.scrape_documents()
        logger.info(f"Found {len(current_docs)} documents on website")
        
        if download_all:
            # Download all documents
            new_docs = current_docs
            logger.info("Download all mode: treating all documents as new")
        else:
            # Check for new documents
            new_docs = storage.find_new_documents(current_docs)
            logger.info(f"Found {len(new_docs)} new documents")
        
        if new_docs:
            # Download new documents
            download_results = downloader.download_documents(new_docs)
            
            # Update storage with successful downloads
            successful_downloads = [doc for doc, success in download_results.items() if success]
            if successful_downloads:
                storage.add_documents(successful_downloads)
                logger.info(f"Successfully downloaded {len(successful_downloads)} documents")
                
                # Send notifications
                notifier.send_new_documents_notification(successful_downloads)
            
            # Report failed downloads
            failed_downloads = [doc for doc, success in download_results.items() if not success]
            if failed_downloads:
                logger.warning(f"Failed to download {len(failed_downloads)} documents")
                notifier.send_error_notification(f"Failed to download {len(failed_downloads)} documents")
        else:
            logger.info("No new documents found")
            
    except Exception as e:
        logger.error(f"Error during document check: {e}", exc_info=True)
        notifier.send_error_notification(f"Error during document check: {e}")
        raise


if __name__ == "__main__":
    main()
