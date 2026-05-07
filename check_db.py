import sqlite3
import os

DB_NAME = "avtoxabar.db"

def check_users():
    if not os.path.exists(DB_NAME):
        print("DB not found")
        return
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT id, telegram_id, full_name, is_approved, expires_at FROM users")
    rows = cursor.fetchall()
    print(f"Total users: {len(rows)}")
    for row in rows:
        d = dict(row)
        # Safe print
        safe_name = d['full_name'].encode('ascii', 'ignore').decode('ascii')
        print(f"ID: {d['id']}, TG: {d['telegram_id']}, Name: {safe_name}, Approved: {d['is_approved']}, Exp: {d['expires_at']}")
    conn.close()

if __name__ == "__main__":
    check_users()
