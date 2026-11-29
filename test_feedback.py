import urllib.request
import urllib.parse
import json
import http.cookiejar

BASE_URL = 'http://127.0.0.1:5000'

def make_session():
    cookie_jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cookie_jar))
    return opener

def post_request(opener, url, data):
    encoded = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=encoded)
    return opener.open(req)

def get_request(opener, url):
    req = urllib.request.Request(url)
    return opener.open(req)

# Test the full feedback workflow
print('=== Testing Feedback Workflow ===')

# Step 1: Login as student
s = make_session()
try:
    r = post_request(s, f'{BASE_URL}/login', {
        'role': 'student',
        'student_identifier': 'ACT001',
        'password': 'testpass123'
    })
    print(f'1. Student login: {r.status}')
except urllib.error.HTTPError as e:
    print(f'1. Student login: {e.code}')

# Step 2: Submit feedback
try:
    r = post_request(s, f'{BASE_URL}/api/feedback/submit', {
        'category': 'general',
        'subject': 'Test Feedback for Received Status',
        'message': 'This is a test message to verify the Received status workflow.'
    })
    print(f'2. Feedback submit: {r.status}')
except urllib.error.HTTPError as e:
    print(f'2. Feedback submit: {e.code}')

# Step 3: Check student feedback page
try:
    r = get_request(s, f'{BASE_URL}/student/feedback')
    content = r.read().decode('utf-8', errors='replace')
    if 'Pending' in content:
        print('3. Student sees Pending status: OK')
    else:
        print('3. Student sees Pending status: FAIL')
    if 'No response yet' in content:
        print('3. Student sees No response yet: OK')
    else:
        print('3. Student sees No response yet: FAIL')
except urllib.error.HTTPError as e:
    print(f'3. Student feedback page: {e.code}')

# Step 4: Logout (create new session)
s2 = make_session()

# Step 5: Login as admin
try:
    r = post_request(s2, f'{BASE_URL}/login', {
        'role': 'admin',
        'username': 'admin',
        'password': 'admin123'
    })
    print(f'4. Admin login: {r.status}')
except urllib.error.HTTPError as e:
    print(f'4. Admin login: {e.code}')

# Step 6: Check admin feedback page
try:
    r = get_request(s2, f'{BASE_URL}/admin/feedback')
    content = r.read().decode('utf-8', errors='replace')
    if 'Mark as Received' in content:
        print('5. Admin sees Mark as Received button: OK')
    else:
        print('5. Admin sees Mark as Received button: FAIL')
    if 'received' in content:
        print('5. Admin sees Received status option: OK')
    else:
        print('5. Admin sees Received status option: FAIL')
except urllib.error.HTTPError as e:
    print(f'5. Admin feedback page: {e.code}')

# Step 7: Admin marks feedback as received
try:
    r = post_request(s2, f'{BASE_URL}/api/feedback/reply', {
        'feedback_id': '1',
        'reply': 'Your feedback has been received. We will review it and work on it.',
        'status': 'received'
    })
    print(f'6. Admin marks as received: {r.status}')
except urllib.error.HTTPError as e:
    print(f'6. Admin marks as received: {e.code}')

# Step 8: Verify database update
import sqlite3
with sqlite3.connect('D:/1/FYP/smart-library-web/library.db', timeout=10) as conn:
    cursor = conn.cursor()
    cursor.execute('SELECT status, admin_reply FROM feedback WHERE id=1')
    row = cursor.fetchone()
    if row:
        print(f'7. Database status: {row[0]}')
        print(f'7. Database admin_reply: {row[1][:50] if row[1] else None}...')
        if row[0] == 'received':
            print('7. Status is Received: OK')
        else:
            print('7. Status is Received: FAIL')
    else:
        print('7. Feedback not found in database')

# Step 9: Student checks feedback again
s3 = make_session()
try:
    r = post_request(s3, f'{BASE_URL}/login', {
        'role': 'student',
        'student_identifier': 'ACT001',
        'password': 'testpass123'
    })
    
    r = get_request(s3, f'{BASE_URL}/student/feedback')
    content = r.read().decode('utf-8', errors='replace')
    if 'Received' in content:
        print('8. Student sees Received status: OK')
    else:
        print('8. Student sees Received status: FAIL')
    if 'Your feedback has been received' in content:
        print('8. Student sees admin response: OK')
    else:
        print('8. Student sees admin response: FAIL')
    if 'This is a complete test message' in content or 'This is a test message' in content:
        print('8. Student sees original message: OK')
    else:
        print('8. Student sees original message: FAIL')
except urllib.error.HTTPError as e:
    print(f'8. Student feedback page: {e.code}')

print('\n=== Test Complete ===')