from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify, send_file
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
import sqlite3
import os
import pandas as pd
import io
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, HRFlowable, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-this'
app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'static', 'uploads', 'students')
app.config['BOOK_COVERS_FOLDER'] = os.path.join(app.root_path, 'static', 'uploads', 'book_covers')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Ensure upload directories exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['BOOK_COVERS_FOLDER'], exist_ok=True)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}
ALLOWED_COVER_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp'}

DEPARTMENTS = ['computer_science', 'botany', 'chemistry', 'hpe', 'urdu', 'zoology', 'political_science', 'physics', 'economics']

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Database setup
class LibraryDB:
    def __init__(self, db_name='library.db'):
        self.db_name = db_name
        self.init_db()
    
    def init_db(self):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            
            # Department-specific book tables
            departments = ['computer_science', 'botany', 'chemistry', 'hpe', 'urdu', 'zoology', 'political_science', 'physics', 'economics']
            
            for dept in departments:
                cursor.execute(f'''
                    CREATE TABLE IF NOT EXISTS books_{dept} (
                        book_id TEXT PRIMARY KEY,
                        title TEXT NOT NULL,
                        author TEXT NOT NULL,
                        available INTEGER DEFAULT 1,
                        issued_to TEXT,
                        issue_date TEXT,
                        due_date TEXT,
                        subject TEXT
                    )
                ''')
            
            # Keep original books table for backward compatibility
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS books (
                    book_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    author TEXT NOT NULL,
                    available INTEGER DEFAULT 1,
                    issued_to TEXT,
                    issue_date TEXT,
                    due_date TEXT,
                    subject TEXT
                )
            ''')
            
            # Users table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE,
                    password TEXT,
                    role TEXT NOT NULL,
                    student_id TEXT,
                    books_borrowed INTEGER DEFAULT 0,
                    student_name TEXT,
                    class_semester TEXT
                )
            ''')
            
            # Transactions table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    book_id TEXT,
                    student_id TEXT,
                    student_name TEXT,
                    class_semester TEXT,
                    subject TEXT,
                    issue_date TEXT,
                    due_date TEXT,
                    return_date TEXT,
                    fine REAL DEFAULT 0,
                    status TEXT DEFAULT 'issued'
                )
            ''')
            
            # Add new columns to existing tables if they don't exist
            try:
                cursor.execute('ALTER TABLE books ADD COLUMN subject TEXT')
            except sqlite3.OperationalError:
                pass  # Column already exists
            
            try:
                cursor.execute('ALTER TABLE books ADD COLUMN department TEXT')
            except sqlite3.OperationalError:
                pass  # Column already exists
            
            # Add subject column to all department tables
            for dept in departments:
                try:
                    cursor.execute(f'ALTER TABLE books_{dept} ADD COLUMN subject TEXT')
                except sqlite3.OperationalError:
                    pass
            
            try:
                cursor.execute('ALTER TABLE users ADD COLUMN student_image TEXT')
            except sqlite3.OperationalError:
                pass
            
            try:
                cursor.execute('ALTER TABLE users ADD COLUMN student_name TEXT')
            except sqlite3.OperationalError:
                pass
            
            try:
                cursor.execute('ALTER TABLE users ADD COLUMN class_semester TEXT')
            except sqlite3.OperationalError:
                pass
            
            try:
                cursor.execute('ALTER TABLE users ADD COLUMN mobile_number TEXT')
            except sqlite3.OperationalError:
                pass

            # New book metadata columns — all optional, NULL default
            new_book_cols = [
                ('isbn',             'TEXT'),
                ('publisher',        'TEXT'),
                ('year_published',   'TEXT'),
                ('edition',          'TEXT'),
                ('total_copies',     'INTEGER DEFAULT 1'),
                ('available_copies', 'INTEGER DEFAULT 1'),
                ('cover_image',      'TEXT'),
            ]
            book_tables = ['books'] + [f'books_{d}' for d in
                ['computer_science','botany','chemistry','hpe','urdu',
                 'zoology','political_science','physics','economics']]
            for tbl in book_tables:
                for col, col_type in new_book_cols:
                    try:
                        cursor.execute(f'ALTER TABLE {tbl} ADD COLUMN {col} {col_type}')
                    except sqlite3.OperationalError:
                        pass

            # Messages / Notifications table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id TEXT NOT NULL,
                    message TEXT NOT NULL,
                    status TEXT DEFAULT 'unread',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # Student notifications table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS student_notifications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id TEXT NOT NULL,
                    message TEXT NOT NULL,
                    is_read INTEGER DEFAULT 0,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # Book requests table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS book_requests (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id TEXT NOT NULL,
                    book_id TEXT NOT NULL,
                    request_date DATETIME DEFAULT CURRENT_TIMESTAMP,
                    status TEXT DEFAULT 'pending'
                )
            ''')

            try:
                cursor.execute('ALTER TABLE transactions ADD COLUMN student_name TEXT')
            except sqlite3.OperationalError:
                pass
            
            try:
                cursor.execute('ALTER TABLE transactions ADD COLUMN class_semester TEXT')
            except sqlite3.OperationalError:
                pass
            
            try:
                cursor.execute('ALTER TABLE transactions ADD COLUMN subject TEXT')
            except sqlite3.OperationalError:
                pass
            
            # Create default admin user
            cursor.execute('SELECT * FROM users WHERE username = ?', ('admin',))
            if not cursor.fetchone():
                admin_password = generate_password_hash('admin123')
                cursor.execute('INSERT INTO users (username, password, role) VALUES (?, ?, ?)',
                             ('admin', admin_password, 'admin'))
            
            conn.commit()
    
    def get_department_table(self, department):
        return f"books_{department.replace(' ', '_').lower()}"

    def get_book_tables(self):
        return ['books'] + [f'books_{dept}' for dept in DEPARTMENTS]

    def add_book(self, book_id, title, author, department,
                 isbn=None, publisher=None, year_published=None,
                 edition=None, total_copies=1, cover_image=None):
        try:
            with sqlite3.connect(self.db_name, timeout=10) as conn:
                cursor = conn.cursor()
                table_name = self.get_department_table(department)

                # Check if book_id already exists in this department table
                cursor.execute(
                    f'SELECT total_copies FROM {table_name} WHERE book_id = ?',
                    (book_id,)
                )
                existing = cursor.fetchone()
                if existing:
                    return False, 'DUPLICATE', existing[0]

                cursor.execute(
                    f'INSERT INTO {table_name} '
                    f'(book_id, title, author, isbn, publisher, '
                    f'year_published, edition, total_copies, available_copies, cover_image) '
                    f'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                    (book_id, title, author, isbn, publisher,
                     year_published, edition, total_copies, total_copies, cover_image)
                )
                conn.commit()
            return True, 'Book added successfully!'
        except sqlite3.IntegrityError:
            return False, 'Book ID already exists!'
        except Exception as e:
            return False, f'Error adding book: {str(e)}'

    def increase_book_copies(self, book_id, add_copies=1):
        table_name = self.find_book_table(book_id)
        if not table_name:
            return False, 'Book not found'
        try:
            with sqlite3.connect(self.db_name, timeout=10) as conn:
                cursor = conn.cursor()
                cursor.execute(f'''
                    UPDATE {table_name}
                    SET total_copies     = total_copies     + ?,
                        available_copies = available_copies + ?
                    WHERE book_id = ?
                ''', (add_copies, add_copies, book_id))
                conn.commit()
            return True, f'{add_copies} copy/copies added successfully!'
        except Exception as e:
            return False, f'Error updating copies: {str(e)}'
    
    def get_books_by_department(self, department):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            try:
                cursor.execute(f'SELECT * FROM books_{department} ORDER BY book_id')
                books = cursor.fetchall()
                return books
            except sqlite3.OperationalError:
                return []  # Table doesn't exist yet
    
    def search_books_by_department(self, keyword, department):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            try:
                if keyword and keyword.strip():
                    cursor.execute(f'''SELECT * FROM books_{department} WHERE 
                                    book_id LIKE ? OR title LIKE ? OR author LIKE ?
                                    ORDER BY book_id''',
                                 (f'%{keyword}%', f'%{keyword}%', f'%{keyword}%'))
                else:
                    cursor.execute(f'SELECT * FROM books_{department} ORDER BY book_id')
                books = cursor.fetchall()
                return books
            except sqlite3.OperationalError:
                return []  # Table doesn't exist yet
    
    def get_books(self):
        all_books = []
        
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()

            try:
                cursor.execute("SELECT *, 'General' AS department FROM books ORDER BY book_id")
                all_books.extend(cursor.fetchall())
            except sqlite3.OperationalError:
                pass

            for dept in DEPARTMENTS:
                try:
                    cursor.execute(f'SELECT *, ? as department FROM books_{dept} ORDER BY book_id', (dept.replace('_', ' '),))
                    books = cursor.fetchall()
                    all_books.extend(books)
                except sqlite3.OperationalError:
                    pass  # Table doesn't exist yet
        
        return sorted(all_books, key=lambda x: x[0])
    
    def get_available_books(self):
        all_books = []
        
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()

            try:
                cursor.execute("SELECT *, 'General' AS department FROM books WHERE available = 1 ORDER BY book_id")
                all_books.extend(cursor.fetchall())
            except sqlite3.OperationalError:
                pass

            for dept in DEPARTMENTS:
                try:
                    cursor.execute(f'SELECT *, ? as department FROM books_{dept} WHERE available = 1 ORDER BY book_id', (dept.replace('_', ' '),))
                    books = cursor.fetchall()
                    all_books.extend(books)
                except sqlite3.OperationalError:
                    pass  # Table doesn't exist yet
        
        return sorted(all_books, key=lambda x: x[0])
    
    def find_book_table(self, book_id):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()

            try:
                cursor.execute('SELECT book_id FROM books WHERE book_id = ?', (book_id,))
                if cursor.fetchone():
                    return 'books'
            except sqlite3.OperationalError:
                pass

            for dept in DEPARTMENTS:
                try:
                    cursor.execute(f'SELECT book_id FROM books_{dept} WHERE book_id = ?', (book_id,))
                    if cursor.fetchone():
                        return f'books_{dept}'
                except sqlite3.OperationalError:
                    pass
        return None
    
    def update_book(self, book_id, title, author):
        try:
            table_name = self.find_book_table(book_id)
            if not table_name:
                return False
                
            with sqlite3.connect(self.db_name, timeout=10) as conn:
                cursor = conn.cursor()
                cursor.execute(f'UPDATE {table_name} SET title = ?, author = ? WHERE book_id = ?',
                             (title, author, book_id))
                success = cursor.rowcount > 0
                conn.commit()
            return success
        except Exception:
            return False
    
    def delete_book(self, book_id):
        try:
            table_name = self.find_book_table(book_id)
            if not table_name:
                return False
                
            with sqlite3.connect(self.db_name, timeout=10) as conn:
                cursor = conn.cursor()
                cursor.execute(f'DELETE FROM {table_name} WHERE book_id = ?', (book_id,))
                success = cursor.rowcount > 0
                conn.commit()
            return success
        except Exception:
            return False
    
    def issue_book(self, book_id, student_id, days=14, subject=None):
        try:
            with sqlite3.connect(self.db_name, timeout=10) as conn:
                cursor = conn.cursor()
                
                # Check if book is available
                table_name = self.find_book_table(book_id)
                if not table_name:
                    return False, "Book not found!"

                cursor.execute(
                    f'SELECT available_copies, subject FROM {table_name} WHERE book_id = ?',
                    (book_id,)
                )
                result = cursor.fetchone()

                if not result or result[0] <= 0:
                    return False, "No copies available!"

                book_subject = result[1] if len(result) > 1 else subject
                
                # Get student details
                cursor.execute('SELECT student_name, class_semester FROM users WHERE student_id = ?', (student_id,))
                student_result = cursor.fetchone()
                
                if not student_result:
                    return False, "Student not found!"
                
                student_name, class_semester = student_result
                
                # Check student's current books - Count active transactions
                cursor.execute('SELECT COUNT(*) FROM transactions WHERE student_id = ? AND status = ?', (student_id, 'issued'))
                current_books = cursor.fetchone()[0]
                
                if current_books >= 3:  # Max 3 books per student
                    return False, "Student has reached maximum book limit (3 books)!"
                
                issue_date = datetime.now().strftime("%Y-%m-%d")
                due_date = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")
                
                # Update book status — decrement available_copies, set available flag
                if subject and not (result[1] if len(result) > 1 else None):
                    cursor.execute(f'''
                        UPDATE {table_name}
                        SET available_copies = available_copies - 1,
                            available = CASE WHEN available_copies - 1 <= 0 THEN 0 ELSE 1 END,
                            issued_to = ?, issue_date = ?, due_date = ?, subject = ?
                        WHERE book_id = ?
                    ''', (student_id, issue_date, due_date, subject, book_id))
                else:
                    cursor.execute(f'''
                        UPDATE {table_name}
                        SET available_copies = available_copies - 1,
                            available = CASE WHEN available_copies - 1 <= 0 THEN 0 ELSE 1 END,
                            issued_to = ?, issue_date = ?, due_date = ?
                        WHERE book_id = ?
                    ''', (student_id, issue_date, due_date, book_id))
                
                # Add transaction with enhanced details
                cursor.execute('INSERT INTO transactions (book_id, student_id, student_name, class_semester, subject, issue_date, due_date) VALUES (?, ?, ?, ?, ?, ?, ?)',
                             (book_id, student_id, student_name, class_semester, book_subject, issue_date, due_date))
                
                # Update user's book count
                cursor.execute('UPDATE users SET books_borrowed = books_borrowed + 1 WHERE student_id = ?', (student_id,))
                
                conn.commit()
            return True, "Book issued successfully!"
        except Exception as e:
            return False, f"Error issuing book: {str(e)}"
    
    def return_book(self, book_id):
        try:
            with sqlite3.connect(self.db_name, timeout=10) as conn:
                cursor = conn.cursor()
                
                # Get book info
                table_name = self.find_book_table(book_id)
                if not table_name:
                    return False, "Book not found!"
                    
                cursor.execute(f'SELECT issued_to, due_date FROM {table_name} WHERE book_id = ? AND available = 0', (book_id,))
                result = cursor.fetchone()
                
                if not result:
                    return False, "Book not found or not issued!"
                
                student_id, due_date = result
                return_date = datetime.now().strftime("%Y-%m-%d")
                
                # Calculate fine with integer arithmetic
                fine = 0
                if due_date:
                    due = datetime.strptime(due_date, "%Y-%m-%d")
                    if datetime.now() > due:
                        days_late = int((datetime.now() - due).days)
                        fine = int(days_late * 100)  # 100 PKR per day
                
                # Update book status — increment available_copies, always mark available
                cursor.execute(f'''
                    UPDATE {table_name}
                    SET available_copies = available_copies + 1,
                        available = 1,
                        issued_to = NULL, issue_date = NULL, due_date = NULL
                    WHERE book_id = ?
                ''', (book_id,))
                
                # Update transaction with integer fine
                cursor.execute('UPDATE transactions SET return_date = ?, fine = ?, status = ? WHERE book_id = ? AND student_id = ? AND status = ?',
                             (return_date, fine, 'returned', book_id, student_id, 'issued'))
                
                # Update user's book count
                cursor.execute('UPDATE users SET books_borrowed = books_borrowed - 1 WHERE student_id = ?', (student_id,))
                
                conn.commit()
            return True, f"Book returned successfully! Fine: {fine} PKR"
        except Exception as e:
            return False, f"Error returning book: {str(e)}"
    
    def search_books(self, keyword):
        all_books = []
        
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()

            try:
                if keyword and keyword.strip():
                    cursor.execute("SELECT *, 'General' as department FROM books WHERE book_id LIKE ? OR title LIKE ? OR author LIKE ? ORDER BY book_id",
                                   (f'%{keyword}%', f'%{keyword}%', f'%{keyword}%'))
                else:
                    cursor.execute("SELECT *, 'General' as department FROM books ORDER BY book_id")
                all_books.extend(cursor.fetchall())
            except sqlite3.OperationalError:
                pass
            
            for dept in DEPARTMENTS:
                try:
                    if keyword and keyword.strip():
                        cursor.execute(f'''SELECT *, ? as department FROM books_{dept} WHERE 
                                        book_id LIKE ? OR title LIKE ? OR author LIKE ?
                                        ORDER BY book_id''',
                                     (dept.replace('_', ' '), f'%{keyword}%', f'%{keyword}%', f'%{keyword}%'))
                    else:
                        cursor.execute(f'SELECT *, ? as department FROM books_{dept} ORDER BY book_id', (dept.replace('_', ' '),))
                    books = cursor.fetchall()
                    all_books.extend(books)
                except sqlite3.OperationalError:
                    pass  # Table doesn't exist yet
        
        return sorted(all_books, key=lambda x: x[0])
    
    def create_user(self, username, password, role, student_id=None, student_name=None, student_image=None, class_semester=None):
        try:
            with sqlite3.connect(self.db_name, timeout=10) as conn:
                cursor = conn.cursor()
                hashed_password = generate_password_hash(password) if password else None
                
                if role == 'student':
                    cursor.execute('INSERT INTO users (username, password, role, student_id, student_name, class_semester, student_image) VALUES (?, ?, ?, ?, ?, ?, ?)',
                                 (username, hashed_password, role, student_id, student_name or 'Unknown', class_semester, student_image))
                else:
                    cursor.execute('INSERT INTO users (username, password, role, student_id, student_name, class_semester, student_image) VALUES (?, ?, ?, ?, ?, ?, ?)',
                                 (username, hashed_password, role, student_id, student_name or username, class_semester, student_image))
                conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False
        except Exception:
            return False
    
    def verify_user(self, username, password, role=None):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            
            if role == 'student':
                cursor.execute(
                    'SELECT password, role, student_id FROM users WHERE (student_name = ? OR student_id = ? OR username = ?) AND role = "student"',
                    (username, username, username)
                )
            else:
                cursor.execute('SELECT password, role, student_id FROM users WHERE username = ? AND role = "admin"', (username,))
            
            result = cursor.fetchone()
        
        if not result:
            return False, None, None, 'not_found'
        
        stored_password = result[0]
        if not stored_password:
            return False, None, None, 'no_password'
        
        if not check_password_hash(stored_password, password):
            return False, None, None, 'wrong_password'
        
        return True, result[1], result[2], 'success'
    
    def get_student_history(self, student_id):
        departments = ['computer_science', 'botany', 'chemistry', 'hpe', 'urdu', 'zoology', 'political_science', 'physics', 'economics']
        
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            history = []
            
            # Get transactions and match with books from department tables
            cursor.execute('SELECT * FROM transactions WHERE student_id = ? ORDER BY issue_date DESC', (student_id,))
            transactions = cursor.fetchall()
            
            for transaction in transactions:
                book_id = transaction[1]
                # Find book details from appropriate department table
                book_found = False
                for dept in departments:
                    try:
                        cursor.execute(f'SELECT title, author FROM books_{dept} WHERE book_id = ?', (book_id,))
                        book_result = cursor.fetchone()
                        if book_result:
                            # Combine transaction with book details
                            history.append(transaction + book_result)
                            book_found = True
                            break
                    except sqlite3.OperationalError:
                        pass
                
                if not book_found:
                    # Add transaction without book details if book not found
                    history.append(transaction + ('Unknown', 'Unknown'))
            
        return history
    
    def get_all_transactions(self):
        departments = ['computer_science', 'botany', 'chemistry', 'hpe', 'urdu', 'zoology', 'political_science', 'physics', 'economics']
        
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            transactions = []
            
            # Get all transactions and match with books from department tables
            cursor.execute('SELECT * FROM transactions ORDER BY issue_date DESC')
            all_transactions = cursor.fetchall()
            
            for transaction in all_transactions:
                book_id = transaction[1]
                # Find book details from appropriate department table
                book_found = False
                for dept in departments:
                    try:
                        cursor.execute(f'SELECT title, author FROM books_{dept} WHERE book_id = ?', (book_id,))
                        book_result = cursor.fetchone()
                        if book_result:
                            # Combine transaction with book details
                            transactions.append(transaction + book_result)
                            book_found = True
                            break
                    except sqlite3.OperationalError:
                        pass
                
                if not book_found:
                    # Add transaction without book details if book not found
                    transactions.append(transaction + ('Unknown', 'Unknown'))
            
        return transactions
    
    def get_all_students(self):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM users WHERE role = "student" ORDER BY student_id')
            students = cursor.fetchall()
        return students
    
    def get_student_by_id(self, student_id):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM users WHERE student_id = ? AND role = "student"', (student_id,))
            student = cursor.fetchone()
        return student
    
    def update_student(self, student_id, student_name, class_semester):
        try:
            with sqlite3.connect(self.db_name, timeout=10) as conn:
                cursor = conn.cursor()
                cursor.execute('UPDATE users SET student_name = ?, class_semester = ? WHERE student_id = ? AND role = "student"',
                             (student_name, class_semester, student_id))
                success = cursor.rowcount > 0
                conn.commit()
            return success
        except Exception:
            return False
    
    def delete_student(self, student_id):
        try:
            with sqlite3.connect(self.db_name, timeout=10) as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM users WHERE student_id = ? AND role = "student"', (student_id,))
                success = cursor.rowcount > 0
                conn.commit()
            return success
        except Exception:
            return False
    
    def set_student_password(self, student_id, password):
        try:
            hashed = generate_password_hash(password)
            with sqlite3.connect(self.db_name, timeout=10) as conn:
                cursor = conn.cursor()
                cursor.execute('UPDATE users SET password = ? WHERE student_id = ? AND role = "student"',
                             (hashed, student_id))
                conn.commit()
            return cursor.rowcount > 0
        except Exception:
            return False
    
    def student_exists_in_department(self, student_id, department):
        """Check if student ID exists within a specific department"""
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT id FROM users WHERE student_id = ? AND role = "student" AND class_semester LIKE ?',
                         (student_id, f'%{department}%'))
            return cursor.fetchone() is not None

    # ── Notification / Messaging methods ────────────────────────────────────

    def send_message(self, student_id, message):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute(
                'INSERT INTO messages (student_id, message) VALUES (?, ?)',
                (student_id, message)
            )
            conn.commit()

    def get_messages_for_student(self, student_id):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute(
                'SELECT id, message, status, created_at FROM messages WHERE student_id = ? ORDER BY created_at DESC',
                (student_id,)
            )
            return cursor.fetchall()

    def get_unread_count(self, student_id):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute(
                'SELECT COUNT(*) FROM messages WHERE student_id = ? AND status = "unread"',
                (student_id,)
            )
            return cursor.fetchone()[0]

    def mark_message_read(self, message_id, student_id):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute(
                'UPDATE messages SET status = "read" WHERE id = ? AND student_id = ?',
                (message_id, student_id)
            )
            conn.commit()

    def mark_all_read(self, student_id):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute('UPDATE messages SET status = "read" WHERE student_id = ?', (student_id,))
            conn.commit()

    def delete_message(self, message_id, student_id):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute(
                'DELETE FROM messages WHERE id = ? AND student_id = ?',
                (message_id, student_id)
            )
            conn.commit()

    def get_students_by_department(self, department):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute(
                'SELECT * FROM users WHERE role = "student" AND class_semester LIKE ? ORDER BY student_id',
                (f'%{department}%',)
            )
            return cursor.fetchall()

    def student_exists(self, student_id):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT id FROM users WHERE student_id = ? AND role = "student"', (student_id,))
            return cursor.fetchone() is not None

    def get_student_notifications(self, student_id):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT id, message, status, created_at FROM messages WHERE student_id = ?', (student_id,))
            old_messages = [(row[0], row[1], row[2], row[3], 'old') for row in cursor.fetchall()]

            cursor.execute('SELECT id, message, is_read, created_at FROM student_notifications WHERE student_id = ?', (student_id,))
            new_messages = [
                (row[0], row[1], 'unread' if row[2] == 0 else 'read', row[3], 'new')
                for row in cursor.fetchall()
            ]

            all_messages = old_messages + new_messages
            all_messages.sort(key=lambda item: item[3], reverse=True)
            return all_messages

    def mark_all_student_notifications_read(self, student_id):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute('UPDATE student_notifications SET is_read = 1 WHERE student_id = ?', (student_id,))
            conn.commit()

    def get_combined_unread_notification_count(self, student_id):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT COUNT(*) FROM messages WHERE student_id = ? AND status = "unread"', (student_id,))
            old_count = cursor.fetchone()[0]
            cursor.execute('SELECT COUNT(*) FROM student_notifications WHERE student_id = ? AND is_read = 0', (student_id,))
            new_count = cursor.fetchone()[0]
            return old_count + new_count

    def create_book_request(self, student_id, book_id):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            
            # Check if request already exists
            cursor.execute('''
                SELECT id FROM book_requests
                WHERE student_id = ? AND book_id = ? AND status = 'pending'
            ''', (student_id, book_id))
            existing = cursor.fetchone()
            if existing:
                return False, "You have already requested this book!"
            
            cursor.execute('INSERT INTO book_requests (student_id, book_id) VALUES (?, ?)',
                           (student_id, book_id))
            conn.commit()
            return True, "Book request submitted successfully!"

    def get_student_book_requests(self, student_id):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, book_id, request_date, status
                FROM book_requests
                WHERE student_id = ?
                ORDER BY request_date DESC
            ''', (student_id,))
            rows = cursor.fetchall()

            requests = []
            for row in rows:
                book_title = 'Unknown'
                table_name = self.find_book_table(row[1])
                if table_name:
                    cursor.execute(f'SELECT title FROM {table_name} WHERE book_id = ?', (row[1],))
                    book_row = cursor.fetchone()
                    if book_row:
                        book_title = book_row[0]

                requests.append({
                    'id': row[0],
                    'book_id': row[1],
                    'book_title': book_title,
                    'request_date': row[2],
                    'status': row[3]
                })
            return requests

    def get_all_book_requests(self):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT br.id, br.student_id, br.book_id, br.request_date, br.status,
                       u.student_name, u.class_semester
                FROM book_requests br
                JOIN users u ON br.student_id = u.student_id AND u.role = 'student'
                ORDER BY CASE WHEN br.status = 'pending' THEN 0 ELSE 1 END, br.request_date DESC
            ''')
            rows = cursor.fetchall()

            requests = []
            for row in rows:
                book_title = 'Unknown'
                table_name = self.find_book_table(row[2])
                if table_name:
                    cursor.execute(f'SELECT title FROM {table_name} WHERE book_id = ?', (row[2],))
                    book_row = cursor.fetchone()
                    if book_row:
                        book_title = book_row[0]

                department = ''
                if row[6]:
                    department = row[6].split(' - ')[0].strip()

                requests.append({
                    'id': row[0],
                    'student_id': row[1],
                    'book_id': row[2],
                    'request_date': row[3],
                    'status': row[4],
                    'student_name': row[5],
                    'class_semester': row[6],
                    'department': department,
                    'book_title': book_title
                })
            return requests

    def get_book_request(self, request_id):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT id, student_id, book_id, request_date, status FROM book_requests WHERE id = ?', (request_id,))
            return cursor.fetchone()

    def update_book_request_status(self, request_id, status):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute('UPDATE book_requests SET status = ? WHERE id = ?', (status, request_id))
            conn.commit()
            return cursor.rowcount > 0

    def create_student_notification(self, student_id, message):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute('INSERT INTO student_notifications (student_id, message) VALUES (?, ?)',
                           (student_id, message))
            conn.commit()

    def get_pending_book_request_count(self):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT COUNT(*) FROM book_requests WHERE status = "pending"')
            return cursor.fetchone()[0]

    # ── Smart Book Recommendation methods ───────────────────────────────────

    # Department name → table suffix mapping (matches existing table names)
    DEPT_TABLE_MAP = {
        'bs computer science':  'computer_science',
        'bs cs':                'computer_science',
        'computer science':     'computer_science',
        'bs botany':            'botany',
        'botany':               'botany',
        'bs chemistry':         'chemistry',
        'chemistry':            'chemistry',
        'bs hpe':               'hpe',
        'hpe':                  'hpe',
        'bs urdu':              'urdu',
        'urdu':                 'urdu',
        'bs zoology':           'zoology',
        'zoology':              'zoology',
        'bs political science': 'political_science',
        'political science':    'political_science',
        'bs physics':           'physics',
        'physics':              'physics',
        'bs economics':         'economics',
        'economics':            'economics',
        'bs mathematics':       'computer_science',  # closest match
        'pre-medical':          'botany',            # biology/chemistry
        'pre-engineering':      'physics',
        'ics':                  'computer_science',
        'arts':                 'urdu',
    }

    def get_department_recommendations(self, class_semester):
        """Return up to 6 available books from the student's own department table."""
        # Extract department part: "BS Computer Science - Semester 3" → "BS Computer Science"
        dept_raw = class_semester.split(' - ')[0].strip().lower() if class_semester else ''
        table_suffix = self.DEPT_TABLE_MAP.get(dept_raw)

        if not table_suffix:
            return []

        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            try:
                cursor.execute(f'''
                    SELECT b.book_id, b.title, b.author, b.available,
                           ? as department,
                           COUNT(t.id) as borrow_count
                    FROM books_{table_suffix} b
                    LEFT JOIN transactions t ON t.book_id = b.book_id
                    WHERE b.available = 1
                    GROUP BY b.book_id
                    ORDER BY borrow_count DESC
                    LIMIT 6
                ''', (table_suffix.replace('_', ' ').title(),))
                rows = cursor.fetchall()
                return [{
                    'book_id':    r[0],
                    'title':      r[1],
                    'author':     r[2],
                    'available':  r[3],
                    'department': r[4],
                    'borrow_count': r[5]
                } for r in rows]
            except sqlite3.OperationalError:
                return []

    def get_popular_books(self):
        """Return up to 6 most-borrowed available books across all department tables."""
        departments = ['computer_science', 'botany', 'chemistry', 'hpe', 'urdu',
                       'zoology', 'political_science', 'physics', 'economics']
        all_books = []

        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            for dept in departments:
                try:
                    cursor.execute(f'''
                        SELECT b.book_id, b.title, b.author, b.available,
                               ? as department,
                               COUNT(t.id) as borrow_count
                        FROM books_{dept} b
                        LEFT JOIN transactions t ON t.book_id = b.book_id
                        GROUP BY b.book_id
                        ORDER BY borrow_count DESC
                        LIMIT 6
                    ''', (dept.replace('_', ' ').title(),))
                    rows = cursor.fetchall()
                    all_books.extend([{
                        'book_id':    r[0],
                        'title':      r[1],
                        'author':     r[2],
                        'available':  r[3],
                        'department': r[4],
                        'borrow_count': r[5]
                    } for r in rows])
                except sqlite3.OperationalError:
                    pass

        try:
            cursor.execute("SELECT b.book_id, b.title, b.author, b.available, 'General' as department, COUNT(t.id) as borrow_count FROM books b LEFT JOIN transactions t ON t.book_id = b.book_id GROUP BY b.book_id ORDER BY borrow_count DESC LIMIT 6")
            rows = cursor.fetchall()
            all_books.extend([{
                'book_id':    r[0],
                'title':      r[1],
                'author':     r[2],
                'available':  r[3],
                'department': r[4],
                'borrow_count': r[5]
            } for r in rows])
        except sqlite3.OperationalError:
            pass

        # Sort all collected books by borrow_count descending, return top 6
        all_books.sort(key=lambda x: x['borrow_count'], reverse=True)
        return all_books[:6]
    
    def get_dashboard_stats(self):
        with sqlite3.connect(self.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            
            total_books = 0
            available_books = 0
            issued_books = 0
            
            try:
                cursor.execute("SELECT COUNT(*) FROM books")
                total_books += cursor.fetchone()[0]
                cursor.execute("SELECT COUNT(*) FROM books WHERE available = 1")
                available_books += cursor.fetchone()[0]
                cursor.execute("SELECT COUNT(*) FROM books WHERE available = 0")
                issued_books += cursor.fetchone()[0]
            except sqlite3.OperationalError:
                pass

            for dept in DEPARTMENTS:
                try:
                    cursor.execute(f'SELECT COUNT(*) FROM books_{dept}')
                    total_books += cursor.fetchone()[0]
                    
                    cursor.execute(f'SELECT COUNT(*) FROM books_{dept} WHERE available = 1')
                    available_books += cursor.fetchone()[0]
                    
                    cursor.execute(f'SELECT COUNT(*) FROM books_{dept} WHERE available = 0')
                    issued_books += cursor.fetchone()[0]
                except sqlite3.OperationalError:
                    pass
            
            cursor.execute('SELECT COUNT(*) FROM users WHERE role = "student"')
            total_students = cursor.fetchone()[0]
            
            cursor.execute('SELECT SUM(CAST(fine AS INTEGER)) FROM transactions WHERE return_date IS NOT NULL AND fine > 0')
            total_fines = cursor.fetchone()[0] or 0

            from datetime import datetime
            overdue_count = 0
            today_str = datetime.now().strftime("%Y-%m-%d")
            
            for dept in DEPARTMENTS:
                try:
                    cursor.execute(f"SELECT COUNT(*) FROM books_{dept} WHERE available = 0 AND due_date IS NOT NULL AND due_date < ?", (today_str,))
                    overdue_count += cursor.fetchone()[0]
                except sqlite3.OperationalError:
                    pass
        
        return {
            'total_books': total_books,
            'available_books': available_books,
            'issued_books': issued_books,
            'total_students': total_students,
            'total_fines': int(total_fines),
            'overdue_books': overdue_count
        }

db = LibraryDB(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'library.db'))

@app.context_processor
def inject_notification_counts():
    pending_request_count = 0
    unread_count = 0

    if 'role' in session and session['role'] == 'admin':
        try:
            pending_request_count = db.get_pending_book_request_count()
        except Exception:
            pending_request_count = 0

    if 'role' in session and session['role'] == 'student' and session.get('student_id'):
        try:
            unread_count = db.get_combined_unread_notification_count(session['student_id'])
        except Exception:
            unread_count = 0

    return {
        'pending_request_count': pending_request_count,
        'unread_count': unread_count
    }

@app.route('/')
def index():
    return render_template('auth.html')

@app.route('/splash')
def splash():
    if 'username' not in session:
        return redirect(url_for('index'))
    return render_template('splash.html')

@app.route('/login', methods=['POST'])
def login():
    password = request.form['password']
    role = request.form['role']
    
    if role == 'student':
        username = request.form.get('student_identifier', '').strip()
    else:
        username = request.form.get('username', '').strip()
    
    success, user_role, student_id, reason = db.verify_user(username, password, role)
    
    if success and user_role == role:
        session['username'] = username
        session['role'] = user_role
        session['student_id'] = student_id
        
        return redirect(url_for('splash'))
    else:
        if role == 'student':
            if reason == 'no_password':
                flash('Your account exists but login credentials are not set yet. Please use Activate Account to set your password.', 'error')
            elif reason == 'wrong_password':
                flash('Invalid Student ID/Name or password.', 'error')
            else:
                flash('Student account not found.', 'error')
        else:
            flash('Invalid admin credentials.', 'error')
        return redirect(url_for('index'))

def _do_activate_account(student_id, username, password):
    """
    Shared logic: activate login credentials for an admin-approved student.
    Returns (ok: bool, flash_message: str, flash_category: str)
    """
    student_id = student_id.strip()
    username   = username.strip()

    # Must exist in users table (admin-created OR approved via membership request)
    existing_student = db.get_student_by_id(student_id)
    if not existing_student:
        # Check if they have an approved membership request that hasn't been
        # converted to a user yet (shouldn't happen — approval creates the user,
        # but guard just in case).
        with sqlite3.connect(db.db_name, timeout=10) as conn:
            row = conn.execute(
                "SELECT status FROM membership_requests WHERE student_id=?",
                (student_id,)
            ).fetchone()
        if row:
            if row[0] == 'pending':
                return False, ('Your membership application is still pending admin approval. '
                               'You will be able to activate your account once approved.'), 'info'
            elif row[0] == 'rejected':
                return False, ('Your membership application was rejected. '
                               'Please contact the library staff.'), 'error'
            else:
                return False, ('Your account was not found. Please contact the library staff.'), 'error'
        # Completely unknown student — guide them to self-registration
        return False, ('No approved membership found for this Student ID. '
                       'New students must apply via the membership registration form first.'), 'info'

    # Already has login credentials (password set) — account already activated
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        row = conn.execute(
            'SELECT password FROM users WHERE student_id=? AND role="student"',
            (student_id,)
        ).fetchone()
    if row and row[0]:
        return False, 'Account already activated for this Student ID. Please login instead.', 'error'

    # Check username not taken by another user
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        row = conn.execute('SELECT id FROM users WHERE username=?', (username,)).fetchone()
    if row:
        return False, f'Username "{username}" is already taken. Please choose another.', 'error'

    # Set credentials
    try:
        hashed = generate_password_hash(password)
        with sqlite3.connect(db.db_name, timeout=10) as conn:
            conn.execute(
                'UPDATE users SET username=?, password=? WHERE student_id=? AND role="student"',
                (username, hashed, student_id)
            )
            conn.commit()
        return True, 'Account activated successfully! You may now log in.', 'success'
    except Exception as e:
        return False, f'Error activating account: {e}', 'error'


@app.route('/activate-account', methods=['POST'])
def activate_account():
    """New primary route: admin-approved students set their username + password."""
    student_id = request.form.get('student_id', '').strip()
    username   = request.form.get('username', '').strip()
    password   = request.form.get('password', '')
    ok, msg, cat = _do_activate_account(student_id, username, password)
    flash(msg, cat)
    return redirect(url_for('index'))


@app.route('/register', methods=['POST'])
def register():
    """Legacy alias kept so any old bookmarks / links still work."""
    student_id = request.form.get('student_id', '').strip()
    username   = request.form.get('username', '').strip()
    password   = request.form.get('password', '')
    ok, msg, cat = _do_activate_account(student_id, username, password)
    flash(msg, cat)
    return redirect(url_for('index'))

# Admin Routes
@app.route('/admin/dashboard')
def admin_dashboard():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))
    
    stats = db.get_dashboard_stats()
    return render_template('admin/dashboard.html', stats=stats)

@app.route('/admin/books')
def admin_books():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))
    
    department = request.args.get('department', 'computer_science')
    search = request.args.get('search')
    
    if search:
        books = db.search_books_by_department(search, department)
    else:
        books = db.get_books_by_department(department)
    
    return render_template('admin/books.html', books=books, selected_department=department)

@app.route('/admin/students')
def admin_students():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))
    
    students = db.get_all_students()
    return render_template('admin/students.html', students=students)

@app.route('/admin/book-requests')
def admin_book_requests():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))

    requests = db.get_all_book_requests()
    pending_count = sum(1 for r in requests if r['status'] == 'pending')
    total_count = len(requests)
    return render_template('admin/book_requests.html',
                           requests=requests,
                           pending_count=pending_count,
                           total_count=total_count)

@app.route('/admin/request-action/<int:request_id>', methods=['POST'])
def admin_request_action(request_id):
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))

    action = request.form.get('action')
    if action not in ('approve', 'reject'):
        return redirect(url_for('admin_book_requests'))

    request_row = db.get_book_request(request_id)
    if not request_row:
        flash('Request not found.', 'error')
        return redirect(url_for('admin_book_requests'))

    status_text = 'approved' if action == 'approve' else 'rejected'
    success = db.update_book_request_status(request_id, status_text)
    if not success:
        flash('Failed to update request.', 'error')
        return redirect(url_for('admin_book_requests'))

    if action == 'approve':
        # Issue the book - same logic as manual issue
        book_id = request_row[2]
        student_id = request_row[1]

        # Check for duplicate using status = 'issued' (matches issue_book() logic)
        with sqlite3.connect(db.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute(
                'SELECT id FROM transactions WHERE student_id = ? AND book_id = ? AND status = "issued"',
                (student_id, book_id)
            )
            already_issued = cursor.fetchone()

        if already_issued:
            flash('Book is already issued to this student.', 'warning')
        else:
            issue_success, issue_message = db.issue_book(book_id, student_id)
            if issue_success:
                flash(f'Book issued successfully to student {student_id}.', 'info')
            else:
                flash(f'Request approved but book issue failed: {issue_message} '
                      f'(student_id={student_id}, book_id={book_id})', 'warning')

    book_title = 'Unknown'
    table_name = db.find_book_table(request_row[2])
    if table_name:
        with sqlite3.connect(db.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute(f'SELECT title FROM {table_name} WHERE book_id = ?', (request_row[2],))
            book_row = cursor.fetchone()
            if book_row:
                book_title = book_row[0]

    message = f"Your request for '{book_title}' has been {status_text}."
    db.create_student_notification(request_row[1], message)

    flash(f'Request has been {status_text}.', 'success')
    return redirect(url_for('admin_book_requests'))

@app.route('/admin/fines')
def admin_fines():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))

    transactions = db.get_all_transactions()
    fines = [t for t in transactions if int(t[9] or 0) > 0]
    total_fines = sum(int(t[9] or 0) for t in fines)
    return render_template('admin/fines.html', fines=fines, total_fines=total_fines)

@app.route('/admin/profile')
def admin_profile():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))
    
    return render_template('admin/profile.html')

@app.route('/admin/reports')
def admin_reports():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))
    
    return render_template('admin/reports.html')

@app.route('/admin/issue_return')
def admin_issue_return():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))
    
    return render_template('admin/issue_return.html')

@app.route('/admin/add_student')
def admin_add_student():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))
    return render_template('admin/add_student.html')

@app.route('/admin/notifications')
def admin_notifications():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))
    return render_template('admin/notifications.html')

# Student Routes
@app.route('/student/dashboard')
def student_dashboard():
    if 'username' not in session or session['role'] != 'student':
        return redirect(url_for('index'))
    
    books = db.get_available_books()
    history = db.get_student_history(session['student_id'])
    
    # Calculate total fine for this student only
    total_fine = 0
    for transaction in history:
        if len(transaction) > 9 and transaction[9]:  # Check if fine exists
            try:
                fine_value = int(transaction[9]) if transaction[9] else 0
                total_fine += fine_value
            except (ValueError, TypeError):
                pass  # Skip invalid fine values

    # Get currently issued books for this student
    currently_issued = []
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT book_id, issue_date, due_date FROM transactions WHERE student_id = ? AND status = ?', (session['student_id'], 'issued'))
        issued_transactions = cursor.fetchall()
        
        for transaction in issued_transactions:
            book_id = transaction[0]
            table_name = db.find_book_table(book_id)
            if table_name:
                cursor.execute(f'SELECT title, author FROM {table_name} WHERE book_id = ?', (book_id,))
                book_result = cursor.fetchone()
                if book_result:
                    currently_issued.append({
                        'book_id': book_id,
                        'title': book_result[0],
                        'author': book_result[1],
                        'issue_date': transaction[1],
                        'due_date': transaction[2]
                    })

    # Smart recommendations — use student's class_semester to find department
    student = db.get_student_by_id(session['student_id'])
    class_semester = student[7] if student and len(student) > 7 else ''
    recommended_books = db.get_department_recommendations(class_semester)
    popular_books     = db.get_popular_books()
    student_requests  = db.get_student_book_requests(session['student_id'])
    
    return render_template('student/dashboard.html',
                           books=books,
                           history=history,
                           total_fine=total_fine,
                           currently_issued=currently_issued,
                           recommended_books=recommended_books,
                           popular_books=popular_books,
                           student_requests=student_requests,
                           student_department=class_semester.split(' - ')[0].strip() if class_semester else '')

@app.route('/student/books')
def student_books():
    if 'username' not in session or session['role'] != 'student':
        return redirect(url_for('index'))
    
    books = db.get_available_books()
    student_requests = db.get_student_book_requests(session['student_id'])
    request_status = {req['book_id']: req['status'] for req in student_requests}
    
    # Get books currently issued to this student
    currently_issued = set()
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT book_id FROM transactions WHERE student_id = ? AND status = ?',
                       (session['student_id'], 'issued'))
        for row in cursor.fetchall():
            currently_issued.add(row[0])
    
    return render_template('student/books.html', books=books, request_status=request_status,
                           currently_issued=currently_issued)

@app.route('/student/request-book', methods=['POST'])
def student_request_book():
    if 'username' not in session or session['role'] != 'student':
        return redirect(url_for('index'))

    book_id = request.form.get('book_id', '').strip()
    if not book_id:
        flash('Invalid book selection.', 'error')
        return redirect(url_for('student_books'))

    success, message = db.create_book_request(session['student_id'], book_id)
    flash(message, 'success' if success else 'error')
    return redirect(url_for('student_books'))


@app.route('/student/return-book', methods=['POST'])
def student_return_book():
    if 'username' not in session or session['role'] != 'student':
        return redirect(url_for('index'))

    book_id = request.form.get('book_id', '').strip()
    if not book_id:
        flash('Invalid book selection.', 'error')
        return redirect(url_for('student_dashboard'))

    # Verify this book is currently issued to this student
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT id FROM transactions WHERE book_id = ? AND student_id = ? AND status = ?',
                       (book_id, session['student_id'], 'issued'))
        txn = cursor.fetchone()

    if not txn:
        flash('This book is not currently issued to you.', 'error')
        return redirect(url_for('student_dashboard'))

    success, message = db.return_book(book_id)
    flash(message, 'success' if success else 'error')
    return redirect(url_for('student_dashboard'))

@app.route('/student/history')
def student_history():
    if 'username' not in session or session['role'] != 'student':
        return redirect(url_for('index'))
    
    history = db.get_student_history(session['student_id'])
    return render_template('student/history.html', history=history)

@app.route('/student/my-requests')
def student_my_requests():
    if 'username' not in session or session['role'] != 'student':
        return redirect(url_for('index'))

    requests = db.get_student_book_requests(session['student_id'])
    return render_template('student/my_requests.html', requests=requests)

@app.route('/student/profile')
def student_profile():
    if 'username' not in session or session['role'] != 'student':
        return redirect(url_for('index'))
    return render_template('student/profile.html')

@app.route('/student/notifications')
def student_notifications():
    if 'username' not in session or session['role'] != 'student':
        return redirect(url_for('index'))
    student_id = session['student_id']
    page = request.args.get('page', 1, type=int)
    filter_status = request.args.get('filter', 'all')
    search = request.args.get('search', '').strip()
    per_page = 10

    all_msgs = db.get_student_notifications(student_id)
    db.mark_all_student_notifications_read(student_id)

    if filter_status == 'unread':
        all_msgs = [m for m in all_msgs if m[2] == 'unread']
    elif filter_status == 'read':
        all_msgs = [m for m in all_msgs if m[2] == 'read']
    if search:
        all_msgs = [m for m in all_msgs if search.lower() in m[1].lower()]

    total = len(all_msgs)
    total_pages = max(1, (total + per_page - 1) // per_page)
    page = max(1, min(page, total_pages))
    messages = all_msgs[(page - 1) * per_page: page * per_page]
    unread_count = db.get_combined_unread_notification_count(student_id)

    return render_template('student/notifications.html',
                           messages=messages,
                           page=page,
                           total_pages=total_pages,
                           filter_status=filter_status,
                           search=search,
                           unread_count=unread_count)

# ── Notification API Routes ─────────────────────────────────────────────────

@app.route('/api/send_notification', methods=['POST'])
def send_notification():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    student_id = request.form.get('student_id', '').strip()
    message = request.form.get('message', '').strip()
    if not student_id:
        return jsonify({'success': False, 'message': 'Please select a student.'})
    if not message:
        return jsonify({'success': False, 'message': 'Message cannot be empty.'})
    if not db.get_student_by_id(student_id):
        return jsonify({'success': False, 'message': 'Student not found.'})
    db.send_message(student_id, message)
    return jsonify({'success': True, 'message': 'Message sent successfully.'})

@app.route('/api/get_all_students_list')
def get_all_students_list():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    students = db.get_all_students()
    result = []
    for s in students:
        if not s[4]:
            continue
        cs = s[7] or ''          # e.g. "BS Computer Science - Semester 3"
        # Split on " - " to separate department from semester
        if ' - ' in cs:
            dept, sem = cs.split(' - ', 1)
        else:
            dept, sem = cs, ''
        result.append({
            'student_id':    s[4],
            'student_name':  s[6] or s[4],
            'class_semester': cs,
            'department':    dept.strip(),
            'semester':      sem.strip()
        })
    return jsonify({'success': True, 'students': result})

@app.route('/api/mark_message_read', methods=['POST'])
def mark_message_read():
    if 'username' not in session or session['role'] != 'student':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    message_id = request.form.get('message_id')
    db.mark_message_read(message_id, session['student_id'])
    return jsonify({'success': True})

@app.route('/api/mark_all_read', methods=['POST'])
def mark_all_read():
    if 'username' not in session or session['role'] != 'student':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    db.mark_all_read(session['student_id'])
    return jsonify({'success': True})

@app.route('/api/delete_message', methods=['POST'])
def delete_message():
    if 'username' not in session or session['role'] != 'student':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    message_id = request.form.get('message_id')
    db.delete_message(message_id, session['student_id'])
    return jsonify({'success': True})

@app.route('/api/unread_count')
def unread_count():
    if 'username' not in session or session['role'] != 'student':
        return jsonify({'count': 0})
    return jsonify({'count': db.get_unread_count(session['student_id'])})

@app.route('/api/get_students_by_department')
def get_students_by_department():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    department = request.args.get('department', '')
    students = db.get_students_by_department(department)
    return jsonify({'success': True, 'students': [{
        'student_id': s[4], 'student_name': s[6] or '',
        'class_semester': s[7] or '', 'mobile_number': s[9] if len(s) > 9 else ''
    } for s in students]})

# API Routes
@app.route('/api/add_book', methods=['POST'])
def add_book():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})

    book_id    = request.form['book_id']
    title      = request.form['title']
    author     = request.form['author']
    department = request.form['department']

    # Optional metadata fields
    isbn           = request.form.get('isbn', '').strip() or None
    publisher      = request.form.get('publisher', '').strip() or None
    year_published = request.form.get('year_published', '').strip() or None
    edition        = request.form.get('edition', '').strip() or None
    try:
        total_copies = int(request.form.get('total_copies', 1) or 1)
        if total_copies < 1 or total_copies > 100:
            total_copies = 1
    except (ValueError, TypeError):
        total_copies = 1

    # Optional cover image upload
    cover_image = None
    cover_file  = request.files.get('cover_image')
    if cover_file and cover_file.filename:
        ext = cover_file.filename.rsplit('.', 1)[-1].lower()
        if ext in ALLOWED_COVER_EXTENSIONS:
            filename    = secure_filename(f"{book_id}_cover.{ext}")
            cover_file.save(os.path.join(app.config['BOOK_COVERS_FOLDER'], filename))
            cover_image = filename

    result = db.add_book(
        book_id, title, author, department,
        isbn=isbn, publisher=publisher,
        year_published=year_published, edition=edition,
        total_copies=total_copies, cover_image=cover_image
    )

    # Duplicate detected — return special payload for frontend dialog
    if len(result) == 3 and result[1] == 'DUPLICATE':
        current_copies = result[2]
        return jsonify({
            'success':        False,
            'duplicate':      True,
            'message':        f'This book already exists with '
                              f'{current_copies} copy/copies. '
                              f'Do you want to add more copies?',
            'current_copies': current_copies,
            'book_id':        book_id
        })

    return jsonify({'success': result[0], 'message': result[1]})


@app.route('/api/increase_copies', methods=['POST'])
def increase_copies():
    if 'username' not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})

    book_id    = request.form.get('book_id', '').strip()
    try:
        add_copies = int(request.form.get('add_copies', 1) or 1)
        if add_copies < 1 or add_copies > 50:
            add_copies = 1
    except (ValueError, TypeError):
        add_copies = 1

    success, message = db.increase_book_copies(book_id, add_copies)
    return jsonify({'success': success, 'message': message})

@app.route('/api/update_book', methods=['POST'])
def update_book():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    book_id = request.form['book_id']
    title = request.form['title']
    author = request.form['author']
    
    success = db.update_book(book_id, title, author)
    message = 'Book updated successfully!' if success else 'Book not found!'
    return jsonify({'success': success, 'message': message})

@app.route('/api/delete_book', methods=['POST'])
def delete_book():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    book_id = request.form['book_id']
    success = db.delete_book(book_id)
    message = 'Book deleted successfully!' if success else 'Book not found!'
    return jsonify({'success': success, 'message': message})

@app.route('/api/issue_book', methods=['POST'])
def issue_book():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    book_id = request.form['book_id']
    student_id = request.form['student_id'].strip()
    student_name = request.form['student_name']
    student_class = request.form['student_class']
    semester_year = request.form['semester_year']
    mobile_number = request.form.get('mobile_number', '').strip()
    days = int(request.form.get('days', 14))
    
    existing_student = db.get_student_by_id(student_id)
    if not existing_student:
        return jsonify({'success': False, 'message': 'Entered student information does not match existing record.'})
    
    # Update mobile number if provided
    if mobile_number:
        try:
            with sqlite3.connect(db.db_name, timeout=10) as conn:
                cursor = conn.cursor()
                cursor.execute('UPDATE users SET mobile_number = ? WHERE student_id = ? AND role = "student"',
                             (mobile_number, student_id))
                conn.commit()
        except Exception:
            pass  # Continue even if mobile number update fails
    
    success, message = db.issue_book(book_id, student_id, days)
    
    # Get transaction_id for receipt generation
    transaction_id = None
    if success:
        try:
            with sqlite3.connect(db.db_name, timeout=10) as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT id FROM transactions WHERE book_id = ? AND student_id = ? AND status = "issued" ORDER BY id DESC LIMIT 1', (book_id, student_id))
                row = cursor.fetchone()
                if row:
                    transaction_id = row[0]
        except Exception:
            pass
    
    return jsonify({'success': success, 'message': message, 'transaction_id': transaction_id})

@app.route('/api/return_book', methods=['POST'])
def return_book():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    book_id = request.form['book_id']
    success, message = db.return_book(book_id)
    
    if success:
        table_name = db.find_book_table(book_id)
        book_title = 'Unknown'
        if table_name:
            with sqlite3.connect(db.db_name) as conn:
                cursor = conn.cursor()
                cursor.execute(f'SELECT title FROM {table_name} WHERE book_id = ?', (book_id,))
                row = cursor.fetchone()
                if row:
                    book_title = row[0]
        
        with sqlite3.connect(db.db_name) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT student_id FROM transactions WHERE book_id = ? ORDER BY id DESC LIMIT 1", (book_id,))
            t = cursor.fetchone()
            if t:
                student_id = t[0]
                fine_amount = 0
                try:
                    fine_amount = int(message.split('Fine: ')[1].split(' PKR')[0])
                except:
                    fine_amount = 0
                
                if fine_amount > 0:
                    notif_msg = f"Your book '{book_title}' has been returned. Fine charged: PKR {fine_amount}. Please clear your fine."
                else:
                    notif_msg = f"Your book '{book_title}' has been returned successfully. No fine charged."
                
                db.create_student_notification(student_id, notif_msg)

    # Get transaction_id for receipt generation
    receipt_transaction_id = None
    if success:
        try:
            with sqlite3.connect(db.db_name, timeout=10) as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT id FROM transactions WHERE book_id = ? AND status = "returned" ORDER BY id DESC LIMIT 1', (book_id,))
                row = cursor.fetchone()
                if row:
                    receipt_transaction_id = row[0]
        except Exception:
            pass
    
    return jsonify({'success': success, 'message': message, 'transaction_id': receipt_transaction_id})

@app.route('/api/borrow_book', methods=['POST'])
def borrow_book():
    # Students cannot borrow books directly - admin only
    return jsonify({'success': False, 'message': 'Students cannot borrow books directly. Please contact the library admin.'})

@app.route('/api/add_student', methods=['POST'])
def add_student():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    if 'student_image' not in request.files:
        return jsonify({'success': False, 'message': 'Student image is required!'})
    
    file = request.files['student_image']
    if file.filename == '':
        return jsonify({'success': False, 'message': 'Student image is required!'})
    
    if not allowed_file(file.filename):
        return jsonify({'success': False, 'message': 'Only PNG, JPG, and JPEG files are allowed!'})
    
    student_id = request.form.get('student_id', '').strip()
    student_name = request.form.get('student_name', '').strip()
    student_class = request.form.get('student_class', '').strip()
    semester_year = request.form.get('semester_year', '').strip()
    mobile_number = request.form.get('mobile_number', '').strip()
    password = request.form.get('password', '').strip()
    
    if not student_id:
        return jsonify({'success': False, 'message': 'Roll number is required!'})
    
    if not student_name:
        return jsonify({'success': False, 'message': 'Student name is required!'})
    
    if not student_class:
        return jsonify({'success': False, 'message': 'Student class is required!'})
    
    # Check if student ID exists in the same department only
    if db.student_exists_in_department(student_id, student_class):
        return jsonify({'success': False, 'message': f'Student ID already exists in {student_class} department'})
    
    class_semester = f"{student_class} - {semester_year}" if student_class and semester_year else None
    
    filename = secure_filename(f"{student_id}_{file.filename}")
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    
    try:
        file.save(file_path)
    except Exception as e:
        return jsonify({'success': False, 'message': 'Failed to save image file!'})
    
    # Create user with optional password
    try:
        with sqlite3.connect(db.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            username_val = student_id if password else None
            hashed_password = generate_password_hash(password) if password else None
            cursor.execute('INSERT INTO users (username, password, role, student_id, student_name, class_semester, student_image, mobile_number) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                         (username_val, hashed_password, 'student', student_id, student_name, class_semester, filename, mobile_number))
            conn.commit()
        success = True
    except Exception:
        success = False
    
    if success:
        return jsonify({'success': True, 'message': f'Student added successfully in {student_class}'})
    else:
        try:
            os.remove(file_path)
        except:
            pass
        return jsonify({'success': False, 'message': 'Failed to add student!'})

@app.route('/api/search_books')
def search_books():
    keyword = request.args.get('keyword', '')
    books = db.search_books(keyword)
    return jsonify([{
        'book_id': book[0],
        'title': book[1],
        'author': book[2],
        'available': book[3],
        'issued_to': book[4],
        'issue_date': book[5],
        'due_date': book[6],
        'department': book[8] if len(book) > 8 else None
    } for book in books])

@app.route('/api/get_issued_books')
def get_issued_books():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    departments = ['computer_science', 'botany', 'chemistry', 'hpe', 'urdu', 'zoology', 'political_science', 'physics', 'economics']
    issued_books = []
    
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        cursor = conn.cursor()
        
        for dept in departments:
            try:
                cursor.execute(f'''
                    SELECT b.book_id, b.title, b.author, b.issued_to, b.issue_date, b.due_date,
                           u.student_name, u.class_semester, u.mobile_number
                    FROM books_{dept} b
                    JOIN users u ON b.issued_to = u.student_id
                    WHERE b.available = 0 AND b.issued_to IS NOT NULL
                    ORDER BY b.due_date
                ''')
                books = cursor.fetchall()
                for book in books:
                    issued_books.append({
                        'book_id': book[0],
                        'title': book[1],
                        'author': book[2],
                        'student_id': book[3],
                        'issue_date': book[4],
                        'due_date': book[5],
                        'student_name': book[6],
                        'class_semester': book[7],
                        'mobile_number': book[8],
                        'department': dept.replace('_', ' ').title()
                    })
            except sqlite3.OperationalError:
                pass
    
    return jsonify({'success': True, 'issued_books': issued_books})

@app.route('/api/get_student', methods=['GET'])
def get_student():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    student_id = request.args.get('student_id')
    student = db.get_student_by_id(student_id)
    
    if student:
        # Get student's total unpaid fines
        with sqlite3.connect(db.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT SUM(CAST(fine AS INTEGER)) FROM transactions WHERE student_id = ? AND return_date IS NOT NULL AND fine > 0', (student_id,))
            total_fine = cursor.fetchone()[0] or 0
        
        return jsonify({
            'success': True,
            'student': {
                'student_id': student[4],
                'student_name': student[6],
                'class_semester': student[7],
                'books_borrowed': student[5],
                'student_image': student[8] if len(student) > 8 else None,
                'mobile_number': student[9] if len(student) > 9 else None,
                'total_fine': int(total_fine)
            }
        })
    else:
        return jsonify({'success': False, 'message': 'Student not found'})

@app.route('/api/update_student', methods=['POST'])
def update_student():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    student_id = request.form['student_id']
    student_name = request.form['student_name']
    class_semester = request.form['class_semester']
    
    success = db.update_student(student_id, student_name, class_semester)
    message = 'Student updated successfully!' if success else 'Student not found!'
    return jsonify({'success': success, 'message': message})

@app.route('/api/delete_student', methods=['POST'])
def delete_student():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    student_id = request.form['student_id']
    success = db.delete_student(student_id)
    message = 'Student deleted successfully!' if success else 'Student not found!'
    return jsonify({'success': success, 'message': message})


@app.route('/api/set_student_password', methods=['POST'])
def set_student_password():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    student_id = request.form.get('student_id', '').strip()
    password = request.form.get('password', '')
    
    if not student_id or not password:
        return jsonify({'success': False, 'message': 'Student ID and password are required.'})
    
    if len(password) < 4:
        return jsonify({'success': False, 'message': 'Password must be at least 4 characters.'})
    
    success = db.set_student_password(student_id, password)
    if success:
        _log(session['username'], 'Password Set', f'Student ID: {student_id}')
        return jsonify({'success': True, 'message': 'Password updated successfully!'})
    return jsonify({'success': False, 'message': 'Student not found.'})

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# Reports API Routes
@app.route('/api/reports/analytics')
def reports_analytics():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        cursor = conn.cursor()
        
        # Students by Class
        cursor.execute('SELECT class_semester, COUNT(*) FROM users WHERE role = "student" AND class_semester IS NOT NULL GROUP BY class_semester')
        students_by_class = cursor.fetchall()
        
        # Books Status
        total_books = 0
        issued_books = 0
        
        try:
            cursor.execute('SELECT COUNT(*) FROM books')
            total_books += cursor.fetchone()[0]
            cursor.execute('SELECT COUNT(*) FROM books WHERE available = 0')
            issued_books += cursor.fetchone()[0]
        except sqlite3.OperationalError:
            pass

        for dept in DEPARTMENTS:
            try:
                cursor.execute(f'SELECT COUNT(*) FROM books_{dept}')
                total_books += cursor.fetchone()[0]
                cursor.execute(f'SELECT COUNT(*) FROM books_{dept} WHERE available = 0')
                issued_books += cursor.fetchone()[0]
            except sqlite3.OperationalError:
                pass
        
        available_books = total_books - issued_books
        
        # Fine Collection Trend (by month)
        cursor.execute('''
            SELECT strftime('%Y-%m', return_date) as month, SUM(CAST(fine AS INTEGER)) as total_fine
            FROM transactions 
            WHERE return_date IS NOT NULL AND fine > 0
            GROUP BY strftime('%Y-%m', return_date)
            ORDER BY month
        ''')
        fine_trend = cursor.fetchall()
    
    return jsonify({
        'success': True,
        'data': {
            'students_by_class': students_by_class,
            'books_status': [['Available', available_books], ['Issued', issued_books]],
            'fine_trend': fine_trend
        }
    })

@app.route('/api/reports/import_students', methods=['POST'])
def import_students():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    if 'file' not in request.files:
        return jsonify({'success': False, 'message': 'No file uploaded'})
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'success': False, 'message': 'No file selected'})
    
    try:
        # Read CSV/Excel file
        if file.filename.endswith('.csv'):
            df = pd.read_csv(file)
        else:
            df = pd.read_excel(file)
        
        success_count = 0
        error_count = 0
        
        for _, row in df.iterrows():
            try:
                student_id = str(row['student_id'])
                student_name = str(row['student_name'])
                
                if db.create_user(student_id, None, 'student', student_id, student_name):
                    success_count += 1
                else:
                    error_count += 1
            except Exception:
                error_count += 1
        
        return jsonify({
            'success': True,
            'message': f'Import completed: {success_count} students added, {error_count} errors'
        })
    
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error processing file: {str(e)}'})

@app.route('/api/reports/import_books', methods=['POST'])
def import_books():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    if 'file' not in request.files:
        return jsonify({'success': False, 'message': 'No file uploaded'})
    
    file = request.files['file']
    department = request.form.get('department', 'computer_science')
    
    if file.filename == '':
        return jsonify({'success': False, 'message': 'No file selected'})
    
    try:
        # Read CSV/Excel file
        if file.filename.endswith('.csv'):
            df = pd.read_csv(file)
        else:
            df = pd.read_excel(file)
        
        success_count = 0
        error_count = 0
        
        for _, row in df.iterrows():
            try:
                book_id = str(row['book_id'])
                title = str(row['title'])
                author = str(row['author'])
                
                success, _ = db.add_book(book_id, title, author, department)
                if success:
                    success_count += 1
                else:
                    error_count += 1
            except Exception:
                error_count += 1
        
        return jsonify({
            'success': True,
            'message': f'Import completed: {success_count} books added, {error_count} errors'
        })
    
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error processing file: {str(e)}'})

@app.route('/api/reports/export_students')
def export_students():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    format_type = request.args.get('format', 'excel')
    students = db.get_all_students()
    
    if format_type == 'pdf':
        # Generate PDF
        buffer = io.BytesIO()
        p = canvas.Canvas(buffer, pagesize=letter)
        
        p.drawString(100, 750, "Student List Report")
        y = 700
        
        for student in students:
            if y < 100:
                p.showPage()
                y = 750
            
            text = f"ID: {student[4]}, Name: {student[6] or 'N/A'}, Class: {student[7] or 'N/A'}"
            p.drawString(100, y, text)
            y -= 20
        
        p.save()
        buffer.seek(0)
        
        return send_file(buffer, as_attachment=True, download_name='students.pdf', mimetype='application/pdf')
    
    else:
        # Generate Excel
        df = pd.DataFrame([
            {
                'student_id': s[4],
                'student_name': s[6] or '',
                'class_semester': s[7] or '',
                'books_borrowed': s[5] or 0
            } for s in students
        ])
        
        buffer = io.BytesIO()
        df.to_excel(buffer, index=False)
        buffer.seek(0)
        
        return send_file(buffer, as_attachment=True, download_name='students.xlsx', mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@app.route('/api/reports/export_issued_books')
def export_issued_books():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    format_type = request.args.get('format', 'excel')
    transactions = [t for t in db.get_all_transactions() if t[10] == 'issued']
    
    if format_type == 'pdf':
        # Generate PDF
        buffer = io.BytesIO()
        p = canvas.Canvas(buffer, pagesize=letter)
        
        p.drawString(100, 750, "Issued Books Report")
        y = 700
        
        for transaction in transactions:
            if y < 100:
                p.showPage()
                y = 750
            
            text = f"Book: {transaction[1]}, Student: {transaction[2]}, Issue Date: {transaction[6]}"
            p.drawString(100, y, text)
            y -= 20
        
        p.save()
        buffer.seek(0)
        
        return send_file(buffer, as_attachment=True, download_name='issued_books.pdf', mimetype='application/pdf')
    
    else:
        # Generate Excel
        df = pd.DataFrame([
            {
                'book_id': t[1],
                'student_id': t[2],
                'student_name': t[3] or '',
                'issue_date': t[6],
                'due_date': t[7]
            } for t in transactions
        ])
        
        buffer = io.BytesIO()
        df.to_excel(buffer, index=False)
        buffer.seek(0)
        
        return send_file(buffer, as_attachment=True, download_name='issued_books.xlsx', mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@app.route('/api/reports/export_fines')
def export_fines():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    format_type = request.args.get('format', 'excel')
    transactions = db.get_all_transactions()
    fines = [t for t in transactions if int(t[9] or 0) > 0]
    
    if format_type == 'pdf':
        # Generate PDF
        buffer = io.BytesIO()
        p = canvas.Canvas(buffer, pagesize=letter)
        
        p.drawString(100, 750, "Fine Report")
        y = 700
        
        for fine in fines:
            if y < 100:
                p.showPage()
                y = 750
            
            text = f"Student: {fine[2]}, Book: {fine[1]}, Fine: {fine[9]} PKR"
            p.drawString(100, y, text)
            y -= 20
        
        p.save()
        buffer.seek(0)
        
        return send_file(buffer, as_attachment=True, download_name='fines.pdf', mimetype='application/pdf')
    
    else:
        # Generate Excel
        df = pd.DataFrame([
            {
                'student_id': f[2],
                'student_name': f[3] or '',
                'book_id': f[1],
                'fine_amount': int(f[9] or 0),
                'return_date': f[8]
            } for f in fines
        ])
        
        buffer = io.BytesIO()
        df.to_excel(buffer, index=False)
        buffer.seek(0)
        
        return send_file(buffer, as_attachment=True, download_name='fines.xlsx', mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

def _collect_monthly_report_data():
    """Gather all data needed for the monthly PDF report from existing tables."""
    now = datetime.now()
    month_str = now.strftime('%Y-%m')

    with sqlite3.connect(db.db_name, timeout=10) as conn:
        cursor = conn.cursor()

        # ── Summary stats ──────────────────────────────────────────────────
        cursor.execute('SELECT COUNT(*) FROM users WHERE role = "student"')
        total_students = cursor.fetchone()[0]

        total_books = available_books = issued_books = 0
        dept_book_counts = {}

        try:
            cursor.execute('SELECT COUNT(*) FROM books')
            t = cursor.fetchone()[0]
            cursor.execute('SELECT COUNT(*) FROM books WHERE available = 1')
            a = cursor.fetchone()[0]
            cursor.execute('SELECT COUNT(*) FROM books WHERE available = 0')
            i = cursor.fetchone()[0]
            total_books += t
            available_books += a
            issued_books += i
            dept_book_counts['General'] = {'total': t, 'available': a, 'issued': i}
        except sqlite3.OperationalError:
            pass

        for dept in DEPARTMENTS:
            try:
                cursor.execute(f'SELECT COUNT(*) FROM books_{dept}')
                t = cursor.fetchone()[0]
                cursor.execute(f'SELECT COUNT(*) FROM books_{dept} WHERE available = 1')
                a = cursor.fetchone()[0]
                cursor.execute(f'SELECT COUNT(*) FROM books_{dept} WHERE available = 0')
                i = cursor.fetchone()[0]
                total_books += t
                available_books += a
                issued_books += i
                dept_book_counts[dept.replace('_', ' ').title()] = {'total': t, 'available': a, 'issued': i}
            except sqlite3.OperationalError:
                pass

        cursor.execute('SELECT COUNT(*) FROM transactions WHERE status = "returned"')
        total_returned = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM transactions WHERE status = "issued"')
        pending_returns = cursor.fetchone()[0]

        cursor.execute('SELECT COALESCE(SUM(CAST(fine AS INTEGER)), 0) FROM transactions WHERE fine > 0 AND return_date IS NOT NULL')
        total_fines = cursor.fetchone()[0]

        # ── Monthly activity ───────────────────────────────────────────────
        cursor.execute(
            'SELECT COUNT(*) FROM transactions WHERE strftime(\'%Y-%m\', issue_date) = ?', (month_str,))
        monthly_issued = cursor.fetchone()[0]

        cursor.execute(
            'SELECT COUNT(*) FROM transactions WHERE strftime(\'%Y-%m\', return_date) = ?', (month_str,))
        monthly_returned = cursor.fetchone()[0]

        cursor.execute(
            'SELECT COALESCE(SUM(CAST(fine AS INTEGER)), 0) FROM transactions '
            'WHERE strftime(\'%Y-%m\', return_date) = ? AND fine > 0', (month_str,))
        monthly_fines = cursor.fetchone()[0]

        # ── Department student counts ──────────────────────────────────────
        cursor.execute(
            'SELECT class_semester, COUNT(*) as cnt FROM users '
            'WHERE role = "student" AND class_semester IS NOT NULL '
            'GROUP BY class_semester ORDER BY cnt DESC')
        students_by_class = cursor.fetchall()

        # Aggregate by department (strip semester part)
        dept_student_counts = {}
        for row in students_by_class:
            dept = row[0].split(' - ')[0].strip() if row[0] else 'Unknown'
            dept_student_counts[dept] = dept_student_counts.get(dept, 0) + row[1]
        dept_student_sorted = sorted(dept_student_counts.items(), key=lambda x: x[1], reverse=True)

        most_active_dept = dept_student_sorted[0][0] if dept_student_sorted else 'N/A'

        # ── Most borrowed books ────────────────────────────────────────────
        cursor.execute(
            'SELECT book_id, COUNT(*) as cnt FROM transactions '
            'GROUP BY book_id ORDER BY cnt DESC LIMIT 8')
        top_book_ids = cursor.fetchall()

        top_books = []
        for book_id, cnt in top_book_ids:
            title = author = 'Unknown'
            for dept in DEPARTMENTS:
                try:
                    cursor.execute(f'SELECT title, author FROM books_{dept} WHERE book_id = ?', (book_id,))
                    row = cursor.fetchone()
                    if row:
                        title, author = row
                        break
                except sqlite3.OperationalError:
                    pass
            top_books.append((book_id, title, author, cnt))

    return {
        'now': now,
        'month_label': now.strftime('%B %Y'),
        'total_students': total_students,
        'total_books': total_books,
        'available_books': available_books,
        'issued_books': issued_books,
        'total_returned': total_returned,
        'pending_returns': pending_returns,
        'total_fines': total_fines,
        'monthly_issued': monthly_issued,
        'monthly_returned': monthly_returned,
        'monthly_fines': monthly_fines,
        'dept_student_sorted': dept_student_sorted,
        'most_active_dept': most_active_dept,
        'dept_book_counts': dept_book_counts,
        'top_books': top_books,
    }


@app.route('/api/reports/monthly_pdf')
def monthly_pdf_report():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})

    d = _collect_monthly_report_data()
    buf = io.BytesIO()

    doc = SimpleDocTemplate(
        buf, pagesize=letter,
        leftMargin=0.75 * inch, rightMargin=0.75 * inch,
        topMargin=0.75 * inch, bottomMargin=0.75 * inch
    )

    base_styles = getSampleStyleSheet()
    accent = colors.HexColor('#1e3a8a')
    light_bg = colors.HexColor('#f0f4ff')
    mid_bg = colors.HexColor('#dbeafe')
    dark_row = colors.HexColor('#1e3a8a')
    alt_row = colors.HexColor('#f8faff')

    def style(name, **kw):
        s = ParagraphStyle(name, parent=base_styles['Normal'], **kw)
        return s

    title_style = style('RPTitle', fontSize=22, textColor=accent,
                        fontName='Helvetica-Bold', alignment=TA_CENTER, spaceAfter=4)
    sub_style = style('RPSub', fontSize=11, textColor=colors.HexColor('#374151'),
                      alignment=TA_CENTER, spaceAfter=2)
    meta_style = style('RPMeta', fontSize=9, textColor=colors.HexColor('#6b7280'),
                       alignment=TA_CENTER, spaceAfter=14)
    section_style = style('RPSection', fontSize=13, textColor=colors.white,
                          fontName='Helvetica-Bold', alignment=TA_LEFT)
    body_style = style('RPBody', fontSize=9, textColor=colors.HexColor('#1f2937'),
                       leading=14)
    footer_style = style('RPFooter', fontSize=8, textColor=colors.HexColor('#9ca3af'),
                         alignment=TA_CENTER)

    def section_header(text):
        tbl = Table([[Paragraph(text, section_style)]], colWidths=[6.75 * inch])
        tbl.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), accent),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('LEFTPADDING', (0, 0), (-1, -1), 12),
            ('ROUNDEDCORNERS', [4, 4, 4, 4]),
        ]))
        return tbl

    def stat_table(rows):
        """Two-column key/value table for summary stats."""
        data = [[Paragraph(f'<b>{k}</b>', body_style),
                 Paragraph(str(v), body_style)] for k, v in rows]
        tbl = Table(data, colWidths=[3.2 * inch, 3.55 * inch])
        tbl.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), mid_bg),
            ('ROWBACKGROUNDS', (0, 0), (-1, -1), [colors.white, alt_row]),
            ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#e5e7eb')),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LEFTPADDING', (0, 0), (-1, -1), 10),
            ('RIGHTPADDING', (0, 0), (-1, -1), 10),
        ]))
        return tbl

    story = []

    # ── Letterhead header — fully centred, formal layout ─────────────────
    logo_path = os.path.join(app.root_path, 'static', 'images', 'logo.jpg')

    # ── Centred text styles (all TA_CENTER) ──
    s_college = style('RPCollege',
        fontSize=15, fontName='Helvetica-Bold',
        textColor=accent, alignment=TA_CENTER, leading=20)

    s_dept = style('RPDept',
        fontSize=10, fontName='Helvetica',
        textColor=colors.HexColor('#374151'), alignment=TA_CENTER, leading=14)

    s_report_title = style('RPRTitle',
        fontSize=18, fontName='Helvetica-Bold',
        textColor=colors.HexColor('#111827'), alignment=TA_CENTER, leading=24)

    s_report_sub = style('RPRSub',
        fontSize=11, fontName='Helvetica',
        textColor=colors.HexColor('#374151'), alignment=TA_CENTER, leading=16)

    s_meta = style('RPMeta',
        fontSize=8.5, fontName='Helvetica',
        textColor=colors.HexColor('#6b7280'), alignment=TA_CENTER, leading=13)

    # ── Logo (centred) ──
    if os.path.exists(logo_path):
        logo = Image(logo_path, width=0.9 * inch, height=0.9 * inch)
        logo.hAlign = 'CENTER'
        story.append(logo)
        story.append(Spacer(1, 6))

    # ── College name & department ──
    story.append(Paragraph('Government Post Graduate College, Lakki Marwat', s_college))
    story.append(Spacer(1, 3))
    story.append(Paragraph('Department of Library &amp; Information Services', s_dept))
    story.append(Spacer(1, 10))

    # ── Thick accent rule ──
    story.append(HRFlowable(width='100%', thickness=2.5, color=accent, spaceAfter=10))

    # ── Report title block ──
    story.append(Paragraph('MONTHLY LIBRARY REPORT', s_report_title))
    story.append(Spacer(1, 4))
    story.append(Paragraph(f'Period: {d["month_label"]}', s_report_sub))
    story.append(Spacer(1, 4))
    story.append(Paragraph(
        f'Date of Issue: {d["now"].strftime("%d %B %Y")} &nbsp;&nbsp;|&nbsp;&nbsp; '
        f'Time: {d["now"].strftime("%I:%M %p")} &nbsp;&nbsp;|&nbsp;&nbsp; '
        f'Prepared by: Library Administration',
        s_meta))
    story.append(Spacer(1, 10))

    # ── Thin rule below title ──
    story.append(HRFlowable(width='100%', thickness=0.8,
                             color=colors.HexColor('#93c5fd'), spaceAfter=18))

    # ── Summary Statistics ───────────────────────────────────────────────────
    story.append(section_header('\u2003Summary Statistics'))
    story.append(Spacer(1, 8))
    story.append(stat_table([
        ('Total Registered Students', d['total_students']),
        ('Total Books in Library', d['total_books']),
        ('Currently Issued Books', d['issued_books']),
        ('Available Books', d['available_books']),
        ('Total Returned Books (All Time)', d['total_returned']),
        ('Pending Returns', d['pending_returns']),
        ('Total Fine Collected (All Time)', f"PKR {d['total_fines']:,}"),
    ]))
    story.append(Spacer(1, 16))

    # ── This Month Activity ──────────────────────────────────────────────────
    story.append(section_header(f'\u2003Activity This Month ({d["month_label"]})'))
    story.append(Spacer(1, 8))
    story.append(stat_table([
        ('Books Issued This Month', d['monthly_issued']),
        ('Books Returned This Month', d['monthly_returned']),
        ('Fine Collected This Month', f"PKR {d['monthly_fines']:,}"),
    ]))
    story.append(Spacer(1, 16))

    # ── Department Analytics ─────────────────────────────────────────────────
    story.append(section_header('\u2003Department Analytics'))
    story.append(Spacer(1, 8))
    story.append(stat_table([('Most Active Department', d['most_active_dept'])]))
    story.append(Spacer(1, 8))

    if d['dept_student_sorted']:
        hdr_style = style('TH', fontSize=9, textColor=colors.white,
                          fontName='Helvetica-Bold', alignment=TA_CENTER)
        cell_style = style('TC', fontSize=9, textColor=colors.HexColor('#1f2937'),
                           alignment=TA_CENTER)
        tbl_data = [[Paragraph('Department', hdr_style),
                     Paragraph('Students', hdr_style)]]
        for dept, cnt in d['dept_student_sorted']:
            tbl_data.append([Paragraph(dept, cell_style),
                             Paragraph(str(cnt), cell_style)])
        dept_tbl = Table(tbl_data, colWidths=[4.5 * inch, 2.25 * inch])
        dept_tbl.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), dark_row),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, alt_row]),
            ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#e5e7eb')),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ]))
        story.append(dept_tbl)
    story.append(Spacer(1, 16))

    # ── Book Availability by Department ─────────────────────────────────────
    if d['dept_book_counts']:
        story.append(section_header('\u2003Book Availability by Department'))
        story.append(Spacer(1, 8))
        hdr_style2 = style('TH2', fontSize=9, textColor=colors.white,
                           fontName='Helvetica-Bold', alignment=TA_CENTER)
        cell_style2 = style('TC2', fontSize=9, textColor=colors.HexColor('#1f2937'),
                            alignment=TA_CENTER)
        bk_data = [[Paragraph(h, hdr_style2) for h in ['Department', 'Total', 'Available', 'Issued']]]
        for dept_name, counts in sorted(d['dept_book_counts'].items()):
            bk_data.append([
                Paragraph(dept_name, cell_style2),
                Paragraph(str(counts['total']), cell_style2),
                Paragraph(str(counts['available']), cell_style2),
                Paragraph(str(counts['issued']), cell_style2),
            ])
        bk_tbl = Table(bk_data, colWidths=[3.0 * inch, 1.25 * inch, 1.25 * inch, 1.25 * inch])
        bk_tbl.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), dark_row),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, alt_row]),
            ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#e5e7eb')),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ]))
        story.append(bk_tbl)
        story.append(Spacer(1, 16))

    # ── Most Borrowed Books ──────────────────────────────────────────────────
    if d['top_books']:
        story.append(section_header('\u2003Most Borrowed Books'))
        story.append(Spacer(1, 8))
        hdr_style3 = style('TH3', fontSize=9, textColor=colors.white,
                           fontName='Helvetica-Bold', alignment=TA_CENTER)
        cell_l = style('TCL', fontSize=9, textColor=colors.HexColor('#1f2937'), alignment=TA_LEFT)
        cell_c = style('TCC', fontSize=9, textColor=colors.HexColor('#1f2937'), alignment=TA_CENTER)
        mb_data = [[Paragraph(h, hdr_style3) for h in ['#', 'Book ID', 'Title', 'Author', 'Times Borrowed']]]
        for idx, (book_id, title, author, cnt) in enumerate(d['top_books'], 1):
            mb_data.append([
                Paragraph(str(idx), cell_c),
                Paragraph(book_id, cell_c),
                Paragraph(title[:40] + ('…' if len(title) > 40 else ''), cell_l),
                Paragraph(author[:28] + ('…' if len(author) > 28 else ''), cell_l),
                Paragraph(str(cnt), cell_c),
            ])
        mb_tbl = Table(mb_data, colWidths=[0.35 * inch, 0.9 * inch, 2.6 * inch, 2.0 * inch, 0.9 * inch])
        mb_tbl.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), dark_row),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, alt_row]),
            ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#e5e7eb')),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ]))
        story.append(mb_tbl)
        story.append(Spacer(1, 20))

    # ── Footer ───────────────────────────────────────────────────────────────
    story.append(HRFlowable(width='100%', thickness=0.8, color=colors.HexColor('#d1d5db'), spaceBefore=4))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        f'This report was auto-generated by Smart Library Management System &bull; '
        f'GPGC Lakki Marwat &bull; {d["now"].strftime("%d %B %Y")}',
        footer_style
    ))

    doc.build(story)
    buf.seek(0)
    filename = f'Library_Report_{d["now"].strftime("%B_%Y")}.pdf'
    return send_file(buf, as_attachment=True, download_name=filename, mimetype='application/pdf')


# ── PDF Generation Routes ───────────────────────────────────────────────────

@app.route('/api/generate_library_card/<student_id>')
def generate_library_card(student_id):
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    student = db.get_student_by_id(student_id)
    if not student:
        return jsonify({'success': False, 'message': 'Student not found'}), 404

    s_id = student[4] or ''
    s_name = student[6] or 'Unknown'
    s_class = student[7] or ''
    s_image = student[8] if len(student) > 8 else None
    s_mobile = student[9] if len(student) > 9 else None

    # Parse program and semester
    if ' - ' in s_class:
        program, semester = s_class.split(' - ', 1)
    else:
        program, semester = s_class, ''

    buf = io.BytesIO()
    page_w, page_h = letter
    c = canvas.Canvas(buf, pagesize=letter)

    # Card dimensions (centered on page)
    card_w = 3.5 * inch
    card_h = 5.0 * inch
    card_x = (page_w - card_w) / 2
    card_y = (page_h - card_h) / 2

    # Card background with rounded rectangle
    c.setFillColor(colors.white)
    c.setStrokeColor(colors.HexColor('#1e3a8a'))
    c.setLineWidth(2)
    c.roundRect(card_x, card_y, card_w, card_h, 12, stroke=1, fill=1)

    # Header band
    header_h = 0.9 * inch
    header_y = card_y + card_h - header_h
    c.setFillColor(colors.HexColor('#1e3a8a'))
    c.roundRect(card_x, header_y, card_w, header_h, 12, stroke=0, fill=1)
    # Cover bottom corners of header
    c.rect(card_x, header_y, card_w, 14, stroke=0, fill=1)

    # Logo in header
    logo_path = os.path.join(app.root_path, 'static', 'images', 'logo.jpg')
    if os.path.exists(logo_path):
        try:
            c.drawImage(logo_path, card_x + 10, header_y + 15, width=0.55*inch, height=0.55*inch, preserveAspectRatio=True, mask='auto')
        except Exception:
            pass

    # Header text
    c.setFillColor(colors.white)
    c.setFont('Helvetica-Bold', 13)
    c.drawString(card_x + 56, header_y + header_h - 30, 'GPGC Lakki Marwat')
    c.setFont('Helvetica', 8)
    c.drawString(card_x + 56, header_y + header_h - 43, 'Government Post Graduate College')
    c.setFont('Helvetica-Bold', 9)
    c.setFillColor(colors.HexColor('#93c5fd'))
    c.drawString(card_x + 56, header_y + header_h - 58, 'LIBRARY CARD')

    # Student photo
    photo_size = 1.2 * inch
    photo_x = card_x + (card_w - photo_size) / 2
    photo_y = header_y - photo_size - 16

    # Photo border
    c.setStrokeColor(colors.HexColor('#1e3a8a'))
    c.setLineWidth(2)
    c.roundRect(photo_x - 4, photo_y - 4, photo_size + 8, photo_size + 8, 8, stroke=1, fill=0)

    if s_image:
        img_path = os.path.join(app.config['UPLOAD_FOLDER'], s_image)
        if os.path.exists(img_path):
            try:
                c.drawImage(img_path, photo_x, photo_y, width=photo_size, height=photo_size, preserveAspectRatio=True, mask='auto')
            except Exception:
                c.setFillColor(colors.HexColor('#e2e8f0'))
                c.rect(photo_x, photo_y, photo_size, photo_size, stroke=0, fill=1)
                c.setFillColor(colors.HexColor('#94a3b8'))
                c.setFont('Helvetica', 10)
                c.drawCentredString(photo_x + photo_size/2, photo_y + photo_size/2 - 4, 'No Photo')
        else:
            c.setFillColor(colors.HexColor('#e2e8f0'))
            c.rect(photo_x, photo_y, photo_size, photo_size, stroke=0, fill=1)
            c.setFillColor(colors.HexColor('#94a3b8'))
            c.setFont('Helvetica', 10)
            c.drawCentredString(photo_x + photo_size/2, photo_y + photo_size/2 - 4, 'No Photo')
    else:
        c.setFillColor(colors.HexColor('#e2e8f0'))
        c.rect(photo_x, photo_y, photo_size, photo_size, stroke=0, fill=1)
        c.setFillColor(colors.HexColor('#94a3b8'))
        c.setFont('Helvetica', 10)
        c.drawCentredString(photo_x + photo_size/2, photo_y + photo_size/2 - 4, 'No Photo')

    # Student details
    details_y = photo_y - 24
    center_x = card_x + card_w / 2

    # Name
    c.setFillColor(colors.HexColor('#0f172a'))
    c.setFont('Helvetica-Bold', 14)
    # Truncate long names
    display_name = s_name if len(s_name) <= 28 else s_name[:25] + '...'
    c.drawCentredString(center_x, details_y, display_name)

    # Info rows
    row_y = details_y - 22
    label_x = card_x + 24
    value_x = card_x + card_w - 24

    def draw_row(label, value, y_pos):
        c.setFillColor(colors.HexColor('#475569'))
        c.setFont('Helvetica-Bold', 8)
        c.drawString(label_x, y_pos, label)
        c.setFillColor(colors.HexColor('#1e293b'))
        c.setFont('Helvetica', 9)
        # Truncate long values
        display_val = str(value) if len(str(value)) <= 30 else str(value)[:27] + '...'
        c.drawRightString(value_x, y_pos, display_val)
        # Separator line
        c.setStrokeColor(colors.HexColor('#e2e8f0'))
        c.setLineWidth(0.5)
        c.line(label_x, y_pos - 8, value_x, y_pos - 8)
        return y_pos - 22

    row_y = draw_row('STUDENT ID', s_id, row_y)
    row_y = draw_row('PROGRAM', program.strip(), row_y)
    if semester:
        row_y = draw_row('SEMESTER', semester.strip(), row_y)
    if s_mobile:
        row_y = draw_row('MOBILE', s_mobile, row_y)
    row_y = draw_row('ISSUED', datetime.now().strftime('%d %B %Y'), row_y)

    # Footer
    footer_y = card_y + 10
    c.setFillColor(colors.HexColor('#94a3b8'))
    c.setFont('Helvetica-Oblique', 6.5)
    c.drawCentredString(center_x, footer_y + 10, 'This card is the property of GPGC Lakki Marwat Library.')
    c.drawCentredString(center_x, footer_y, 'Report if found. Contact: 0969-510562')

    c.save()
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name=f'Library_Card_{s_id}.pdf', mimetype='application/pdf')


@app.route('/api/generate_receipt/<int:transaction_id>')
def generate_receipt(transaction_id):
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    # Fetch transaction
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM transactions WHERE id = ?', (transaction_id,))
        txn = cursor.fetchone()

    if not txn:
        return jsonify({'success': False, 'message': 'Transaction not found'}), 404

    # txn columns: 0=id, 1=book_id, 2=student_id, 3=student_name, 4=class_semester,
    #              5=subject, 6=issue_date, 7=due_date, 8=return_date, 9=fine, 10=status
    t_id = txn[0]
    book_id = txn[1]
    student_id = txn[2]
    student_name = txn[3] or 'Unknown'
    class_semester = txn[4] or ''
    subject = txn[5] or ''
    issue_date = txn[6] or ''
    due_date = txn[7] or ''
    return_date = txn[8] or ''
    fine = int(txn[9] or 0)
    status = txn[10] or 'issued'

    # Get book details
    book_title = 'Unknown'
    book_author = 'Unknown'
    table_name = db.find_book_table(book_id)
    if table_name:
        with sqlite3.connect(db.db_name, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute(f'SELECT title, author FROM {table_name} WHERE book_id = ?', (book_id,))
            row = cursor.fetchone()
            if row:
                book_title = row[0]
                book_author = row[1]

    # Calculate late days
    late_days = 0
    if return_date and due_date:
        try:
            due_dt = datetime.strptime(due_date, '%Y-%m-%d')
            ret_dt = datetime.strptime(return_date, '%Y-%m-%d')
            if ret_dt > due_dt:
                late_days = (ret_dt - due_dt).days
        except Exception:
            pass

    # Receipt type
    if status == 'returned':
        receipt_title = 'BOOK RETURN RECEIPT'
        accent = colors.HexColor('#059669')
    else:
        receipt_title = 'BOOK ISSUE RECEIPT'
        accent = colors.HexColor('#2563eb')

    # Parse program/semester
    if ' - ' in class_semester:
        program, semester = class_semester.split(' - ', 1)
    else:
        program, semester = class_semester, ''

    buf = io.BytesIO()
    styles = getSampleStyleSheet()

    def style(name, **kw):
        return ParagraphStyle(name, parent=styles['Normal'], **kw)

    doc = SimpleDocTemplate(buf, pagesize=letter,
                            leftMargin=0.75*inch, rightMargin=0.75*inch,
                            topMargin=0.5*inch, bottomMargin=0.5*inch)

    story = []
    dark_blue = colors.HexColor('#1e3a8a')
    page_w = letter[0] - 1.5 * inch  # usable width

    # ── Header ───────────────────────────────────────────────────────────
    logo_path = os.path.join(app.root_path, 'static', 'images', 'logo.jpg')
    if os.path.exists(logo_path):
        try:
            logo = Image(logo_path, width=0.6*inch, height=0.6*inch)
        except Exception:
            logo = None
    else:
        logo = None

    title_style = style('RTitle', fontSize=16, fontName='Helvetica-Bold',
                        textColor=dark_blue, alignment=TA_CENTER, spaceAfter=2)
    sub_style = style('RSub', fontSize=9, textColor=colors.HexColor('#475569'),
                       alignment=TA_CENTER)
    receipt_type_style = style('RType', fontSize=12, fontName='Helvetica-Bold',
                               textColor=accent, alignment=TA_CENTER, spaceBefore=8)

    # Header table with logo
    if logo:
        header_data = [[logo,
                        [Paragraph('GPGC Lakki Marwat Library', title_style),
                         Paragraph('Government Post Graduate College &bull; Lakki Marwat', sub_style)]]]
        header_tbl = Table(header_data, colWidths=[0.8*inch, page_w - 0.8*inch])
        header_tbl.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(header_tbl)
    else:
        story.append(Paragraph('GPGC Lakki Marwat Library', title_style))
        story.append(Paragraph('Government Post Graduate College &bull; Lakki Marwat', sub_style))

    story.append(Spacer(1, 4))
    story.append(HRFlowable(width='100%', thickness=1.5, color=dark_blue, spaceBefore=4, spaceAfter=4))
    story.append(Paragraph(receipt_title, receipt_type_style))
    story.append(Spacer(1, 4))

    # Receipt metadata
    meta_style = style('RMeta', fontSize=9, textColor=colors.HexColor('#475569'))
    meta_bold = style('RMetaB', fontSize=9, textColor=colors.HexColor('#1f2937'), fontName='Helvetica-Bold')
    now_str = datetime.now().strftime('%d %B %Y, %I:%M %p')
    meta_data = [
        [Paragraph('Receipt No:', meta_style), Paragraph(f'REC-{t_id:05d}', meta_bold),
         Paragraph('Date:', meta_style), Paragraph(now_str, meta_bold)]
    ]
    meta_tbl = Table(meta_data, colWidths=[0.9*inch, 2.5*inch, 0.5*inch, 3.0*inch])
    meta_tbl.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(meta_tbl)
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width='100%', thickness=0.5, color=colors.HexColor('#e2e8f0'), spaceAfter=8))

    # ── Section helper ───────────────────────────────────────────────────
    section_hdr = style('SecHdr', fontSize=11, fontName='Helvetica-Bold',
                        textColor=dark_blue, spaceBefore=6, spaceAfter=4)
    lbl_style = style('Lbl', fontSize=9, textColor=colors.HexColor('#475569'),
                       fontName='Helvetica-Bold')
    val_style = style('Val', fontSize=9, textColor=colors.HexColor('#1f2937'))

    def info_table(rows_data):
        tbl = Table(rows_data, colWidths=[1.6*inch, page_w - 1.6*inch])
        tbl.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('LINEBELOW', (0, 0), (-1, -1), 0.3, colors.HexColor('#f1f5f9')),
        ]))
        return tbl

    # ── Student Information ──────────────────────────────────────────────
    story.append(Paragraph('Student Information', section_hdr))
    student_rows = [
        [Paragraph('Student Name:', lbl_style), Paragraph(student_name, val_style)],
        [Paragraph('Student ID:', lbl_style), Paragraph(student_id, val_style)],
        [Paragraph('Program:', lbl_style), Paragraph(program.strip(), val_style)],
    ]
    if semester:
        student_rows.append([Paragraph('Semester:', lbl_style), Paragraph(semester.strip(), val_style)])
    story.append(info_table(student_rows))
    story.append(Spacer(1, 6))

    # ── Book Information ─────────────────────────────────────────────────
    story.append(Paragraph('Book Information', section_hdr))
    book_rows = [
        [Paragraph('Book Title:', lbl_style), Paragraph(book_title, val_style)],
        [Paragraph('Book ID:', lbl_style), Paragraph(book_id, val_style)],
        [Paragraph('Author:', lbl_style), Paragraph(book_author, val_style)],
    ]
    if subject:
        book_rows.append([Paragraph('Category:', lbl_style), Paragraph(subject, val_style)])
    story.append(info_table(book_rows))
    story.append(Spacer(1, 6))

    # ── Transaction Details ──────────────────────────────────────────────
    story.append(Paragraph('Transaction Details', section_hdr))
    txn_rows = [
        [Paragraph('Issue Date:', lbl_style), Paragraph(issue_date, val_style)],
        [Paragraph('Due Date:', lbl_style), Paragraph(due_date, val_style)],
    ]
    if return_date:
        txn_rows.append([Paragraph('Return Date:', lbl_style), Paragraph(return_date, val_style)])
    txn_rows.append([Paragraph('Late Days:', lbl_style),
                     Paragraph(f'{late_days} day{"s" if late_days != 1 else ""}',
                               style('LateVal', fontSize=9,
                                     textColor=colors.HexColor('#dc2626') if late_days > 0 else colors.HexColor('#059669')))])

    fine_color = colors.HexColor('#dc2626') if fine > 0 else colors.HexColor('#059669')
    txn_rows.append([Paragraph('Fine Amount:', lbl_style),
                     Paragraph(f'PKR {fine}', style('FineVal', fontSize=10, fontName='Helvetica-Bold', textColor=fine_color))])
    txn_rows.append([Paragraph('Status:', lbl_style),
                     Paragraph(status.upper(), style('StatusVal', fontSize=9, fontName='Helvetica-Bold', textColor=accent))])
    story.append(info_table(txn_rows))
    story.append(Spacer(1, 20))

    # ── Footer ───────────────────────────────────────────────────────────
    story.append(HRFlowable(width='100%', thickness=0.8, color=colors.HexColor('#d1d5db'), spaceBefore=8))
    story.append(Spacer(1, 12))

    # Signature placeholder
    sig_style = style('Sig', fontSize=9, textColor=colors.HexColor('#1f2937'),
                       fontName='Helvetica-Bold', alignment=TA_RIGHT)
    sig_line = style('SigLine', fontSize=8, textColor=colors.HexColor('#94a3b8'),
                      alignment=TA_RIGHT)
    story.append(Paragraph('____________________________', sig_style))
    story.append(Paragraph('Librarian Signature / Stamp', sig_line))
    story.append(Spacer(1, 16))

    footer_style = style('Footer', fontSize=7, textColor=colors.HexColor('#94a3b8'),
                          alignment=TA_CENTER)
    story.append(Paragraph(
        f'This receipt was auto-generated by Smart Library Management System &bull; '
        f'GPGC Lakki Marwat &bull; {datetime.now().strftime("%d %B %Y")}',
        footer_style
    ))

    doc.build(story)
    buf.seek(0)
    return send_file(buf, as_attachment=True,
                     download_name=f'Receipt_{t_id}.pdf', mimetype='application/pdf')


# ═══════════════════════════════════════════════════════════════════════════
# NEW FEATURE ROUTES  —  appended below existing code, nothing above changed
# ═══════════════════════════════════════════════════════════════════════════

import shutil

# ── New DB tables (safe: CREATE IF NOT EXISTS only) ──────────────────────────
def _init_new_tables():
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        c = conn.cursor()
        c.execute('''
            CREATE TABLE IF NOT EXISTS activity_log (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                actor      TEXT    NOT NULL,
                action     TEXT    NOT NULL,
                detail     TEXT,
                ip_address TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )''')
        c.execute('''
            CREATE TABLE IF NOT EXISTS feedback (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id  TEXT    NOT NULL,
                category    TEXT    NOT NULL DEFAULT 'general',
                subject     TEXT    NOT NULL,
                message     TEXT    NOT NULL,
                status      TEXT    NOT NULL DEFAULT 'pending',
                created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
                admin_reply TEXT
            )''')
        c.execute('''
            CREATE TABLE IF NOT EXISTS lost_damaged (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id          TEXT    NOT NULL,
                student_id       TEXT,
                report_type      TEXT    NOT NULL DEFAULT 'lost',
                replacement_cost REAL    NOT NULL DEFAULT 0,
                fine_charged     REAL    NOT NULL DEFAULT 0,
                notes            TEXT,
                status           TEXT    NOT NULL DEFAULT 'open',
                reported_at      DATETIME DEFAULT CURRENT_TIMESTAMP
            )''')
        # ── Membership requests table (self-registration workflow) ──────────
        c.execute('''
            CREATE TABLE IF NOT EXISTS membership_requests (
                id                   INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id           TEXT    NOT NULL UNIQUE,
                student_name         TEXT    NOT NULL,
                father_name          TEXT,
                department           TEXT,
                student_class        TEXT,
                semester             TEXT,
                subject              TEXT,
                mobile_number        TEXT,
                email                TEXT,
                address              TEXT,
                qualification        TEXT,
                previous_institution TEXT,
                student_image        TEXT,
                status               TEXT    NOT NULL DEFAULT 'pending',
                membership_number    TEXT,
                issue_date           TEXT,
                expiry_date          TEXT,
                admin_notes          TEXT,
                submitted_at         DATETIME DEFAULT CURRENT_TIMESTAMP,
                reviewed_at          DATETIME
            )''')
        conn.commit()

_init_new_tables()


# ── Activity log helper ───────────────────────────────────────────────────────
def _log(actor, action, detail=''):
    try:
        ip = request.remote_addr if request else ''
    except RuntimeError:
        ip = ''
    try:
        with sqlite3.connect(db.db_name, timeout=10) as conn:
            conn.execute(
                'INSERT INTO activity_log (actor, action, detail, ip_address) VALUES (?,?,?,?)',
                (actor, action, detail, ip)
            )
            conn.commit()
    except Exception:
        pass


# ── Inject feedback_pending_count into every template ────────────────────────
@app.context_processor
def inject_extra_counts():
    feedback_pending_count = 0
    if 'role' in session and session['role'] == 'admin':
        try:
            with sqlite3.connect(db.db_name, timeout=10) as conn:
                row = conn.execute(
                    "SELECT COUNT(*) FROM feedback WHERE status='pending'"
                ).fetchone()
                feedback_pending_count = row[0] if row else 0
        except Exception:
            pass
    return {'feedback_pending_count': feedback_pending_count}


# ── Activity Log page ─────────────────────────────────────────────────────────
@app.route('/admin/activity-log')
def admin_activity_log():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))

    q             = request.args.get('q', '').strip()
    action_filter = request.args.get('action_filter', '').strip()
    page          = request.args.get('page', 1, type=int)
    per_page      = 30

    with sqlite3.connect(db.db_name, timeout=10) as conn:
        c = conn.cursor()
        # Distinct action types for filter dropdown
        c.execute('SELECT DISTINCT action FROM activity_log ORDER BY action')
        action_types = [r[0] for r in c.fetchall()]

        # Build query
        where, params = [], []
        if q:
            where.append('(actor LIKE ? OR detail LIKE ?)')
            params += [f'%{q}%', f'%{q}%']
        if action_filter:
            where.append('action = ?')
            params.append(action_filter)
        where_sql = ('WHERE ' + ' AND '.join(where)) if where else ''

        c.execute(f'SELECT COUNT(*) FROM activity_log {where_sql}', params)
        total = c.fetchone()[0]
        total_pages = max(1, (total + per_page - 1) // per_page)
        page = max(1, min(page, total_pages))
        offset = (page - 1) * per_page

        c.execute(
            f'SELECT id, actor, action, detail, ip_address, created_at '
            f'FROM activity_log {where_sql} ORDER BY id DESC LIMIT ? OFFSET ?',
            params + [per_page, offset]
        )
        logs = c.fetchall()

    return render_template('admin/activity_log.html',
                           logs=logs, total=total, page=page,
                           total_pages=total_pages, q=q,
                           action_filter=action_filter,
                           action_types=action_types)


@app.route('/admin/activity-log/clear')
def admin_clear_log():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        conn.execute('DELETE FROM activity_log')
        conn.commit()
    flash('Activity log cleared.', 'success')
    return redirect(url_for('admin_activity_log'))


# ── Feedback (admin) ──────────────────────────────────────────────────────────
@app.route('/admin/feedback')
def admin_feedback():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))

    with sqlite3.connect(db.db_name, timeout=10) as conn:
        c = conn.cursor()
        # columns: 0=id,1=student_id,2=category,3=subject,4=status,5=message,6=created_at,7=admin_reply
        c.execute('SELECT id, student_id, category, subject, status, message, created_at, admin_reply '
                  'FROM feedback ORDER BY CASE WHEN status="pending" THEN 0 ELSE 1 END, id DESC')
        feedbacks = c.fetchall()
        pending_count  = sum(1 for f in feedbacks if f[4] == 'pending')
        reviewed_count = sum(1 for f in feedbacks if f[4] == 'reviewed')

    return render_template('admin/feedback.html',
                           feedbacks=feedbacks,
                           pending_count=pending_count,
                           reviewed_count=reviewed_count,
                           total_count=len(feedbacks))


@app.route('/api/feedback/reply', methods=['POST'])
def api_feedback_reply():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    fb_id  = request.form.get('feedback_id', '').strip()
    reply  = request.form.get('reply', '').strip()
    status = request.form.get('status', 'reviewed').strip()
    if not fb_id:
        return jsonify({'success': False, 'message': 'Missing feedback ID'})
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        conn.execute('UPDATE feedback SET admin_reply=?, status=? WHERE id=?',
                     (reply or None, status, fb_id))
        conn.commit()
    _log(session['username'], 'Feedback Reply', f'Feedback #{fb_id} → {status}')
    return jsonify({'success': True})


# ── Feedback (student) ────────────────────────────────────────────────────────
@app.route('/student/feedback')
def student_feedback():
    if 'username' not in session or session['role'] != 'student':
        return redirect(url_for('index'))
    student_id = session['student_id']
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        c = conn.cursor()
        c.execute('SELECT id, student_id, category, subject, status, message, created_at, admin_reply '
                  'FROM feedback WHERE student_id=? ORDER BY id DESC', (student_id,))
        my_feedbacks = c.fetchall()
    return render_template('student/feedback.html', my_feedbacks=my_feedbacks)


@app.route('/api/feedback/submit', methods=['POST'])
def api_feedback_submit():
    if 'username' not in session or session['role'] != 'student':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    category = request.form.get('category', '').strip()
    subject  = request.form.get('subject',  '').strip()
    message  = request.form.get('message',  '').strip()
    if not category or not subject or not message:
        return jsonify({'success': False, 'message': 'All fields are required.'})
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        conn.execute('INSERT INTO feedback (student_id, category, subject, message) VALUES (?,?,?,?)',
                     (session['student_id'], category, subject, message))
        conn.commit()
    return jsonify({'success': True})


# ── Lost & Damaged ────────────────────────────────────────────────────────────
@app.route('/admin/lost-damaged')
def admin_lost_damaged():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        c = conn.cursor()
        c.execute('SELECT id, book_id, student_id, report_type, replacement_cost, '
                  'fine_charged, notes, status, reported_at FROM lost_damaged ORDER BY id DESC')
        records = c.fetchall()
    lost_count    = sum(1 for r in records if r[3] == 'lost')
    damaged_count = sum(1 for r in records if r[3] == 'damaged')
    open_count    = sum(1 for r in records if r[7] == 'open')
    total_cost    = sum((r[4] or 0) + (r[5] or 0) for r in records)
    return render_template('admin/lost_damaged.html',
                           records=records, lost_count=lost_count,
                           damaged_count=damaged_count, open_count=open_count,
                           total_cost=total_cost)


@app.route('/admin/lost-damaged/report', methods=['POST'])
def admin_report_ld():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))
    book_id          = request.form.get('book_id', '').strip()
    student_id       = request.form.get('student_id', '').strip() or None
    report_type      = request.form.get('report_type', 'lost')
    replacement_cost = float(request.form.get('replacement_cost', 0) or 0)
    fine_charged     = float(request.form.get('fine_charged', 0) or 0)
    notes            = request.form.get('notes', '').strip() or None
    if not book_id:
        flash('Book ID is required.', 'error')
        return redirect(url_for('admin_lost_damaged'))
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        conn.execute('INSERT INTO lost_damaged (book_id, student_id, report_type, '
                     'replacement_cost, fine_charged, notes) VALUES (?,?,?,?,?,?)',
                     (book_id, student_id, report_type, replacement_cost, fine_charged, notes))
        conn.commit()
    _log(session['username'], 'Lost/Damaged Report', f'{report_type.title()} book {book_id}')
    flash('Incident reported successfully.', 'success')
    return redirect(url_for('admin_lost_damaged'))


@app.route('/admin/lost-damaged/resolve/<int:record_id>', methods=['POST'])
def admin_resolve_ld(record_id):
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        conn.execute("UPDATE lost_damaged SET status='resolved' WHERE id=?", (record_id,))
        conn.commit()
    _log(session['username'], 'Incident Resolved', f'Record #{record_id}')
    flash('Incident marked as resolved.', 'success')
    return redirect(url_for('admin_lost_damaged'))


# ── Advanced Search ───────────────────────────────────────────────────────────
@app.route('/admin/advanced-search')
def admin_advanced_search():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))

    q            = request.args.get('q', '').strip()
    search_type  = request.args.get('search_type', 'books')
    department   = request.args.get('department', '')
    availability = request.args.get('availability', '')
    searched     = bool(q)
    results      = []

    if searched:
        kw = f'%{q}%'
        with sqlite3.connect(db.db_name, timeout=10) as conn:
            c = conn.cursor()

            # Search books
            if search_type in ('books', 'all'):
                for dept in DEPARTMENTS:
                    if department and dept != department:
                        continue
                    try:
                        c.execute(f'''
                            SELECT book_id, title, author, available, isbn, publisher
                            FROM books_{dept}
                            WHERE book_id LIKE ? OR title LIKE ? OR author LIKE ?
                               OR (isbn IS NOT NULL AND isbn LIKE ?)
                            ORDER BY title LIMIT 50
                        ''', (kw, kw, kw, kw))
                        for row in c.fetchall():
                            avail = bool(row[3])
                            if availability == 'available' and not avail:
                                continue
                            if availability == 'issued' and avail:
                                continue
                            meta = {'Book ID': row[0], 'Author': row[2],
                                    'Department': dept.replace('_', ' ').title()}
                            if row[4]:
                                meta['ISBN'] = row[4]
                            if row[5]:
                                meta['Publisher'] = row[5]
                            results.append({'type': 'book', 'title': row[1],
                                            'available': avail, 'meta': meta})
                    except sqlite3.OperationalError:
                        pass

            # Search students
            if search_type in ('students', 'all'):
                c.execute('''
                    SELECT student_id, student_name, class_semester, mobile_number
                    FROM users WHERE role="student"
                    AND (student_id LIKE ? OR student_name LIKE ?)
                    ORDER BY student_name LIMIT 50
                ''', (kw, kw))
                for row in c.fetchall():
                    meta = {'Student ID': row[0]}
                    if row[2]:
                        meta['Program'] = row[2]
                    if row[3]:
                        meta['Mobile'] = row[3]
                    results.append({'type': 'student', 'title': row[1] or row[0],
                                    'available': True, 'meta': meta})

    return render_template('admin/advanced_search.html',
                           q=q, search_type=search_type,
                           department=department, availability=availability,
                           departments=DEPARTMENTS, searched=searched,
                           results=results, total_results=len(results))


# ── Backup & Restore ──────────────────────────────────────────────────────────
@app.route('/admin/backup')
def admin_backup():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))
    db_path = os.path.join(app.root_path, db.db_name)
    try:
        size_bytes = os.path.getsize(db_path)
        db_size    = f'{size_bytes / 1024:.1f} KB' if size_bytes < 1_048_576 else f'{size_bytes / 1_048_576:.2f} MB'
        db_modified = datetime.fromtimestamp(os.path.getmtime(db_path)).strftime('%d %b %Y, %I:%M %p')
    except Exception:
        db_size = 'Unknown'
        db_modified = 'Unknown'
    now = datetime.now().strftime('%Y-%m-%d')
    return render_template('admin/backup.html', db_size=db_size,
                           db_modified=db_modified, now=now)


@app.route('/admin/backup/download')
def admin_download_backup():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))
    db_path  = os.path.join(app.root_path, db.db_name)
    filename = f'library_backup_{datetime.now().strftime("%Y%m%d_%H%M%S")}.db'
    _log(session['username'], 'Backup Download', filename)
    return send_file(db_path, as_attachment=True, download_name=filename,
                     mimetype='application/octet-stream')


@app.route('/admin/backup/restore', methods=['POST'])
def admin_restore_backup():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))
    if 'backup_file' not in request.files:
        flash('No file uploaded.', 'error')
        return redirect(url_for('admin_backup'))
    f = request.files['backup_file']
    if not f.filename.endswith('.db'):
        flash('Only .db files are accepted.', 'error')
        return redirect(url_for('admin_backup'))
    db_path = os.path.join(app.root_path, db.db_name)
    # Save current DB as emergency backup
    shutil.copy2(db_path, db_path + '.bak')
    try:
        f.save(db_path)
        _log(session['username'], 'Backup Restore', f.filename)
        flash('Database restored successfully. Please verify the data.', 'success')
    except Exception as e:
        shutil.copy2(db_path + '.bak', db_path)
        flash(f'Restore failed: {e}. Original database preserved.', 'error')
    return redirect(url_for('admin_backup'))


# ── /api/get_transaction_id (used by issue_return receipt buttons) ────────────
@app.route('/api/get_transaction_id')
def get_transaction_id():
    if 'username' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401
    book_id    = request.args.get('book_id', '').strip()
    student_id = request.args.get('student_id', '').strip()
    status     = request.args.get('status', 'issued')
    if not book_id or not student_id:
        return jsonify({'success': False, 'message': 'Missing parameters'}), 400
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        row = conn.execute(
            'SELECT id FROM transactions WHERE book_id=? AND student_id=? AND status=? '
            'ORDER BY id DESC LIMIT 1',
            (book_id, student_id, status)
        ).fetchone()
    if row:
        return jsonify({'success': True, 'transaction_id': row[0]})
    return jsonify({'success': False, 'message': 'Transaction not found'})


# ═══════════════════════════════════════════════════════════════════════════
# MEMBERSHIP REGISTRATION ROUTES  —  self-registration workflow
# ═══════════════════════════════════════════════════════════════════════════

@app.context_processor
def inject_membership_counts():
    membership_pending_count = 0
    if 'role' in session and session['role'] == 'admin':
        try:
            with sqlite3.connect(db.db_name, timeout=10) as conn:
                row = conn.execute(
                    "SELECT COUNT(*) FROM membership_requests WHERE status='pending'"
                ).fetchone()
                membership_pending_count = row[0] if row else 0
        except Exception:
            pass
    return {'membership_pending_count': membership_pending_count}


# ── Public: Library Membership Registration (no login required) ───────────
@app.route('/student/library-registration', methods=['GET', 'POST'])
def student_library_registration():
    if request.method == 'GET':
        return render_template('registration.html', departments=DEPARTMENTS)

    # ── POST: process the self-registration form ────────────────────────────
    student_id   = request.form.get('student_id', '').strip()
    student_name = request.form.get('student_name', '').strip()
    father_name  = request.form.get('father_name', '').strip()
    department   = request.form.get('department', '').strip()
    student_class = request.form.get('student_class', '').strip()
    semester     = request.form.get('semester', '').strip()
    subject      = request.form.get('subject', '').strip()
    mobile_number = request.form.get('mobile_number', '').strip()
    email        = request.form.get('email', '').strip()
    address      = request.form.get('address', '').strip()
    qualification = request.form.get('qualification', '').strip()
    prev_inst    = request.form.get('previous_institution', '').strip()
    # academic_year stored in subject field if subject is empty
    academic_year = request.form.get('academic_year', '').strip()
    if academic_year and not subject:
        subject = academic_year

    errors = []
    if not student_id:   errors.append('Student ID is required.')
    if not student_name: errors.append('Student name is required.')
    if not department:   errors.append('Department is required.')
    if not mobile_number: errors.append('Mobile number is required.')

    if errors:
        return render_template('registration.html', departments=DEPARTMENTS,
                               errors=errors, form=request.form)

    # Check duplicate in membership_requests
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        row = conn.execute(
            'SELECT id, status FROM membership_requests WHERE student_id = ?',
            (student_id,)
        ).fetchone()
    if row:
        status_map = {'pending': 'pending review', 'approved': 'already approved',
                      'rejected': 'rejected — please contact the library'}
        msg = f'A membership request for Student ID "{student_id}" is {status_map.get(row[1], row[1])}.'
        return render_template('registration.html', departments=DEPARTMENTS,
                               errors=[msg], form=request.form)

    # Check if already a registered user (admin-created)
    if db.student_exists(student_id):
        return render_template('registration.html', departments=DEPARTMENTS,
                               errors=[f'Student ID "{student_id}" is already registered. '
                                       'Please use the Login / Register form on the main page.'],
                               form=request.form)

    # Handle photo upload
    image_filename = None
    photo = request.files.get('student_image')
    if photo and photo.filename:
        if not allowed_file(photo.filename):
            return render_template('registration.html', departments=DEPARTMENTS,
                                   errors=['Only PNG, JPG, JPEG images are allowed.'],
                                   form=request.form)
        image_filename = secure_filename(f'reg_{student_id}_{photo.filename}')
        photo.save(os.path.join(app.config['UPLOAD_FOLDER'], image_filename))

    # Insert pending request
    try:
        with sqlite3.connect(db.db_name, timeout=10) as conn:
            conn.execute('''
                INSERT INTO membership_requests
                    (student_id, student_name, father_name, department, student_class,
                     semester, subject, mobile_number, email, address,
                     qualification, previous_institution, student_image)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
            ''', (student_id, student_name, father_name, department, student_class,
                  semester, subject, mobile_number, email, address,
                  qualification, prev_inst, image_filename))
            conn.commit()
    except sqlite3.IntegrityError:
        return render_template('registration.html', departments=DEPARTMENTS,
                               errors=[f'A request for Student ID "{student_id}" already exists.'],
                               form=request.form)

    _log('public', 'Membership Request Submitted', f'Student ID: {student_id}')
    return render_template('registration_success.html',
                           student_name=student_name, student_id=student_id)


# ── Admin: view all membership requests ─────────────────────────────────────
@app.route('/admin/membership-requests')
def admin_membership_requests():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))

    status_filter = request.args.get('status', 'all')
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        if status_filter == 'all':
            rows = conn.execute(
                'SELECT * FROM membership_requests ORDER BY '
                'CASE WHEN status="pending" THEN 0 ELSE 1 END, submitted_at DESC'
            ).fetchall()
        else:
            rows = conn.execute(
                'SELECT * FROM membership_requests WHERE status=? ORDER BY submitted_at DESC',
                (status_filter,)
            ).fetchall()

    pending_count  = sum(1 for r in rows if r[14] == 'pending')  if status_filter == 'all' else None
    approved_count = sum(1 for r in rows if r[14] == 'approved') if status_filter == 'all' else None
    rejected_count = sum(1 for r in rows if r[14] == 'rejected') if status_filter == 'all' else None

    if status_filter != 'all':
        with sqlite3.connect(db.db_name, timeout=10) as conn:
            pending_count  = conn.execute("SELECT COUNT(*) FROM membership_requests WHERE status='pending'").fetchone()[0]
            approved_count = conn.execute("SELECT COUNT(*) FROM membership_requests WHERE status='approved'").fetchone()[0]
            rejected_count = conn.execute("SELECT COUNT(*) FROM membership_requests WHERE status='rejected'").fetchone()[0]

    return render_template('admin/membership_requests.html',
                           requests=rows,
                           status_filter=status_filter,
                           pending_count=pending_count,
                           approved_count=approved_count,
                           rejected_count=rejected_count)


# ── Admin: approve or reject a membership request ────────────────────────
@app.route('/admin/membership-action/<int:req_id>', methods=['POST'])
def admin_membership_action(req_id):
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))

    action     = request.form.get('action', '').strip()   # 'approve' or 'reject'
    admin_notes = request.form.get('admin_notes', '').strip()

    if action not in ('approve', 'reject'):
        flash('Invalid action.', 'error')
        return redirect(url_for('admin_membership_requests'))

    with sqlite3.connect(db.db_name, timeout=10) as conn:
        req = conn.execute(
            'SELECT * FROM membership_requests WHERE id=?', (req_id,)
        ).fetchone()

    if not req:
        flash('Membership request not found.', 'error')
        return redirect(url_for('admin_membership_requests'))

    # columns: 0=id,1=student_id,2=student_name,3=father_name,4=department,
    #          5=student_class,6=semester,7=subject,8=mobile_number,9=email,
    #          10=address,11=qualification,12=previous_institution,13=student_image,
    #          14=status,15=membership_number,16=issue_date,17=expiry_date,
    #          18=admin_notes,19=submitted_at,20=reviewed_at
    student_id   = req[1]
    student_name = req[2]
    department   = req[4]
    student_class = req[5]
    semester     = req[6]
    mobile_number = req[8]
    student_image = req[13]

    if req[14] != 'pending':
        flash(f'This request has already been {req[14]}.', 'warning')
        return redirect(url_for('admin_membership_requests'))

    now = datetime.now()

    if action == 'reject':
        with sqlite3.connect(db.db_name, timeout=10) as conn:
            conn.execute(
                "UPDATE membership_requests SET status='rejected', admin_notes=?, "
                "reviewed_at=? WHERE id=?",
                (admin_notes, now.strftime('%Y-%m-%d %H:%M:%S'), req_id)
            )
            conn.commit()
        _log(session['username'], 'Membership Rejected', f'Student ID: {student_id}')
        flash(f'Membership request for {student_name} has been rejected.', 'info')
        return redirect(url_for('admin_membership_requests'))

    # ── APPROVE: create user account + generate membership number ───────────
    # Check if student_id already exists in users (race condition guard)
    if db.student_exists(student_id):
        flash(f'Student ID {student_id} already exists in the system.', 'warning')
        return redirect(url_for('admin_membership_requests'))

    membership_number = f'LIB-{now.year}-{req_id:05d}'
    issue_date  = now.strftime('%Y-%m-%d')
    expiry_date = (now + timedelta(days=365)).strftime('%Y-%m-%d')
    class_semester = f'{student_class} - {semester}' if student_class and semester else (student_class or semester or '')

    try:
        with sqlite3.connect(db.db_name, timeout=10) as conn:
            # Create the user record (username/password NULL until student self-activates)
            conn.execute(
                'INSERT INTO users (username, password, role, student_id, student_name, '
                'class_semester, student_image, mobile_number) VALUES (?,?,?,?,?,?,?,?)',
                (None, None, 'student', student_id, student_name,
                 class_semester, student_image, mobile_number)
            )
            # Mark request as approved
            conn.execute(
                "UPDATE membership_requests SET status='approved', membership_number=?, "
                "issue_date=?, expiry_date=?, admin_notes=?, reviewed_at=? WHERE id=?",
                (membership_number, issue_date, expiry_date,
                 admin_notes, now.strftime('%Y-%m-%d %H:%M:%S'), req_id)
            )
            conn.commit()
    except sqlite3.IntegrityError:
        flash(f'Student ID {student_id} already exists in the system.', 'warning')
        return redirect(url_for('admin_membership_requests'))
    except Exception as e:
        flash(f'Error approving request: {e}', 'error')
        return redirect(url_for('admin_membership_requests'))

    _log(session['username'], 'Membership Approved',
         f'Student ID: {student_id} | Membership: {membership_number}')
    flash(f'Membership approved for {student_name}. '
          f'Membership No: {membership_number}. '
          f'Student can now activate their account via the Register form.', 'success')
    return redirect(url_for('admin_membership_requests'))


# ═══════════════════════════════════════════════════════════════════════════
# QR CODE / BARCODE / ENHANCED LIBRARY CARD ROUTES
# ═══════════════════════════════════════════════════════════════════════════

try:
    import qrcode as _qrcode
    import barcode as _barcode
    from barcode.writer import ImageWriter as _ImageWriter
    from PIL import Image as _PILImage
    _QR_AVAILABLE = True
except ImportError:
    _QR_AVAILABLE = False


def _make_qr_bytes(data: str, box_size: int = 8, border: int = 2) -> bytes:
    """Return PNG bytes of a QR code for the given data string."""
    qr = _qrcode.QRCode(version=1, error_correction=_qrcode.constants.ERROR_CORRECT_M,
                        box_size=box_size, border=border)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color='black', back_color='white')
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    return buf.getvalue()


def _make_barcode_bytes(value: str) -> bytes:
    """Return PNG bytes of a Code128 barcode for the given value."""
    from barcode import Code128
    buf = io.BytesIO()
    Code128(value, writer=_ImageWriter()).write(buf, options={
        'module_height': 8.0, 'module_width': 0.25,
        'font_size': 6, 'text_distance': 2.0,
        'quiet_zone': 2.0, 'write_text': True,
    })
    buf.seek(0)
    return buf.getvalue()


# ── Public registration QR image (PNG) ───────────────────────────────────────
@app.route('/api/registration-qr-image')
def api_registration_qr_image():
    """Returns a PNG QR code pointing to the public membership registration URL."""
    if not _QR_AVAILABLE:
        return 'QR library not installed', 500
    # Build the absolute URL for the registration page
    reg_url = request.host_url.rstrip('/') + url_for('student_library_registration')
    png_bytes = _make_qr_bytes(reg_url, box_size=10, border=3)
    return send_file(io.BytesIO(png_bytes), mimetype='image/png',
                     download_name='library_registration_qr.png')


# ── Admin: view / download / print the registration QR code ─────────────────
@app.route('/admin/registration-qr')
def admin_registration_qr():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))
    reg_url = request.host_url.rstrip('/') + url_for('student_library_registration')
    return render_template('admin/registration_qr.html', reg_url=reg_url)


# ── Student personal QR code image (PNG) ─────────────────────────────────────
@app.route('/api/student-qr/<student_id>')
def api_student_qr(student_id):
    if 'username' not in session or session['role'] not in ('admin', 'student'):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401
    if session['role'] == 'student' and session.get('student_id') != student_id:
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401
    if not _QR_AVAILABLE:
        return 'QR library not installed', 500
    # Encode membership number if available, else student_id
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        row = conn.execute(
            'SELECT membership_number FROM membership_requests WHERE student_id=? AND status="approved"',
            (student_id,)
        ).fetchone()
    payload = row[0] if row and row[0] else student_id
    png_bytes = _make_qr_bytes(payload, box_size=8, border=2)
    return send_file(io.BytesIO(png_bytes), mimetype='image/png',
                     download_name=f'qr_{student_id}.png')


# ── Student personal barcode image (PNG) ─────────────────────────────────────
@app.route('/api/student-barcode/<student_id>')
def api_student_barcode(student_id):
    if 'username' not in session or session['role'] not in ('admin', 'student'):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401
    if session['role'] == 'student' and session.get('student_id') != student_id:
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401
    if not _QR_AVAILABLE:
        return 'Barcode library not installed', 500
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        row = conn.execute(
            'SELECT membership_number FROM membership_requests WHERE student_id=? AND status="approved"',
            (student_id,)
        ).fetchone()
    value = row[0] if row and row[0] else student_id
    # Code128 requires printable ASCII — sanitise
    value = ''.join(c for c in value if 32 <= ord(c) <= 126) or student_id
    try:
        png_bytes = _make_barcode_bytes(value)
        return send_file(io.BytesIO(png_bytes), mimetype='image/png',
                         download_name=f'barcode_{student_id}.png')
    except Exception as e:
        return f'Barcode error: {e}', 500


# ── Enhanced Library Card PDF (with QR + barcode) ────────────────────────────
@app.route('/api/generate_library_card_enhanced/<student_id>')
def generate_library_card_enhanced(student_id):
    """Enhanced card with QR code and barcode embedded. Admin or the student themselves."""
    if 'username' not in session:
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401
    if session['role'] == 'student' and session.get('student_id') != student_id:
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    student = db.get_student_by_id(student_id)
    if not student:
        return jsonify({'success': False, 'message': 'Student not found'}), 404

    s_id     = student[4] or ''
    s_name   = student[6] or 'Unknown'
    s_class  = student[7] or ''
    s_image  = student[8] if len(student) > 8 else None
    s_mobile = student[9] if len(student) > 9 else None

    if ' - ' in s_class:
        program, semester = s_class.split(' - ', 1)
    else:
        program, semester = s_class, ''

    # Membership info
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        mr = conn.execute(
            'SELECT membership_number, issue_date, expiry_date FROM membership_requests '
            'WHERE student_id=? AND status="approved"', (student_id,)
        ).fetchone()
    membership_number = mr[0] if mr else s_id
    issue_date_str    = mr[1] if mr else datetime.now().strftime('%Y-%m-%d')
    expiry_date_str   = mr[2] if mr else ''

    buf = io.BytesIO()
    page_w, page_h = letter
    c = canvas.Canvas(buf, pagesize=letter)

    card_w = 3.6 * inch
    card_h = 5.6 * inch
    card_x = (page_w - card_w) / 2
    card_y = (page_h - card_h) / 2

    # Card shadow effect
    c.setFillColor(colors.HexColor('#cbd5e1'))
    c.roundRect(card_x + 4, card_y - 4, card_w, card_h, 14, stroke=0, fill=1)

    # Card background
    c.setFillColor(colors.white)
    c.setStrokeColor(colors.HexColor('#1e3a8a'))
    c.setLineWidth(2)
    c.roundRect(card_x, card_y, card_w, card_h, 14, stroke=1, fill=1)

    # Header band
    header_h = 1.0 * inch
    header_y = card_y + card_h - header_h
    c.setFillColor(colors.HexColor('#1e3a8a'))
    c.roundRect(card_x, header_y, card_w, header_h, 14, stroke=0, fill=1)
    c.rect(card_x, header_y, card_w, 16, stroke=0, fill=1)

    # Logo
    logo_path = os.path.join(app.root_path, 'static', 'images', 'logo.jpg')
    if os.path.exists(logo_path):
        try:
            c.drawImage(logo_path, card_x + 10, header_y + 18,
                        width=0.6*inch, height=0.6*inch, preserveAspectRatio=True, mask='auto')
        except Exception:
            pass

    c.setFillColor(colors.white)
    c.setFont('Helvetica-Bold', 12)
    c.drawString(card_x + 58, header_y + header_h - 26, 'GPGC Lakki Marwat')
    c.setFont('Helvetica', 7.5)
    c.drawString(card_x + 58, header_y + header_h - 38, 'Government Post Graduate College')
    c.setFont('Helvetica-Bold', 8)
    c.setFillColor(colors.HexColor('#93c5fd'))
    c.drawString(card_x + 58, header_y + header_h - 52, 'LIBRARY MEMBERSHIP CARD')

    # Membership number badge
    badge_y = header_y - 18
    c.setFillColor(colors.HexColor('#dbeafe'))
    c.roundRect(card_x + 8, badge_y - 10, card_w - 16, 20, 6, stroke=0, fill=1)
    c.setFillColor(colors.HexColor('#1e3a8a'))
    c.setFont('Helvetica-Bold', 8)
    c.drawCentredString(card_x + card_w/2, badge_y - 3, f'Membership No: {membership_number}')

    # Photo
    photo_size = 1.1 * inch
    photo_x = card_x + (card_w - photo_size) / 2
    photo_y = badge_y - photo_size - 20

    c.setStrokeColor(colors.HexColor('#1e3a8a'))
    c.setLineWidth(2)
    c.roundRect(photo_x - 4, photo_y - 4, photo_size + 8, photo_size + 8, 8, stroke=1, fill=0)

    if s_image:
        img_path = os.path.join(app.config['UPLOAD_FOLDER'], s_image)
        if os.path.exists(img_path):
            try:
                c.drawImage(img_path, photo_x, photo_y, width=photo_size, height=photo_size,
                            preserveAspectRatio=True, mask='auto')
            except Exception:
                _draw_no_photo(c, photo_x, photo_y, photo_size)
        else:
            _draw_no_photo(c, photo_x, photo_y, photo_size)
    else:
        _draw_no_photo(c, photo_x, photo_y, photo_size)

    # Name
    details_y = photo_y - 20
    center_x  = card_x + card_w / 2
    c.setFillColor(colors.HexColor('#0f172a'))
    c.setFont('Helvetica-Bold', 12)
    display_name = s_name if len(s_name) <= 26 else s_name[:23] + '...'
    c.drawCentredString(center_x, details_y, display_name)

    # Info rows
    row_y   = details_y - 18
    label_x = card_x + 18
    value_x = card_x + card_w - 18

    def draw_row(label, value, y_pos):
        c.setFillColor(colors.HexColor('#475569'))
        c.setFont('Helvetica-Bold', 7)
        c.drawString(label_x, y_pos, label)
        c.setFillColor(colors.HexColor('#1e293b'))
        c.setFont('Helvetica', 8)
        dv = str(value) if len(str(value)) <= 32 else str(value)[:29] + '...'
        c.drawRightString(value_x, y_pos, dv)
        c.setStrokeColor(colors.HexColor('#e2e8f0'))
        c.setLineWidth(0.4)
        c.line(label_x, y_pos - 6, value_x, y_pos - 6)
        return y_pos - 18

    row_y = draw_row('STUDENT ID', s_id, row_y)
    row_y = draw_row('PROGRAM', program.strip(), row_y)
    if semester:
        row_y = draw_row('SEMESTER', semester.strip(), row_y)
    if s_mobile:
        row_y = draw_row('MOBILE', s_mobile, row_y)
    row_y = draw_row('ISSUE DATE', issue_date_str, row_y)
    if expiry_date_str:
        row_y = draw_row('EXPIRY DATE', expiry_date_str, row_y)

    # QR code + barcode side by side
    qr_y = card_y + 52
    if _QR_AVAILABLE:
        try:
            qr_png = _make_qr_bytes(membership_number, box_size=4, border=1)
            qr_img = _PILImage.open(io.BytesIO(qr_png))
            qr_tmp = io.BytesIO()
            qr_img.save(qr_tmp, format='PNG')
            qr_tmp.seek(0)
            from reportlab.lib.utils import ImageReader
            qr_size = 0.75 * inch
            c.drawImage(ImageReader(qr_tmp), card_x + 14, qr_y,
                        width=qr_size, height=qr_size, mask='auto')
            c.setFillColor(colors.HexColor('#64748b'))
            c.setFont('Helvetica', 5.5)
            c.drawCentredString(card_x + 14 + qr_size/2, qr_y - 7, 'QR Code')
        except Exception:
            pass

        try:
            bc_value = ''.join(ch for ch in membership_number if 32 <= ord(ch) <= 126)
            bc_png   = _make_barcode_bytes(bc_value)
            bc_img   = _PILImage.open(io.BytesIO(bc_png))
            bc_tmp   = io.BytesIO()
            bc_img.save(bc_tmp, format='PNG')
            bc_tmp.seek(0)
            bc_w = 1.5 * inch
            bc_h = 0.55 * inch
            bc_x = card_x + card_w - bc_w - 14
            c.drawImage(ImageReader(bc_tmp), bc_x, qr_y + 0.1*inch,
                        width=bc_w, height=bc_h, mask='auto')
            c.setFillColor(colors.HexColor('#64748b'))
            c.setFont('Helvetica', 5.5)
            c.drawCentredString(bc_x + bc_w/2, qr_y - 7, 'Barcode')
        except Exception:
            pass

    # Footer
    c.setFillColor(colors.HexColor('#94a3b8'))
    c.setFont('Helvetica-Oblique', 5.5)
    c.drawCentredString(center_x, card_y + 10, 'This card is the property of GPGC Lakki Marwat Library.')
    c.drawCentredString(center_x, card_y + 3, 'Report if found. Contact: 0969-510562')

    c.save()
    buf.seek(0)
    return send_file(buf, as_attachment=True,
                     download_name=f'LibraryCard_{s_id}.pdf', mimetype='application/pdf')


def _draw_no_photo(c, x, y, size):
    c.setFillColor(colors.HexColor('#e2e8f0'))
    c.rect(x, y, size, size, stroke=0, fill=1)
    c.setFillColor(colors.HexColor('#94a3b8'))
    c.setFont('Helvetica', 9)
    c.drawCentredString(x + size/2, y + size/2 - 4, 'No Photo')


# ── Student: view own library card page ──────────────────────────────────────
@app.route('/student/my-library-card')
def student_my_library_card():
    if 'username' not in session or session['role'] != 'student':
        return redirect(url_for('index'))
    student_id = session['student_id']
    student = db.get_student_by_id(student_id)
    with sqlite3.connect(db.db_name, timeout=10) as conn:
        mr = conn.execute(
            'SELECT membership_number, issue_date, expiry_date FROM membership_requests '
            'WHERE student_id=? AND status="approved"', (student_id,)
        ).fetchone()
    return render_template('student/my_library_card.html',
                           student=student, membership=mr,
                           qr_available=_QR_AVAILABLE)


if __name__ == '__main__':
    app.run(debug=True)