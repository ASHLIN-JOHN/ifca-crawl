"""
Excel reporting module for IFSCA Monitor
Creates detailed Excel reports of downloaded documents
"""

import logging
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any
import pandas as pd
from config import Config


class ExcelReporter:
    """Creates Excel reports of downloaded IFSCA documents"""
    
    def __init__(self, config: Config):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.reports_dir = Path("reports")
        self.reports_dir.mkdir(exist_ok=True)
    
    def generate_download_report(self) -> str:
        """Generate comprehensive Excel report of all downloads"""
        
        # Get data from database
        with sqlite3.connect(self.config.DATABASE_PATH) as conn:
            # Main documents data
            df_documents = pd.read_sql_query("""
                SELECT 
                    sr_no as 'Serial No',
                    date as 'Document Date',
                    title as 'Document Title',
                    download_url as 'Download URL',
                    scraped_at as 'First Scraped',
                    downloaded_at as 'Downloaded At',
                    CASE 
                        WHEN downloaded_at IS NOT NULL THEN 'Downloaded'
                        ELSE 'Pending'
                    END as 'Status'
                FROM documents 
                ORDER BY CAST(sr_no as INTEGER) DESC
            """, conn)
            
            # Summary statistics
            total_documents = len(df_documents)
            downloaded_count = len(df_documents[df_documents['Status'] == 'Downloaded'])
            pending_count = total_documents - downloaded_count
        
        # Get file sizes from downloads folder
        downloads_path = Path(self.config.DOWNLOADS_DIR)
        file_info = {}
        total_size_mb = 0
        
        if downloads_path.exists():
            for file_path in downloads_path.glob("*.pdf"):
                size_bytes = file_path.stat().st_size
                size_mb = size_bytes / (1024 * 1024)
                total_size_mb += size_mb
                file_info[file_path.name] = {
                    'size_mb': round(size_mb, 2),
                    'modified': datetime.fromtimestamp(file_path.stat().st_mtime).strftime('%Y-%m-%d %H:%M:%S')
                }
        
        # Add file information to dataframe
        df_documents['File Size (MB)'] = ''
        df_documents['File Modified'] = ''
        df_documents['Local Filename'] = ''
        
        for idx, row in df_documents.iterrows():
            if row['Status'] == 'Downloaded':
                # Generate expected filename pattern
                import re
                clean_title = re.sub(r'[^\w\s-]', '', row['Document Title'])[:80]
                expected_filename = f"02-08-2025_{row['Serial No']}_{clean_title.replace(' ', '_')}.pdf"
                
                # Find matching file
                for filename, info in file_info.items():
                    if str(row['Serial No']) in filename:
                        df_documents.at[idx, 'File Size (MB)'] = info['size_mb']
                        df_documents.at[idx, 'File Modified'] = info['modified']
                        df_documents.at[idx, 'Local Filename'] = filename
                        break
        
        # Create summary dataframe
        df_summary = pd.DataFrame([
            ['Total Documents Found', total_documents],
            ['Successfully Downloaded', downloaded_count],
            ['Pending Downloads', pending_count],
            ['Download Success Rate', f"{(downloaded_count/total_documents*100):.1f}%" if total_documents > 0 else "0%"],
            ['Total Files Size (MB)', round(total_size_mb, 2)],
            ['Report Generated', datetime.now().strftime('%Y-%m-%d %H:%M:%S')],
            ['Data Source', 'IFSCA Regulations Website'],
            ['Website URL', self.config.BASE_URL]
        ], columns=['Metric', 'Value'])
        
        # Create download history (by date)
        df_downloads_by_date = df_documents[df_documents['Status'] == 'Downloaded'].copy()
        if not df_downloads_by_date.empty:
            df_downloads_by_date['Download Date'] = pd.to_datetime(df_downloads_by_date['Downloaded At']).dt.date
            daily_stats = df_downloads_by_date.groupby('Download Date').size().reset_index(name='Documents Downloaded')
            daily_stats['Download Date'] = daily_stats['Download Date'].astype(str)
        else:
            daily_stats = pd.DataFrame(columns=['Download Date', 'Documents Downloaded'])
        
        # Generate filename with timestamp
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        report_filename = f"IFSCA_Download_Report_{timestamp}.xlsx"
        report_path = self.reports_dir / report_filename
        
        # Create Excel file with multiple sheets
        with pd.ExcelWriter(report_path, engine='openpyxl') as writer:
            # Summary sheet
            df_summary.to_excel(writer, sheet_name='Summary', index=False)
            
            # All documents sheet
            df_documents.to_excel(writer, sheet_name='All Documents', index=False)
            
            # Downloaded only sheet
            downloaded_only = df_documents[df_documents['Status'] == 'Downloaded'].copy()
            downloaded_only.to_excel(writer, sheet_name='Downloaded Documents', index=False)
            
            # Daily download statistics
            daily_stats.to_excel(writer, sheet_name='Daily Statistics', index=False)
            
            # Document types analysis
            if not df_documents.empty:
                # Analyze document types by keywords in titles
                doc_types = []
                for _, row in df_documents.iterrows():
                    title = row['Document Title'].lower()
                    if 'handbook' in title or 'banking' in title:
                        doc_type = 'Banking Handbook'
                    elif 'brochure' in title:
                        doc_type = 'Brochure'
                    elif 'application' in title or 'form' in title:
                        doc_type = 'Application Form'
                    elif 'regulation' in title:
                        doc_type = 'Regulation'
                    elif 'guidance' in title:
                        doc_type = 'Guidance'
                    else:
                        doc_type = 'Other'
                    doc_types.append(doc_type)
                
                df_documents['Document Type'] = doc_types
                type_summary = df_documents['Document Type'].value_counts().reset_index()
                type_summary.columns = ['Document Type', 'Count']
                type_summary.to_excel(writer, sheet_name='Document Types', index=False)
        
        # Format Excel file
        self._format_excel_file(report_path)
        
        self.logger.info(f"Excel report generated: {report_path}")
        return str(report_path)
    
    def _format_excel_file(self, file_path: Path):
        """Apply formatting to Excel file"""
        try:
            from openpyxl import load_workbook
            from openpyxl.styles import Font, PatternFill, Alignment
            
            wb = load_workbook(file_path)
            
            # Format each sheet
            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                
                # Header formatting
                header_font = Font(bold=True, color="FFFFFF")
                header_fill = PatternFill(start_color="4F81BD", end_color="4F81BD", fill_type="solid")
                
                # Format first row as header
                for cell in ws[1]:
                    cell.font = header_font
                    cell.fill = header_fill
                    cell.alignment = Alignment(horizontal="center")
                
                # Auto-adjust column widths
                for column in ws.columns:
                    max_length = 0
                    column_letter = column[0].column_letter
                    
                    for cell in column:
                        try:
                            if len(str(cell.value)) > max_length:
                                max_length = len(str(cell.value))
                        except:
                            pass
                    
                    adjusted_width = min(max_length + 2, 50)  # Cap at 50 characters
                    ws.column_dimensions[column_letter].width = adjusted_width
            
            wb.save(file_path)
            
        except Exception as e:
            self.logger.warning(f"Could not format Excel file: {e}")
    
    def get_latest_report_path(self) -> str:
        """Get path to the most recent report"""
        report_files = list(self.reports_dir.glob("IFSCA_Download_Report_*.xlsx"))
        if report_files:
            latest_report = max(report_files, key=lambda x: x.stat().st_mtime)
            return str(latest_report)
        return ""