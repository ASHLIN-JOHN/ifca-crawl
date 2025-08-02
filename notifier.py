"""
Notification service for sending alerts about new documents and errors
Supports email notifications and desktop notifications
"""

import logging
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import List

try:
    from plyer import notification
    PLYER_AVAILABLE = True
except ImportError:
    PLYER_AVAILABLE = False

from scraper import Document


class NotificationService:
    """Handles various types of notifications"""
    
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Email configuration
        self.smtp_server = os.getenv('SMTP_SERVER', config.SMTP_SERVER)
        self.smtp_port = int(os.getenv('SMTP_PORT', config.SMTP_PORT))
        self.smtp_username = os.getenv('SMTP_USERNAME', config.SMTP_USERNAME)
        self.smtp_password = os.getenv('SMTP_PASSWORD', config.SMTP_PASSWORD)
        self.from_email = os.getenv('FROM_EMAIL', config.FROM_EMAIL)
        self.to_emails = config.TO_EMAILS
        
        # Notification settings
        self.enable_email = config.ENABLE_EMAIL_NOTIFICATIONS
        self.enable_desktop = config.ENABLE_DESKTOP_NOTIFICATIONS
        
        if self.enable_desktop and not PLYER_AVAILABLE:
            self.logger.warning("Desktop notifications requested but plyer not available")
            self.enable_desktop = False
    
    def send_new_documents_notification(self, documents: List[Document]):
        """Send notification about new documents found"""
        if not documents:
            return
        
        subject = f"IFSCA: {len(documents)} New Regulation Document(s) Found"
        
        # Create message content
        message_parts = [
            f"Found {len(documents)} new IFSCA regulation document(s):",
            "",
        ]
        
        for i, doc in enumerate(documents[:10], 1):  # Limit to first 10 for readability
            message_parts.append(f"{i}. {doc.title}")
            message_parts.append(f"   Date: {doc.date}")
            message_parts.append(f"   SR No: {doc.sr_no}")
            message_parts.append("")
        
        if len(documents) > 10:
            message_parts.append(f"... and {len(documents) - 10} more documents")
            message_parts.append("")
        
        message_parts.append("All documents have been downloaded to the configured directory.")
        message_parts.append("")
        message_parts.append("-- IFSCA Regulations Monitor")
        
        message = "\n".join(message_parts)
        
        # Send notifications
        if self.enable_email:
            self._send_email(subject, message)
        
        if self.enable_desktop:
            self._send_desktop_notification(subject, f"Found {len(documents)} new documents")
        
        # Always log
        self.logger.info(f"Sent notification for {len(documents)} new documents")
    
    def send_error_notification(self, error_message: str):
        """Send notification about errors"""
        subject = "IFSCA Monitor: Error Occurred"
        message = f"An error occurred in the IFSCA Regulations Monitor:\n\n{error_message}\n\nPlease check the logs for more details."
        
        if self.enable_email:
            self._send_email(subject, message)
        
        if self.enable_desktop:
            self._send_desktop_notification(subject, "Error occurred - check logs")
        
        self.logger.error(f"Sent error notification: {error_message}")
    
    def send_summary_notification(self, stats: dict):
        """Send periodic summary notification"""
        subject = "IFSCA Monitor: Periodic Summary"
        
        message_parts = [
            "IFSCA Regulations Monitor - Periodic Summary",
            "",
            f"Total documents tracked: {stats.get('total_documents', 0)}",
            f"Recent downloads (7 days): {stats.get('recent_downloads', 0)}",
            f"Download directory size: {stats.get('total_size_formatted', 'Unknown')}",
            "",
            "Monitor is running normally.",
            "",
            "-- IFSCA Regulations Monitor"
        ]
        
        message = "\n".join(message_parts)
        
        if self.enable_email:
            self._send_email(subject, message)
        
        self.logger.info("Sent periodic summary notification")
    
    def _send_email(self, subject: str, message: str):
        """Send email notification"""
        if not all([self.smtp_server, self.smtp_username, self.smtp_password, self.from_email, self.to_emails]):
            self.logger.warning("Email configuration incomplete, skipping email notification")
            return
        
        try:
            # Create message
            msg = MIMEMultipart()
            msg['From'] = self.from_email
            msg['To'] = ', '.join(self.to_emails)
            msg['Subject'] = subject
            
            # Add body
            msg.attach(MIMEText(message, 'plain'))
            
            # Send email
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.smtp_username, self.smtp_password)
                server.send_message(msg)
            
            self.logger.info(f"Email sent successfully to {len(self.to_emails)} recipients")
            
        except Exception as e:
            self.logger.error(f"Failed to send email notification: {e}")
    
    def _send_desktop_notification(self, title: str, message: str):
        """Send desktop notification"""
        if not PLYER_AVAILABLE:
            return
        
        try:
            notification.notify(
                title=title,
                message=message,
                app_name="IFSCA Monitor",
                timeout=10
            )
            self.logger.debug("Desktop notification sent")
            
        except Exception as e:
            self.logger.error(f"Failed to send desktop notification: {e}")
    
    def test_notifications(self):
        """Test all notification methods"""
        test_subject = "IFSCA Monitor: Test Notification"
        test_message = "This is a test notification from IFSCA Regulations Monitor."
        
        self.logger.info("Testing notification services...")
        
        if self.enable_email:
            try:
                self._send_email(test_subject, test_message)
                self.logger.info("✓ Email notification test successful")
            except Exception as e:
                self.logger.error(f"✗ Email notification test failed: {e}")
        
        if self.enable_desktop:
            try:
                self._send_desktop_notification(test_subject, test_message)
                self.logger.info("✓ Desktop notification test successful")
            except Exception as e:
                self.logger.error(f"✗ Desktop notification test failed: {e}")
        
        return True
