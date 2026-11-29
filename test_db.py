import sqlite3

# Test the database connection
with sqlite3.connect('D:/1/FYP/smart-library-web/library.db', timeout=10) as conn:
    cursor = conn.cursor()
    
    # Check users
    cursor.execute('SELECT * FROM users')
    users = cursor.fetchall()
    print('Users:', len(users))
    for u in users:
        print(f'  id={u[0]}, username={u[1]}, role={u[3]}, student_id={u[4]}, name={u[6]}')
    
    # Check membership_requests
    cursor.execute('SELECT * FROM membership_requests')
    requests = cursor.fetchall()
    print('\nMembership Requests:', len(requests))
    for r in requests:
        print(f'  id={r[0]}, student_id={r[1]}, status={r[14]}')
    
    # Check transactions
    cursor.execute('SELECT * FROM transactions')
    transactions = cursor.fetchall()
    print('\nTransactions:', len(transactions))
    for t in transactions:
        print(f'  id={t[0]}, book_id={t[1]}, student_id={t[2]}, status={t[10]}')
    
    # Check book_requests
    cursor.execute('SELECT * FROM book_requests')
    book_requests = cursor.fetchall()
    print('\nBook Requests:', len(book_requests))
    for br in book_requests:
        print(f'  id={br[0]}, student_id={br[1]}, book_id={br[2]}, status={br[4]}')
    
    # Check feedback
    cursor.execute('SELECT * FROM feedback')
    feedbacks = cursor.fetchall()
    print('\nFeedback:', len(feedbacks))
    for f in feedbacks:
        print(f'  id={f[0]}, student_id={f[1]}, category={f[2]}, subject={f[3]}, status={f[5]}, message={f[4][:50] if f[4] else None}...')