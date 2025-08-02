"""
Scheduler service for periodic monitoring of IFSCA regulations
Handles automatic checking at specified intervals
"""

import logging
import signal
import sys
import time
from datetime import datetime, timedelta
from threading import Event, Thread

from scraper import IFSCAScraper
from storage import DocumentStorage
from downloader import PDFDownloader
from notifier import NotificationService


class SchedulerService:
    """Manages periodic checking for new documents"""
    
    def __init__(self, check_interval_hours: int = 24):
        self.check_interval_hours = check_interval_hours
        self.check_interval_seconds = check_interval_hours * 3600
        self.logger = logging.getLogger(__name__)
        self.stop_event = Event()
        self.worker_thread = None
        
        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def start_monitoring(self, scraper: IFSCAScraper, storage: DocumentStorage, 
                        downloader: PDFDownloader, notifier: NotificationService):
        """Start continuous monitoring"""
        self.logger.info(f"Starting continuous monitoring (check every {self.check_interval_hours} hours)")
        
        # Run initial check
        self._run_check(scraper, storage, downloader, notifier)
        
        # Start worker thread for periodic checks
        self.worker_thread = Thread(
            target=self._monitoring_loop,
            args=(scraper, storage, downloader, notifier),
            daemon=False
        )
        self.worker_thread.start()
        
        # Wait for stop signal
        try:
            while not self.stop_event.is_set():
                self.stop_event.wait(1)
        except KeyboardInterrupt:
            pass
        
        self.stop_monitoring()
    
    def _monitoring_loop(self, scraper: IFSCAScraper, storage: DocumentStorage,
                        downloader: PDFDownloader, notifier: NotificationService):
        """Main monitoring loop"""
        while not self.stop_event.is_set():
            try:
                # Wait for next check time
                self.logger.info(f"Next check scheduled in {self.check_interval_hours} hours")
                
                if self.stop_event.wait(self.check_interval_seconds):
                    break  # Stop signal received
                
                # Run periodic check
                self._run_check(scraper, storage, downloader, notifier)
                
            except Exception as e:
                self.logger.error(f"Error in monitoring loop: {e}", exc_info=True)
                notifier.send_error_notification(f"Monitoring loop error: {e}")
                
                # Wait a bit before retrying
                if not self.stop_event.wait(300):  # 5 minutes
                    continue
    
    def _run_check(self, scraper: IFSCAScraper, storage: DocumentStorage,
                  downloader: PDFDownloader, notifier: NotificationService):
        """Run a single check for new documents"""
        check_start_time = datetime.now()
        self.logger.info(f"Starting scheduled check at {check_start_time}")
        
        try:
            # Test website connectivity first
            if not scraper.test_connection():
                error_msg = "Cannot connect to IFSCA website"
                self.logger.error(error_msg)
                notifier.send_error_notification(error_msg)
                return
            
            # Scrape current documents
            current_docs = scraper.scrape_documents()
            self.logger.info(f"Found {len(current_docs)} documents on website")
            
            if not current_docs:
                self.logger.warning("No documents found on website")
                return
            
            # Check for new documents
            new_docs = storage.find_new_documents(current_docs)
            
            if new_docs:
                self.logger.info(f"Found {len(new_docs)} new documents")
                
                # Download new documents
                download_results = downloader.download_documents(new_docs)
                
                # Update storage with successful downloads
                successful_downloads = [doc for doc, success in download_results.items() if success]
                if successful_downloads:
                    storage.add_documents(successful_downloads)
                    self.logger.info(f"Successfully downloaded {len(successful_downloads)} new documents")
                    
                    # Send notification about new documents
                    notifier.send_new_documents_notification(successful_downloads)
                
                # Handle failed downloads
                failed_downloads = [doc for doc, success in download_results.items() if not success]
                if failed_downloads:
                    error_msg = f"Failed to download {len(failed_downloads)} documents"
                    self.logger.warning(error_msg)
                    notifier.send_error_notification(error_msg)
            else:
                self.logger.info("No new documents found")
            
            # Log check completion
            check_duration = datetime.now() - check_start_time
            self.logger.info(f"Check completed in {check_duration.total_seconds():.1f} seconds")
            
        except Exception as e:
            error_msg = f"Error during scheduled check: {e}"
            self.logger.error(error_msg, exc_info=True)
            notifier.send_error_notification(error_msg)
    
    def stop_monitoring(self):
        """Stop the monitoring service"""
        self.logger.info("Stopping monitoring service...")
        self.stop_event.set()
        
        if self.worker_thread and self.worker_thread.is_alive():
            self.worker_thread.join(timeout=10)
            if self.worker_thread.is_alive():
                self.logger.warning("Worker thread did not stop gracefully")
        
        self.logger.info("Monitoring service stopped")
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        self.logger.info(f"Received signal {signum}, initiating shutdown...")
        self.stop_event.set()
    
    def get_next_check_time(self) -> datetime:
        """Get the time of the next scheduled check"""
        return datetime.now() + timedelta(hours=self.check_interval_hours)
    
    def send_summary_notification(self, storage: DocumentStorage, downloader: PDFDownloader, 
                                 notifier: NotificationService):
        """Send periodic summary notification"""
        try:
            # Gather statistics
            storage_stats = storage.get_statistics()
            download_stats = downloader.get_download_stats()
            
            combined_stats = {
                **storage_stats,
                **download_stats,
                'next_check': self.get_next_check_time().strftime('%Y-%m-%d %H:%M:%S')
            }
            
            notifier.send_summary_notification(combined_stats)
            
        except Exception as e:
            self.logger.error(f"Error sending summary notification: {e}")
