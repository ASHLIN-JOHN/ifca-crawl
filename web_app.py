#!/usr/bin/env python3
"""
IFSCA Monitor Web Interface
A Flask web application for monitoring and managing IFSCA document downloads
"""

import os
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from flask import Flask, render_template, jsonify, request, send_file, redirect, url_for
import threading
import time
from config import Config
from storage import DocumentStorage
from scraper import IFSCAScraper
from downloader import PDFDownloader
from notifier import NotificationService
from enhanced_downloader import EnhancedDownloader
from excel_reporter import ExcelReporter

app = Flask(__name__)
app.config['SECRET_KEY'] = 'ifsca-monitor-secret-key'

# Global variables for monitoring
monitoring_active = False
monitoring_thread = None
last_check_time = None
last_check_results = None

def get_system_status():
    """Get current system status and statistics"""
    config = Config()
    storage = DocumentStorage(config.DATABASE_PATH)
    
    # Get document counts
    with sqlite3.connect(config.DATABASE_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM documents")
        total_docs = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM documents WHERE downloaded_at IS NOT NULL")
        downloaded_docs = cursor.fetchone()[0]
        
        cursor.execute("SELECT title, date, downloaded_at FROM documents ORDER BY downloaded_at DESC LIMIT 5")
        recent_downloads = cursor.fetchall()
    
    # Get download folder stats
    downloads_path = Path(config.DOWNLOADS_DIR)
    if downloads_path.exists():
        files = list(downloads_path.glob("*.pdf"))
        total_size = sum(f.stat().st_size for f in files) / (1024 * 1024)  # MB
        file_count = len(files)
    else:
        total_size = 0
        file_count = 0
    
    return {
        'total_documents': total_docs,
        'downloaded_documents': downloaded_docs,
        'recent_downloads': recent_downloads,
        'download_folder_files': file_count,
        'download_folder_size_mb': round(total_size, 2),
        'monitoring_active': monitoring_active,
        'last_check_time': last_check_time,
        'last_check_results': last_check_results
    }

@app.route('/')
def dashboard():
    """Main dashboard page"""
    status = get_system_status()
    return render_template('dashboard.html', status=status)

@app.route('/api/status')
def api_status():
    """API endpoint for system status"""
    return jsonify(get_system_status())

@app.route('/api/documents')
def api_documents():
    """API endpoint for document list"""
    config = Config()
    
    with sqlite3.connect(config.DATABASE_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT sr_no, date, title, download_url, downloaded_at, '' as file_path 
            FROM documents 
            ORDER BY sr_no DESC
        """)
        documents = []
        for row in cursor.fetchall():
            # Use actual filename pattern from downloads folder
            if row[4]:  # If downloaded
                # Extract date and create proper filename matching the pattern
                import re
                clean_title = re.sub(r'[^\w\s-]', '', row[2])[:80]
                filename = f"02-08-2025_{row[0]}_{clean_title.replace(' ', '_')}.pdf"
            else:
                filename = ""
            
            documents.append({
                'sr_no': row[0],
                'date': row[1],
                'title': row[2],
                'pdf_url': row[3],
                'downloaded_at': row[4],
                'file_path': filename,
                'downloaded': row[4] is not None
            })
    
    return jsonify(documents)

@app.route('/api/check-now', methods=['POST'])
def api_check_now():
    """API endpoint to trigger immediate check"""
    global last_check_time, last_check_results
    
    try:
        config = Config()
        scraper = IFSCAScraper(config.BASE_URL)
        downloader = PDFDownloader(config.DOWNLOADS_DIR, config.MAX_WORKERS)
        storage = DocumentStorage(config.DATABASE_PATH)
        notifier = NotificationService(config)
        
        # Scrape documents
        documents = scraper.scrape_documents()
        new_documents = storage.find_new_documents(documents)
        
        results = {
            'total_found': len(documents),
            'new_documents': len(new_documents),
            'downloaded': 0,
            'failed': 0
        }
        
        if new_documents:
            # Download new documents
            download_results = downloader.download_documents(new_documents)
            successful_downloads = [doc for doc, success in download_results.items() if success]
            
            # Update storage
            storage.add_documents(successful_downloads)
            
            results['downloaded'] = len(successful_downloads)
            results['failed'] = len(new_documents) - len(successful_downloads)
            
            # Send notification
            if successful_downloads:
                notifier.send_new_documents_notification(successful_downloads)
        
        last_check_time = datetime.now().isoformat()
        last_check_results = results
        
        return jsonify({'success': True, 'results': results})
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/start-monitoring', methods=['POST'])
def api_start_monitoring():
    """API endpoint to start continuous monitoring"""
    global monitoring_active, monitoring_thread
    
    if not monitoring_active:
        monitoring_active = True
        monitoring_thread = threading.Thread(target=monitoring_loop, daemon=True)
        monitoring_thread.start()
        return jsonify({'success': True, 'message': 'Monitoring started'})
    else:
        return jsonify({'success': False, 'message': 'Monitoring already active'})

@app.route('/api/stop-monitoring', methods=['POST'])
def api_stop_monitoring():
    """API endpoint to stop continuous monitoring"""
    global monitoring_active
    
    monitoring_active = False
    return jsonify({'success': True, 'message': 'Monitoring stopped'})

@app.route('/api/download-all', methods=['POST'])
def api_download_all():
    """API endpoint to download all documents (old and new)"""
    try:
        config = Config()
        enhanced_downloader = EnhancedDownloader(config)
        
        # Get force_redownload parameter
        force_redownload = request.json.get('force_redownload', False) if request.is_json else False
        
        # Start comprehensive download
        results = enhanced_downloader.download_all_documents(force_redownload)
        
        # Create a more informative message
        if results['successful_downloads'] > 0:
            message = f"Downloaded {results['successful_downloads']} new documents successfully!"
        elif results['already_downloaded'] > 0:
            message = f"All {results['already_downloaded']} documents are already downloaded and up-to-date!"
        else:
            message = "No documents found to download."
        
        if results['excel_report']:
            message += " Excel report updated with latest data."
        
        return jsonify({
            'success': True, 
            'results': results,
            'message': message
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/generate-excel', methods=['POST'])
def api_generate_excel():
    """API endpoint to generate Excel report"""
    try:
        config = Config()
        excel_reporter = ExcelReporter(config)
        
        report_path = excel_reporter.generate_download_report()
        
        return jsonify({
            'success': True,
            'report_path': report_path,
            'message': 'Excel report generated successfully'
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/download-excel')
def download_excel():
    """Download the latest Excel report"""
    try:
        config = Config()
        excel_reporter = ExcelReporter(config)
        
        report_path = excel_reporter.get_latest_report_path()
        if report_path and Path(report_path).exists():
            return send_file(report_path, as_attachment=True)
        else:
            return "No Excel report found. Generate one first.", 404
            
    except Exception as e:
        return f"Error: {str(e)}", 500

@app.route('/download/<path:filename>')
def download_file(filename):
    """Download a PDF file"""
    config = Config()
    file_path = Path(config.DOWNLOADS_DIR) / filename
    
    if file_path.exists() and file_path.suffix.lower() == '.pdf':
        return send_file(file_path, as_attachment=True)
    else:
        return "File not found", 404

def monitoring_loop():
    """Background monitoring loop"""
    global last_check_time, last_check_results
    
    while monitoring_active:
        try:
            config = Config()
            scraper = IFSCAScraper(config.BASE_URL)
            downloader = PDFDownloader(config.DOWNLOADS_DIR, config.MAX_WORKERS)
            storage = DocumentStorage(config.DATABASE_PATH)
            notifier = NotificationService(config)
            
            # Scrape documents
            documents = scraper.scrape_documents()
            new_documents = storage.find_new_documents(documents)
            
            results = {
                'total_found': len(documents),
                'new_documents': len(new_documents),
                'downloaded': 0,
                'failed': 0
            }
            
            if new_documents:
                # Download new documents
                download_results = downloader.download_documents(new_documents)
                successful_downloads = [doc for doc, success in download_results.items() if success]
                
                # Update storage
                storage.add_documents(successful_downloads)
                
                results['downloaded'] = len(successful_downloads)
                results['failed'] = len(new_documents) - len(successful_downloads)
                
                # Send notification
                if successful_downloads:
                    notifier.send_new_documents_notification(successful_downloads)
            
            last_check_time = datetime.now().isoformat()
            last_check_results = results
            
        except Exception as e:
            print(f"Error in monitoring loop: {e}")
        
        # Wait 24 hours (86400 seconds) or check every minute for demo purposes
        time.sleep(3600)  # Check every hour for demo

if __name__ == '__main__':
    # Create necessary directories
    config = Config()
    Path(config.DOWNLOADS_DIR).mkdir(exist_ok=True)
    Path(config.DATABASE_PATH).parent.mkdir(exist_ok=True)
    
    # Initialize database
    storage = DocumentStorage(config.DATABASE_PATH)
    
    app.run(host='0.0.0.0', port=5000, debug=True)