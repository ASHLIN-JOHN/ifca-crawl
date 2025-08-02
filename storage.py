"""
Document storage and tracking system
Manages local database of scraped documents to track what's new
"""

import json
import logging
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Set

from scraper import Document


class DocumentStorage:
    """Manages storage and tracking of scraped documents"""
    
    def __init__(self, db_path: str):
        self.db_path = Path(db_path)
        self.logger = logging.getLogger(__name__)
        self._init_database()
    
    def _init_database(self):
        """Initialize SQLite database with documents table"""
        self.db_path.parent.mkdir(exist_ok=True)
        
        with sqlite3.connect(self.db_path) as conn:
            conn.execute('''
                CREATE TABLE IF NOT EXISTS documents (
                    sr_no TEXT,
                    date TEXT,
                    title TEXT,
                    view_url TEXT,
                    download_url TEXT,
                    clean_title TEXT,
                    scraped_at TEXT,
                    downloaded_at TEXT,
                    PRIMARY KEY (sr_no, title)
                )
            ''')
            
            # Create index for faster lookups
            conn.execute('''
                CREATE INDEX IF NOT EXISTS idx_sr_no_title 
                ON documents(sr_no, title)
            ''')
            
            conn.commit()
        
        self.logger.info(f"Database initialized at {self.db_path}")
    
    def add_documents(self, documents: List[Document]):
        """Add new documents to the storage"""
        if not documents:
            return
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            for doc in documents:
                doc_dict = doc.to_dict()
                doc_dict['downloaded_at'] = datetime.now().isoformat()
                
                cursor.execute('''
                    INSERT OR REPLACE INTO documents 
                    (sr_no, date, title, view_url, download_url, clean_title, scraped_at, downloaded_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    doc_dict['sr_no'],
                    doc_dict['date'],
                    doc_dict['title'],
                    doc_dict['view_url'],
                    doc_dict['download_url'],
                    doc_dict['clean_title'],
                    doc_dict['scraped_at'],
                    doc_dict['downloaded_at']
                ))
            
            conn.commit()
        
        self.logger.info(f"Added {len(documents)} documents to storage")
    
    def get_all_documents(self) -> List[Dict]:
        """Get all stored documents"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute('SELECT * FROM documents ORDER BY scraped_at DESC')
            return [dict(row) for row in cursor.fetchall()]
    
    def find_new_documents(self, current_docs: List[Document]) -> List[Document]:
        """Find documents that are new compared to stored documents"""
        stored_docs = self._get_stored_document_keys()
        new_docs = []
        
        for doc in current_docs:
            doc_key = self._get_document_key(doc)
            if doc_key not in stored_docs:
                new_docs.append(doc)
                self.logger.debug(f"Found new document: {doc}")
        
        self.logger.info(f"Found {len(new_docs)} new documents out of {len(current_docs)} total")
        return new_docs
    
    def _get_stored_document_keys(self) -> Set[str]:
        """Get set of keys for all stored documents"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT sr_no, title FROM documents')
            
            return {f"{row[0]}|{row[1]}" for row in cursor.fetchall()}
    
    def _get_document_key(self, doc: Document) -> str:
        """Generate unique key for a document"""
        return f"{doc.sr_no}|{doc.title}"
    
    def get_statistics(self) -> Dict:
        """Get storage statistics"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Total documents
            cursor.execute('SELECT COUNT(*) FROM documents')
            total_docs = cursor.fetchone()[0]
            
            # Documents by date
            cursor.execute('''
                SELECT date, COUNT(*) 
                FROM documents 
                GROUP BY date 
                ORDER BY date DESC 
                LIMIT 10
            ''')
            docs_by_date = cursor.fetchall()
            
            # Recent downloads
            cursor.execute('''
                SELECT COUNT(*) 
                FROM documents 
                WHERE downloaded_at > datetime('now', '-7 days')
            ''')
            recent_downloads = cursor.fetchone()[0]
        
        return {
            'total_documents': total_docs,
            'recent_downloads': recent_downloads,
            'documents_by_date': docs_by_date
        }
    
    def cleanup_old_records(self, days_to_keep: int = 365):
        """Remove old records to keep database size manageable"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                DELETE FROM documents 
                WHERE scraped_at < datetime('now', '-{} days')
            '''.format(days_to_keep))
            
            deleted_count = cursor.rowcount
            conn.commit()
        
        if deleted_count > 0:
            self.logger.info(f"Cleaned up {deleted_count} old records")
        
        return deleted_count
    
    def export_to_json(self, output_path: str):
        """Export all documents to JSON file"""
        documents = self.get_all_documents()
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(documents, f, indent=2, ensure_ascii=False)
        
        self.logger.info(f"Exported {len(documents)} documents to {output_path}")
