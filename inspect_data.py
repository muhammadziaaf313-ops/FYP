import sqlite3
conn = sqlite3.connect('D:/1/FYP/smart-library-web/library.db')
cursor = conn.cursor()

print('=== USERS ===')
cursor.execute('SELECT * FROM users')
for row in cursor.fetchall():
    print(row)

print('\n=== TRANSACTIONS ===')
cursor.execute('SELECT * FROM transactions')
for row in cursor.fetchall():
    print(row)

print('\n=== BOOK REQUESTS ===')
cursor.execute('SELECT * FROM book_requests')
for row in cursor.fetchall():
    print(row)

print('\n=== FEEDBACK ===')
cursor.execute('SELECT * FROM feedback')
for row in cursor.fetchall():
    print(row)

print('\n=== MEMBERSHIP REQUESTS ===')
cursor.execute('SELECT * FROM membership_requests')
for row in cursor.fetchall():
    print(row)

conn.close()