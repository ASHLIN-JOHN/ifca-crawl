"""
Configuration settings for IFSCA regulations monitor
"""

import os
from pathlib import Path


class Config:
    """Configuration class with default settings"""
    
    # Website URL
    BASE_URL = "https://ifsca.gov.in/Legal/Index/ogGPf3wx5GE="
    
    # Storage settings
    DATABASE_PATH = "data/documents.db"
    DOWNLOADS_DIR = "downloads"
    
    # Scraping settings
    MAX_WORKERS = 5  # For parallel downloads
    REQUEST_TIMEOUT = 30
    REQUEST_DELAY = 1  # Delay between requests to be respectful
    
    # Monitoring settings
    CHECK_INTERVAL_HOURS = 24  # How often to check for new documents
    CLEANUP_DAYS = 365  # Keep records for this many days
    
    # Email notification settings
    ENABLE_EMAIL_NOTIFICATIONS = os.getenv('ENABLE_EMAIL_NOTIFICATIONS', 'false').lower() == 'true'
    SMTP_SERVER = os.getenv('SMTP_SERVER', 'smtp.gmail.com')
    SMTP_PORT = int(os.getenv('SMTP_PORT', '587'))
    SMTP_USERNAME = os.getenv('SMTP_USERNAME', '')
    SMTP_PASSWORD = os.getenv('SMTP_PASSWORD', '')
    FROM_EMAIL = os.getenv('FROM_EMAIL', '')
    TO_EMAILS = [email.strip() for email in os.getenv('TO_EMAILS', '').split(',') if email.strip()]
    
    # Desktop notification settings
    ENABLE_DESKTOP_NOTIFICATIONS = os.getenv('ENABLE_DESKTOP_NOTIFICATIONS', 'true').lower() == 'true'
    
    # Logging settings
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    LOG_FILE = "logs/ifsca_monitor.log"
    
    def __init__(self):
        """Initialize configuration and create necessary directories"""
        # Create data directory
        Path(self.DATABASE_PATH).parent.mkdir(exist_ok=True)
        
        # Create downloads directory
        Path(self.DOWNLOADS_DIR).mkdir(exist_ok=True)
        
        # Create logs directory
        Path(self.LOG_FILE).parent.mkdir(exist_ok=True)
    
    def validate(self) -> bool:
        """Validate configuration settings"""
        errors = []
        
        # Check email configuration if email notifications are enabled
        if self.ENABLE_EMAIL_NOTIFICATIONS:
            if not self.SMTP_USERNAME:
                errors.append("SMTP_USERNAME is required for email notifications")
            if not self.SMTP_PASSWORD:
                errors.append("SMTP_PASSWORD is required for email notifications")
            if not self.FROM_EMAIL:
                errors.append("FROM_EMAIL is required for email notifications")
            if not self.TO_EMAILS:
                errors.append("TO_EMAILS is required for email notifications")
        
        # Check interval settings
        if self.CHECK_INTERVAL_HOURS < 1:
            errors.append("CHECK_INTERVAL_HOURS must be at least 1")
        
        if self.MAX_WORKERS < 1:
            errors.append("MAX_WORKERS must be at least 1")
        
        if errors:
            print("Configuration errors:")
            for error in errors:
                print(f"  - {error}")
            return False
        
        return True
    
    def print_settings(self):
        """Print current configuration settings"""
        print("IFSCA Monitor Configuration:")
        print(f"  Base URL: {self.BASE_URL}")
        print(f"  Database: {self.DATABASE_PATH}")
        print(f"  Downloads: {self.DOWNLOADS_DIR}")
        print(f"  Check interval: {self.CHECK_INTERVAL_HOURS} hours")
        print(f"  Max workers: {self.MAX_WORKERS}")
        print(f"  Email notifications: {'Enabled' if self.ENABLE_EMAIL_NOTIFICATIONS else 'Disabled'}")
        print(f"  Desktop notifications: {'Enabled' if self.ENABLE_DESKTOP_NOTIFICATIONS else 'Disabled'}")
        print(f"  Log level: {self.LOG_LEVEL}")
