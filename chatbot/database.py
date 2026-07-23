import sqlite3
import os
from typing import List, Dict, Any, Optional
from config import Config
from logger import logger

class Database:
    def __init__(self, db_path: str = Config.DB_PATH):
        self.db_path = db_path
        self.init_db()

    def _get_connection(self) -> sqlite3.Connection:
        """Returns a connection to the SQLite database."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Allow accessing columns by name
        return conn

    def init_db(self) -> None:
        """Initializes database tables if they do not exist."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                # Create Chats table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS Chats (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        session_id TEXT NOT NULL,
                        question TEXT NOT NULL,
                        answer TEXT NOT NULL,
                        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                
                # Create Documents table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS Documents (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        filename TEXT UNIQUE NOT NULL,
                        uploaded_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                
                conn.commit()
            logger.info("Database initialized successfully.")
        except sqlite3.Error as e:
            logger.error(f"Error initializing database: {e}", exc_info=True)
            raise

    def add_chat(self, session_id: str, question: str, answer: str) -> Optional[int]:
        """Inserts a new chat exchange into the database."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO Chats (session_id, question, answer) VALUES (?, ?, ?)",
                    (session_id, question, answer)
                )
                conn.commit()
                return cursor.lastrowid
        except sqlite3.Error as e:
            logger.error(f"Failed to add chat entry: {e}", exc_info=True)
            return None

    def get_chats_by_session(self, session_id: str) -> List[Dict[str, Any]]:
        """Retrieves all chat records for a specific session ID, ordered by timestamp."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT question, answer, timestamp FROM Chats WHERE session_id = ? ORDER BY id ASC",
                    (session_id,)
                )
                rows = cursor.fetchall()
                return [dict(row) for row in rows]
        except sqlite3.Error as e:
            logger.error(f"Failed to get chats for session {session_id}: {e}", exc_info=True)
            return []

    def get_sessions(self) -> List[Dict[str, Any]]:
        """Retrieves a list of unique sessions, using the first question as the session title."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                # Get the first message of each session to use as the title/timestamp
                cursor.execute("""
                    SELECT session_id, question AS title, timestamp 
                    FROM Chats 
                    WHERE id IN (
                        SELECT MIN(id) 
                        FROM Chats 
                        GROUP BY session_id
                    ) 
                    ORDER BY timestamp DESC
                """)
                rows = cursor.fetchall()
                return [dict(row) for row in rows]
        except sqlite3.Error as e:
            logger.error(f"Failed to retrieve sessions: {e}", exc_info=True)
            return []

    def delete_session(self, session_id: str) -> bool:
        """Deletes all chats associated with a given session."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM Chats WHERE session_id = ?", (session_id,))
                conn.commit()
                return True
        except sqlite3.Error as e:
            logger.error(f"Failed to delete session {session_id}: {e}", exc_info=True)
            return False

    def add_document(self, filename: str) -> bool:
        """Records a new uploaded document in the database."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT OR IGNORE INTO Documents (filename) VALUES (?)",
                    (filename,)
                )
                conn.commit()
                return True
        except sqlite3.Error as e:
            logger.error(f"Failed to register document {filename}: {e}", exc_info=True)
            return False

    def get_documents(self) -> List[Dict[str, Any]]:
        """Returns all indexed documents."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT filename, uploaded_at FROM Documents ORDER BY uploaded_at DESC")
                rows = cursor.fetchall()
                return [dict(row) for row in rows]
        except sqlite3.Error as e:
            logger.error(f"Failed to list documents: {e}", exc_info=True)
            return []
