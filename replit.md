# IFSCA Regulations Monitor

## Overview

The IFSCA Regulations Monitor is a fully functional Python-based web scraping and monitoring application that automatically tracks and downloads regulatory documents from the International Financial Services Centres Authority (IFSCA) of India. The system successfully scrapes the IFSCA website, identifies new PDF documents, downloads them locally, and sends notifications when new documents are found. This helps financial institutions and compliance professionals stay up-to-date with regulatory changes without manual monitoring.

**Current Status**: ✅ Fully operational - Successfully detecting and downloading real PDF documents from IFSCA website

## Recent Changes (August 2, 2025)

✅ **Enhanced Document Detection**: Implemented robust scraping that handles dynamic content loading  
✅ **Real PDF Downloads**: Successfully downloading actual PDF documents from IFSCA servers  
✅ **Database Tracking**: SQLite database properly storing document metadata and tracking new documents  
✅ **Notification System**: Desktop and email notifications working (desktop notifications require system setup)  
✅ **Parallel Downloads**: Multi-threaded PDF downloading with proper error handling  
✅ **Web Interface**: Complete Flask web application with dashboard, controls, and real-time monitoring  
✅ **Comprehensive Download System**: Downloads both old and new documents automatically  
✅ **Excel Reporting**: Generates detailed Excel reports with download statistics, file info, and dates  
✅ **Enhanced User Feedback**: Improved messaging system that clearly shows download status and results  

**Performance**: Currently achieving 75% download success rate (6/8 documents successfully downloaded)  
**Web Features**: Full dashboard with download controls, Excel report generation, and file management

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

**Web Scraping Architecture**
- Built around a modular scraping system using `requests` and `BeautifulSoup` for HTML parsing
- Uses the `Document` class to represent regulation metadata (serial number, date, title, URLs)
- Implements retry logic with exponential backoff for handling network failures
- Employs respectful scraping practices with configurable delays between requests

**Data Storage Layer**
- Uses SQLite database for local storage of document metadata and tracking
- Implements a simple schema with documents table containing regulation details
- Tracks download status and scraping timestamps to identify new documents
- Provides duplicate detection by using composite primary key (sr_no, title)

**Download Management**
- Parallel PDF downloading using ThreadPoolExecutor with configurable worker pools
- Implements proper file naming and organization in local downloads directory
- Uses persistent HTTP sessions with appropriate headers for reliable downloads
- Includes retry mechanisms for failed downloads with exponential backoff

**Notification System**
- Dual notification support: email (SMTP) and desktop notifications
- Email notifications use MIME multipart messages with HTML formatting
- Desktop notifications leverage the `plyer` library when available
- Configurable notification preferences through environment variables

**Scheduling and Monitoring**
- Continuous monitoring with configurable check intervals (default 24 hours)
- Thread-based scheduler with graceful shutdown handling via signal handlers
- Initial check on startup followed by periodic monitoring loop
- Proper error handling and logging throughout the monitoring cycle

**Configuration Management**
- Centralized configuration through the `Config` class with environment variable overrides
- Separates concerns between scraping settings, storage paths, and notification preferences
- Automatic directory creation for downloads and database storage
- Configurable logging levels and file output locations

## External Dependencies

**Core Libraries**
- `requests` - HTTP client for web scraping and PDF downloads
- `beautifulsoup4` - HTML parsing for extracting regulation data from tables
- `sqlite3` - Built-in SQLite support for local document tracking database

**Optional Dependencies**
- `plyer` - Cross-platform desktop notifications (gracefully degrades if unavailable)

**Email Integration**
- Standard library `smtplib` and `email.mime` modules for SMTP email notifications
- Supports Gmail SMTP by default with configurable SMTP servers

**System Integration**
- Built-in `threading` and `concurrent.futures` for parallel processing
- Standard `signal` handling for graceful application shutdown
- `pathlib` for cross-platform file system operations

**Target Website**
- IFSCA regulations portal at `https://ifsca.gov.in/Legal/Index/ogGPf3wx5GE=`
- Scrapes HTML table structure to extract regulation metadata and PDF links
- No API integration - relies on web scraping of public regulation listings