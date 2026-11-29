import sqlite3
conn = sqlite3.connect('D:/1/FYP/smart-library-web/library.db')
cursor = conn.cursor()
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()
print('Tables:', [t[0] for t in tables])
print()
for t in tables:
    cursor.execute(f'PRAGMA table_info({t[0]})')
    cols = cursor.fetchall()
    print(f'\n{t[0]}:')
    for c in cols:
        print(f'  {c}')
conn.close()