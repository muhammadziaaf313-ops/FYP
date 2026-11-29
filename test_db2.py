import sqlite3

# Check feedback
with sqlite3.connect('D:/1/FYP/smart-library-web/library.db', timeout=10) as conn:
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM feedback')
    feedbacks = cursor.fetchall()
    print('Feedback:', len(feedbacks))
    for f in feedbacks:
        print(f'  id={f[0]}, student_id={f[1]}, category={f[2]}, subject={f[3]}, status={f[5]}, message={f[4][:50] if f[4] else None}...')
    
    # Check users
    cursor.execute('SELECT * FROM users WHERE student_id="ACT001"')
    user = cursor.fetchone()
    print(f'\nACT001 user: {user}')
    
    # Check membership_requests
    cursor.execute('SELECT * FROM membership_requests WHERE student_id="ACT001"')
    mr = cursor.fetchone()
    print(f'ACT001 membership: {mr}')