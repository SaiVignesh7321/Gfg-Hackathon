import sqlite3
import os
import hashlib
from datetime import datetime

DB_PATH = "insight_gpt_saas.db"
MARKETING_DB_PATH = "marketing.db"

def init_saas_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Users table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    ''')
    
    # Sessions table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS sessions (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        name TEXT NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    ''')
    
    # Messages table (storing chat history)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        role TEXT NOT NULL,
        content TEXT NOT NULL,
        data_json TEXT,
        chart_type TEXT,
        x_axis TEXT,
        y_axis TEXT,
        title TEXT,
        created_at TEXT NOT NULL,
        FOREIGN KEY (session_id) REFERENCES sessions (id)
    )
    ''')
    
    conn.commit()
    conn.close()

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def signup_user(name, email, password):
    init_saas_db()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    user_id = hashlib.md5(email.encode()).hexdigest()
    try:
        cursor.execute("INSERT INTO users (id, name, email, password, created_at) VALUES (?, ?, ?, ?, ?)",
                       (user_id, name, email, hash_password(password), datetime.now().isoformat()))
        conn.commit()
        return True, user_id
    except sqlite3.IntegrityError:
        return False, "Email already exists"
    finally:
        conn.close()

def login_user(email, password):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, password FROM users WHERE email = ?", (email,))
    user = cursor.fetchone()
    conn.close()
    if user and user[2] == hash_password(password):
        return {"id": user[0], "name": user[1], "email": email}
    return None

def get_user_sessions(user_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, created_at FROM sessions WHERE user_id = ? ORDER BY created_at DESC", (user_id,))
    sessions = cursor.fetchall()
    conn.close()
    return sessions

def create_session(user_id, name):
    import uuid
    session_id = str(uuid.uuid4())
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO sessions (id, user_id, name, created_at) VALUES (?, ?, ?, ?)",
                   (session_id, user_id, name, datetime.now().isoformat()))
    conn.commit()
    conn.close()
    return session_id

def save_message(session_id, role, content, data_json=None, chart_type=None, x_axis=None, y_axis=None, title=None):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''INSERT INTO messages 
                      (session_id, role, content, data_json, chart_type, x_axis, y_axis, title, created_at) 
                      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                   (session_id, role, content, data_json, chart_type, x_axis, y_axis, title, datetime.now().isoformat()))
    conn.commit()
    conn.close()

def get_session_messages(session_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT role, content, data_json, chart_type, x_axis, y_axis, title FROM messages WHERE session_id = ? ORDER BY created_at ASC", (session_id,))
    messages = cursor.fetchall()
    conn.close()
    return messages

def get_user_stats(user_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM sessions WHERE user_id = ?", (user_id,))
    session_count = cursor.fetchone()[0]
    cursor.execute("SELECT created_at FROM users WHERE id = ?", (user_id,))
    created_at = cursor.fetchone()[0]
    conn.close()
    return {"sessions": session_count, "joined": created_at}
