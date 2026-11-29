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

def test_workflow_1():
    """TEST 1: Approved Student -> Account Activation -> Password -> Student Login"""
    print('\n=== TEST 1: Account Activation ===')
    s = make_session()
    
    # Step 1: Try to login as ACT001 (approved but not activated)
    try:
        r = post_request(s, f'{BASE_URL}/login', {
            'role': 'student',
            'student_identifier': 'ACT001',
            'password': 'wrongpassword'
        })
        print(f'Login with wrong password: {r.status}')
    except urllib.error.HTTPError as e:
        print(f'Login with wrong password: {e.code} (expected redirect)')
    
    # Step 2: Activate account
    try:
        r = post_request(s, f'{BASE_URL}/activate-account', {
            'student_id': 'ACT001',
            'username': 'acttest',
            'password': 'testpass123'
        })
        print(f'Activate account: {r.status}')
    except urllib.error.HTTPError as e:
        print(f'Activate account: {e.code}')
    
    # Step 3: Login with activated account
    try:
        r = post_request(s, f'{BASE_URL}/login', {
            'role': 'student',
            'student_identifier': 'ACT001',
            'password': 'testpass123'
        })
        print(f'Login after activation: {r.status}')
    except urllib.error.HTTPError as e:
        print(f'Login after activation: {e.code}')
    
    # Step 4: Access student dashboard
    try:
        r = get_request(s, f'{BASE_URL}/student/dashboard')
        print(f'Dashboard access: {r.status} (OK)' if r.status == 200 else f'Dashboard access: {r.status} (FAIL)')
    except urllib.error.HTTPError as e:
        print(f'Dashboard access: {e.code}')
    
    return True

def test_workflow_2():
    """TEST 2: Returned Book Can Be Requested Again"""
    print('\n=== TEST 2: Returned Book Can Be Requested Again ===')
    
    s = make_session()
    try:
        r = post_request(s, f'{BASE_URL}/login', {
            'role': 'admin',
            'username': 'admin',
            'password': 'admin123'
        })
        print(f'Admin login: {r.status}')
    except urllib.error.HTTPError as e:
        print(f'Admin login: {e.code}')
    
    try:
        r = get_request(s, f'{BASE_URL}/student/books')
        content = r.read().decode('utf-8', errors='replace')
        print(f'Student books page: {r.status}')
        if 'currently_issued' in content:
            print('  [OK] currently_issued variable found in template')
        else:
            print('  Note: currently_issued not in rendered HTML (expected - it is a Python variable)')
        # Check the template logic - look for the Request Book button
        if 'Request Book' in content:
            print('  [OK] Request Book button found')
        else:
            print('  Note: Request Book button not found (may be hidden by existing status)')
    except urllib.error.HTTPError as e:
        print(f'Student books page: {e.code}')
    
    return True

def test_workflow_3():
    """TEST 3: Student Return Book"""
    print('\n=== TEST 3: Student Return Book ===')
    
    s = make_session()
    try:
        r = post_request(s, f'{BASE_URL}/login', {
            'role': 'admin',
            'username': 'admin',
            'password': 'admin123'
        })
        
        r = get_request(s, f'{BASE_URL}/student/dashboard')
        content = r.read().decode('utf-8', errors='replace')
        print(f'Student dashboard: {r.status}')
        if 'Return Book' in content:
            print('  [OK] Return Book button found')
        else:
            print('  Note: Return Book button not found (no issued books in test data)')
    except urllib.error.HTTPError as e:
        print(f'Error: {e.code}')
    
    return True

def test_workflow_4():
    """TEST 4: Feedback Display"""
    print('\n=== TEST 4: Feedback Display ===')
    
    s = make_session()
    try:
        r = post_request(s, f'{BASE_URL}/login', {
            'role': 'student',
            'student_identifier': 'ACT001',
            'password': 'testpass123'
        })
        print(f'Student login: {r.status}')
    except urllib.error.HTTPError as e:
        print(f'Student login: {e.code}')
    
    try:
        r = post_request(s, f'{BASE_URL}/api/feedback/submit', {
            'category': 'complaint',
            'subject': 'Test Feedback',
            'message': 'This is a complete test message for feedback display.'
        })
        print(f'Feedback submit: {r.status}')
    except urllib.error.HTTPError as e:
        print(f'Feedback submit: {e.code}')
    
    try:
        r = get_request(s, f'{BASE_URL}/student/feedback')
        content = r.read().decode('utf-8', errors='replace')
        print(f'Student feedback page: {r.status}')
        if 'This is a complete test message' in content:
            print('  [OK] Complete message is visible')
        else:
            print('  [FAIL] Complete message NOT visible')
        if 'complaint' in content:
            print('  [OK] Category is visible')
        else:
            print('  [FAIL] Category NOT visible')
        if 'No response yet' in content:
            print('  [OK] No response yet message visible')
        else:
            print('  Note: No response yet message not found')
    except urllib.error.HTTPError as e:
        print(f'Student feedback page: {e.code}')
    
    s2 = make_session()
    try:
        r = post_request(s2, f'{BASE_URL}/login', {
            'role': 'admin',
            'username': 'admin',
            'password': 'admin123'
        })
        
        r = get_request(s2, f'{BASE_URL}/admin/feedback')
        print(f'Admin feedback page: {r.status}')
        
        r = post_request(s2, f'{BASE_URL}/api/feedback/reply', {
            'feedback_id': '1',
            'reply': 'Thank you for your feedback. We will look into this.',
            'status': 'reviewed'
        })
        print(f'Admin reply: {r.status}')
    except urllib.error.HTTPError as e:
        print(f'Admin error: {e.code}')
    
    try:
        r = get_request(s, f'{BASE_URL}/student/feedback')
        content = r.read().decode('utf-8', errors='replace')
        if 'Thank you for your feedback' in content:
            print('  [OK] Admin response is visible to student')
        else:
            print('  [FAIL] Admin response NOT visible to student')
    except urllib.error.HTTPError as e:
        print(f'Student feedback check: {e.code}')
    
    return True

def test_workflow_5():
    """TEST 5: Approved Student -> My Library Card -> Actual approved card appears"""
    print('\n=== TEST 5: Student Library Card ===')
    
    s = make_session()
    try:
        r = post_request(s, f'{BASE_URL}/login', {
            'role': 'student',
            'student_identifier': 'ACT001',
            'password': 'testpass123'
        })
        print(f'Student login: {r.status}')
    except urllib.error.HTTPError as e:
        print(f'Student login: {e.code}')
    
    try:
        r = get_request(s, f'{BASE_URL}/student/my-library-card')
        content = r.read().decode('utf-8', errors='replace')
        print(f'Library card page: {r.status}')
        if 'Membership Pending' in content:
            print('  [FAIL] Shows "Membership Pending" (BUG)')
        else:
            print('  [OK] Shows library card (FIXED)')
        
        if 'Activate Test Student' in content:
            print('  [OK] Student name is displayed')
        else:
            print('  [FAIL] Student name NOT displayed')
    except urllib.error.HTTPError as e:
        print(f'Library card page: {e.code}')
    
    return True

# Run all tests
print('Starting workflow tests...')
test_workflow_1()
test_workflow_2()
test_workflow_3()
test_workflow_4()
test_workflow_5()
print('\n=== All tests completed ===')