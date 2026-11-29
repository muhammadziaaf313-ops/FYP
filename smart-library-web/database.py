import sqlite3
from datetime import datetime

class Database:
    def __init__(self, db_name='library.db'):
        self.db_name = db_name
        self.init_db()
    
    def init_db(self):
        """Initialize the database with required tables"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS books (
                book_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                author TEXT NOT NULL,
                available INTEGER DEFAULT 1,
                issued_to TEXT,
                issue_date TEXT,
                due_date TEXT
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def add_book(self, book_id, title, author):
        """Add a new book to the database"""
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            
            cursor.execute('INSERT INTO books (book_id, title, author) VALUES (?, ?, ?)',
                         (book_id, title, author))
            
            conn.commit()
            conn.close()
            return True, "Book added successfully!"
        except sqlite3.IntegrityError:
            return False, "Book ID already exists!"
        except Exception as e:
            return False, f"Error adding book: {str(e)}"
    
    def get_books(self):
        """Get all books from the database"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM books ORDER BY book_id')
        books = cursor.fetchall()
        
        conn.close()
        return books
    
    def update_book(self, book_id, title, author):
        """Update book information"""
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            
            cursor.execute('UPDATE books SET title = ?, author = ? WHERE book_id = ?',
                         (title, author, book_id))
            
            success = cursor.rowcount > 0
            conn.commit()
            conn.close()
            return success
        except Exception:
            return False
    
    def delete_book(self, book_id):
        """Delete a book from the database"""
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            
            cursor.execute('DELETE FROM books WHERE book_id = ?', (book_id,))
            
            success = cursor.rowcount > 0
            conn.commit()
            conn.close()
            return success
        except Exception:
            return False
    
    def issue_book(self, book_id, person, issue_date, due_date):
        """Issue a book to a person"""
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            
            # Check if book exists and is available
            cursor.execute('SELECT available FROM books WHERE book_id = ?', (book_id,))
            result = cursor.fetchone()
            
            if not result:
                conn.close()
                return False, "Book not found!"
            
            if result[0] == 0:
                conn.close()
                return False, "Book is already issued!"
            
            # Issue the book
            cursor.execute('''UPDATE books SET available = 0, issued_to = ?, 
                            issue_date = ?, due_date = ? WHERE book_id = ?''',
                         (person, issue_date, due_date, book_id))
            
            conn.commit()
            conn.close()
            return True, f"Book issued to {person} successfully!"
        except Exception as e:
            return False, f"Error issuing book: {str(e)}"
    
    def return_book(self, book_id):
        """Return a book"""
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            
            # Check if book exists and is issued
            cursor.execute('SELECT available FROM books WHERE book_id = ?', (book_id,))
            result = cursor.fetchone()
            
            if not result:
                conn.close()
                return False, "Book not found!"
            
            if result[0] == 1:
                conn.close()
                return False, "Book is not issued!"
            
            # Return the book
            cursor.execute('''UPDATE books SET available = 1, issued_to = NULL, 
                            issue_date = NULL, due_date = NULL WHERE book_id = ?''',
                         (book_id,))
            
            conn.commit()
            conn.close()
            return True, "Book returned successfully!"
        except Exception as e:
            return False, f"Error returning book: {str(e)}"
    
    def search_books(self, keyword):
        """Search books by title, author, or book_id"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
        cursor.execute('''SELECT * FROM books WHERE 
                        book_id LIKE ? OR title LIKE ? OR author LIKE ?
                        ORDER BY book_id''',
                     (f'%{keyword}%', f'%{keyword}%', f'%{keyword}%'))
        
        books = cursor.fetchall()
        conn.close()
        return books