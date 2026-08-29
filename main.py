#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
NovaSaaS - Single-File Mini SaaS Platform
Version: 1000.0
Author: AI Assistant Generator
License: MIT

A complete SaaS application with:
- User authentication
- Subscription plans
- API key management
- File storage
- Task scheduler
- Team collaboration
- Analytics dashboard
- Email notification logs
- Settings & profile
- Data export
"""

import os
import json
import sqlite3
import hashlib
import secrets
import datetime
import http.server
import socketserver
import urllib.parse
import re
import shutil
from pathlib import Path

# ------------------------------
# Configuration
# ------------------------------
PORT = 8080
DB_FILE = "novasaas.db"
UPLOAD_DIR = "uploads"
SESSION_TIMEOUT = 3600  # 1 hour in seconds

# Ensure directories exist
os.makedirs(UPLOAD_DIR, exist_ok=True)

# ------------------------------
# Database Setup
# ------------------------------
conn = sqlite3.connect(DB_FILE, check_same_thread=False)
c = conn.cursor()

c.executescript('''
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS subscriptions (
    user_id INTEGER PRIMARY KEY,
    plan TEXT DEFAULT 'free',
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS api_keys (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    key TEXT UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    revoked INTEGER DEFAULT 0,
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    filename TEXT NOT NULL,
    stored_name TEXT NOT NULL,
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    size INTEGER,
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    due_date TEXT,
    completed INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS teams (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    owner_id INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(owner_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS team_members (
    team_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    role TEXT DEFAULT 'member',
    joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (team_id, user_id),
    FOREIGN KEY(team_id) REFERENCES teams(id),
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS analytics_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    event_type TEXT,
    event_data TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS email_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    recipient TEXT,
    subject TEXT,
    body TEXT,
    sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS settings (
    user_id INTEGER PRIMARY KEY,
    theme TEXT DEFAULT 'light',
    notifications INTEGER DEFAULT 1,
    FOREIGN KEY(user_id) REFERENCES users(id)
);
''')
conn.commit()

# ------------------------------
# Helper Functions
# ------------------------------
def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def generate_token():
    return secrets.token_urlsafe(32)

def create_session(user_id):
    token = generate_token()
    expires = datetime.datetime.now() + datetime.timedelta(seconds=SESSION_TIMEOUT)
    c.execute("INSERT INTO sessions (token, user_id, expires_at) VALUES (?,?,?)",
              (token, user_id, expires))
    conn.commit()
    return token

def get_user_from_session(token):
    if not token:
        return None
    c.execute("SELECT user_id, expires_at FROM sessions WHERE token=?", (token,))
    row = c.fetchone()
    if row:
        user_id, expires_str = row
        expires = datetime.datetime.fromisoformat(expires_str)
        if expires > datetime.datetime.now():
            return user_id
        else:
            c.execute("DELETE FROM sessions WHERE token=?", (token,))
            conn.commit()
    return None

def delete_session(token):
    c.execute("DELETE FROM sessions WHERE token=?", (token,))
    conn.commit()

def require_auth(handler):
    """Decorator-like check for auth from cookies."""
    token = None
    if 'Cookie' in handler.headers:
        cookies = handler.headers['Cookie'].split(';')
        for cookie in cookies:
            if 'session=' in cookie:
                token = cookie.split('session=')[1].strip()
                break
    user_id = get_user_from_session(token)
    if not user_id:
        handler.send_response(302)
        handler.send_header('Location', '/login')
        handler.end_headers()
        return None
    return user_id

def log_event(user_id, event_type, data=""):
    c.execute("INSERT INTO analytics_events (user_id, event_type, event_data) VALUES (?,?,?)",
              (user_id, event_type, data))
    conn.commit()

def get_plan(user_id):
    c.execute("SELECT plan FROM subscriptions WHERE user_id=?", (user_id,))
    row = c.fetchone()
    return row[0] if row else 'free'

def get_user_info(user_id):
    c.execute("SELECT id, username, email FROM users WHERE id=?", (user_id,))
    row = c.fetchone()
    if row:
        return {'id': row[0], 'username': row[1], 'email': row[2]}
    return None

def send_email(user_id, recipient, subject, body):
    c.execute("INSERT INTO email_logs (user_id, recipient, subject, body) VALUES (?,?,?,?)",
              (user_id, recipient, subject, body))
    conn.commit()
    # In real SaaS, integrate with email provider. Here we just log.

# ------------------------------
# HTML Templates (as strings)
# ------------------------------
BASE_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>NovaSaaS</title>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        :root {{ --bg: #f4f7f6; --card: #fff; --text: #333; --primary: #4CAF50; --danger: #f44336; }}
        body {{ font-family: 'Segoe UI', sans-serif; background: var(--bg); color: var(--text); margin: 0; }}
        .navbar {{ background: #2c3e50; padding: 1rem; color: white; display: flex; justify-content: space-between; align-items: center; }}
        .navbar a {{ color: white; text-decoration: none; margin-left: 1rem; }}
        .container {{ max-width: 1200px; margin: 2rem auto; padding: 0 1rem; }}
        .card {{ background: var(--card); border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); padding: 1.5rem; margin-bottom: 1.5rem; }}
        .btn {{ background: var(--primary); color: white; border: none; padding: 0.6rem 1.2rem; border-radius: 4px; cursor: pointer; text-decoration: none; display: inline-block; }}
        .btn.danger {{ background: var(--danger); }}
        .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 1.5rem; }}
        input, select, textarea {{ width: 100%; padding: 0.8rem; margin: 0.5rem 0; border: 1px solid #ddd; border-radius: 4px; box-sizing: border-box; }}
        .alert {{ padding: 1rem; border-radius: 4px; margin-bottom: 1rem; }}
        .alert.success {{ background: #d4edda; color: #155724; }}
        .alert.error {{ background: #f8d7da; color: #721c24; }}
        table {{ width: 100%; border-collapse: collapse; }}
        th, td {{ padding: 0.8rem; text-align: left; border-bottom: 1px solid #ddd; }}
        th {{ background: #f2f2f2; }}
    </style>
</head>
<body>
    <div class="navbar">
        <div><strong>NovaSaaS</strong></div>
        <div>
            {nav_links}
        </div>
    </div>
    <div class="container">
        {content}
    </div>
</body>
</html>
"""

LOGIN_PAGE = BASE_HTML.replace("{nav_links}", "").replace("{content}", """
<div class="card" style="max-width: 400px; margin: 0 auto;">
    <h2>Login</h2>
    <form action="/login" method="post">
        <input type="text" name="username" placeholder="Username or Email" required>
        <input type="password" name="password" placeholder="Password" required>
        <button class="btn" type="submit">Login</button>
    </form>
    <p>Don't have an account? <a href="/register">Register</a></p>
</div>
""")

REGISTER_PAGE = BASE_HTML.replace("{nav_links}", "").replace("{content}", """
<div class="card" style="max-width: 400px; margin: 0 auto;">
    <h2>Register</h2>
    <form action="/register" method="post">
        <input type="text" name="username" placeholder="Username" required>
        <input type="email" name="email" placeholder="Email" required>
        <input type="password" name="password" placeholder="Password (min 6 chars)" minlength="6" required>
        <button class="btn" type="submit">Register</button>
    </form>
    <p>Already have an account? <a href="/login">Login</a></p>
</div>
""")

DASHBOARD_HTML = BASE_HTML.replace("{nav_links}", """
    <a href="/dashboard">Dashboard</a>
    <a href="/files">Files</a>
    <a href="/tasks">Tasks</a>
    <a href="/teams">Teams</a>
    <a href="/analytics">Analytics</a>
    <a href="/settings">Settings</a>
    <a href="/logout">Logout</a>
""").replace("{content}", """
<h1>Welcome, {username}!</h1>
<div class="grid">
    <div class="card">
        <h3>Subscription</h3>
        <p>Current plan: <strong>{plan}</strong></p>
        <a class="btn" href="/billing">Manage Plan</a>
    </div>
    <div class="card">
        <h3>Files</h3>
        <p>You have {file_count} files.</p>
        <a class="btn" href="/files">Upload Files</a>
    </div>
    <div class="card">
        <h3>Tasks</h3>
        <p>You have {task_count} tasks, {task_completed} completed.</p>
        <a class="btn" href="/tasks">View Tasks</a>
    </div>
    <div class="card">
        <h3>API Keys</h3>
        <p>You have {api_key_count} active API keys.</p>
        <a class="btn" href="/api_keys">Manage Keys</a>
    </div>
</div>
""")

# ------------------------------
# HTTP Request Handler
# ------------------------------
class NovaSaaSHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        # Static file serving for uploads (if any)
        if path.startswith('/download/'):
            self.handle_download(path)
            return

        if path == '/':
            self.redirect('/dashboard')
            return
        elif path == '/login':
            self.serve_page(LOGIN_PAGE)
            return
        elif path == '/register':
            self.serve_page(REGISTER_PAGE)
            return
        elif path == '/logout':
            self.handle_logout()
            return
        elif path == '/dashboard':
            self.handle_dashboard()
            return
        elif path == '/files':
            self.handle_files_page()
            return
        elif path == '/tasks':
            self.handle_tasks_page()
            return
        elif path == '/teams':
            self.handle_teams_page()
            return
        elif path == '/analytics':
            self.handle_analytics_page()
            return
        elif path == '/settings':
            self.handle_settings_page()
            return
        elif path == '/billing':
            self.handle_billing_page()
            return
        elif path == '/api_keys':
            self.handle_api_keys_page()
            return
        elif path.startswith('/api/'):
            self.handle_api_request(path, parsed.query)
            return
        else:
            self.send_error(404, "Not Found")

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        content_length = int(self.headers.get('Content-Length', 0))
        post_data = self.rfile.read(content_length)
        post_vars = urllib.parse.parse_qs(post_data.decode('utf-8'))

        if path == '/register':
            self.handle_register(post_vars)
        elif path == '/login':
            self.handle_login(post_vars)
        elif path == '/logout':
            self.handle_logout()
        elif path == '/upload':
            self.handle_upload()
        elif path == '/task_create':
            self.handle_task_create(post_vars)
        elif path == '/task_toggle':
            self.handle_task_toggle(post_vars)
        elif path == '/team_create':
            self.handle_team_create(post_vars)
        elif path == '/team_invite':
            self.handle_team_invite(post_vars)
        elif path == '/settings_update':
            self.handle_settings_update(post_vars)
        elif path == '/billing_update':
            self.handle_billing_update(post_vars)
        elif path == '/api_key_generate':
            self.handle_api_key_generate(post_vars)
        elif path == '/api_key_revoke':
            self.handle_api_key_revoke(post_vars)
        elif path == '/export_data':
            self.handle_export_data()
        else:
            self.send_error(404, "Not Found")

    # ------------------------------
    # Utility methods
    # ------------------------------
    def serve_page(self, html, status=200, content_type='text/html', extra_headers={}):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        for key, value in extra_headers.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(html.encode('utf-8'))

    def redirect(self, location):
        self.send_response(302)
        self.send_header('Location', location)
        self.end_headers()

    def get_session_token(self):
        if 'Cookie' in self.headers:
            cookies = self.headers['Cookie'].split(';')
            for cookie in cookies:
                if 'session=' in cookie:
                    return cookie.split('session=')[1].strip()
        return None

    def get_current_user(self):
        token = self.get_session_token()
        return get_user_from_session(token)

    def require_auth(self):
        user_id = self.get_current_user()
        if not user_id:
            self.redirect('/login')
            return None
        return user_id

    def handle_logout(self):
        token = self.get_session_token()
        if token:
            delete_session(token)
        self.redirect('/login')

    # ------------------------------
    # Page Handlers
    # ------------------------------
    def handle_dashboard(self):
        user_id = self.require_auth()
        if not user_id:
            return
        user = get_user_info(user_id)
        plan = get_plan(user_id)
        c.execute("SELECT COUNT(*) FROM files WHERE user_id=?", (user_id,))
        file_count = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM tasks WHERE user_id=?", (user_id,))
        task_count = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM tasks WHERE user_id=? AND completed=1", (user_id,))
        task_completed = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM api_keys WHERE user_id=? AND revoked=0", (user_id,))
        api_key_count = c.fetchone()[0]

        html = DASHBOARD_HTML.format(
            username=user['username'],
            plan=plan,
            file_count=file_count,
            task_count=task_count,
            task_completed=task_completed,
            api_key_count=api_key_count
        )
        self.serve_page(html)

    def handle_files_page(self):
        user_id = self.require_auth()
        if not user_id:
            return
        c.execute("SELECT id, filename, size, uploaded_at FROM files WHERE user_id=? ORDER BY uploaded_at DESC", (user_id,))
        files = c.fetchall()
        file_rows = ""
        for fid, fname, fsize, fdate in files:
            file_rows += f"<tr><td>{fname}</td><td>{fsize} bytes</td><td>{fdate}</td><td><a href='/download/{fid}'>Download</a></td></tr>"

        content = f"""
        <h1>File Storage</h1>
        <div class="card">
            <h2>Upload a File</h2>
            <form action="/upload" method="post" enctype="multipart/form-data">
                <input type="file" name="file" required>
                <button class="btn" type="submit">Upload</button>
            </form>
        </div>
        <div class="card">
            <h2>Your Files</h2>
            <table><tr><th>Name</th><th>Size</th><th>Uploaded</th><th>Action</th></tr>{file_rows or '<tr><td colspan="4">No files yet</td></tr>'}</table>
        </div>
        """
        html = BASE_HTML.replace("{nav_links}", self.get_nav_links()).replace("{content}", content)
        self.serve_page(html)

    def handle_tasks_page(self):
        user_id = self.require_auth()
        if not user_id:
            return
        c.execute("SELECT id, title, description, due_date, completed FROM tasks WHERE user_id=? ORDER BY due_date", (user_id,))
        tasks = c.fetchall()
        task_rows = ""
        for tid, title, desc, due, comp in tasks:
            status = "✅" if comp else "⏳"
            task_rows += f"<tr><td>{status}</td><td>{title}</td><td>{desc or ''}</td><td>{due or ''}</td><td><form method='post' action='/task_toggle'><input type='hidden' name='task_id' value='{tid}'><button class='btn' type='submit'>Toggle</button></form></td></tr>"
        content = f"""
        <h1>Task Scheduler</h1>
        <div class="card">
            <h2>New Task</h2>
            <form action="/task_create" method="post">
                <input type="text" name="title" placeholder="Task title" required>
                <textarea name="description" placeholder="Description (optional)"></textarea>
                <input type="date" name="due_date">
                <button class="btn" type="submit">Create Task</button>
            </form>
        </div>
        <div class="card">
            <h2>Your Tasks</h2>
            <table><tr><th>Status</th><th>Title</th><th>Description</th><th>Due</th><th>Action</th></tr>{task_rows or '<tr><td colspan="5">No tasks</td></tr>'}</table>
        </div>
        """
        html = BASE_HTML.replace("{nav_links}", self.get_nav_links()).replace("{content}", content)
        self.serve_page(html)

    def handle_teams_page(self):
        user_id = self.require_auth()
        if not user_id:
            return
        # Teams owned
        c.execute("SELECT id, name FROM teams WHERE owner_id=?", (user_id,))
        owned_teams = c.fetchall()
        # Teams joined
        c.execute("SELECT t.id, t.name FROM teams t JOIN team_members tm ON t.id=tm.team_id WHERE tm.user_id=?", (user_id,))
        joined_teams = c.fetchall()
        teams_html = ""
        for tid, tname in owned_teams:
            c.execute("SELECT u.username, tm.role FROM team_members tm JOIN users u ON tm.user_id=u.id WHERE tm.team_id=?", (tid,))
            members = c.fetchall()
            member_rows = "".join(f"<li>{m[0]} ({m[1]})</li>" for m in members)
            teams_html += f"<div class='card'><h3>{tname} (Owner)</h3><ul>{member_rows or '<li>No members</li>'}</ul><form method='post' action='/team_invite'><input type='hidden' name='team_id' value='{tid}'><input type='text' name='username' placeholder='Username to invite'><select name='role'><option value='member'>Member</option><option value='admin'>Admin</option></select><button class='btn' type='submit'>Invite</button></form></div>"
        for tid, tname in joined_teams:
            teams_html += f"<div class='card'><h3>{tname} (Member)</h3></div>"
        content = f"""
        <h1>Team Collaboration</h1>
        <div class="card">
            <h2>Create Team</h2>
            <form action="/team_create" method="post">
                <input type="text" name="name" placeholder="Team name" required>
                <button class="btn" type="submit">Create</button>
            </form>
        </div>
        {teams_html or '<p>No teams yet.</p>'}
        """
        html = BASE_HTML.replace("{nav_links}", self.get_nav_links()).replace("{content}", content)
        self.serve_page(html)

    def handle_analytics_page(self):
        user_id = self.require_auth()
        if not user_id:
            return
        # Simple analytics: count events by type for this user
        c.execute("SELECT event_type, COUNT(*) FROM analytics_events WHERE user_id=? GROUP BY event_type", (user_id,))
        events = c.fetchall()
        event_html = ""
        for ev_type, count in events:
            event_html += f"<tr><td>{ev_type}</td><td>{count}</td></tr>"
        content = f"""
        <h1>Analytics Dashboard</h1>
        <div class="card">
            <h2>Your Activity</h2>
            <table><tr><th>Event Type</th><th>Count</th></tr>{event_html or '<tr><td colspan="2">No events recorded</td></tr>'}</table>
        </div>
        <p><i>Events are logged as you use the platform.</i></p>
        """
        html = BASE_HTML.replace("{nav_links}", self.get_nav_links()).replace("{content}", content)
        self.serve_page(html)

    def handle_settings_page(self):
        user_id = self.require_auth()
        if not user_id:
            return
        c.execute("SELECT theme, notifications FROM settings WHERE user_id=?", (user_id,))
        row = c.fetchone()
        theme = row[0] if row else 'light'
        notif = row[1] if row else 1
        content = f"""
        <h1>Settings</h1>
        <div class="card">
            <form action="/settings_update" method="post">
                <label>Theme:</label>
                <select name="theme">
                    <option value="light" {'selected' if theme=='light' else ''}>Light</option>
                    <option value="dark" {'selected' if theme=='dark' else ''}>Dark</option>
                </select>
                <label>Notifications:</label>
                <input type="checkbox" name="notifications" value="1" {'checked' if notif else ''}>
                <button class="btn" type="submit">Save Settings</button>
            </form>
        </div>
        <div class="card">
            <h2>Export Data</h2>
            <form action="/export_data" method="post">
                <button class="btn" type="submit">Export My Data (JSON)</button>
            </form>
        </div>
        """
        html = BASE_HTML.replace("{nav_links}", self.get_nav_links()).replace("{content}", content)
        self.serve_page(html)

    def handle_billing_page(self):
        user_id = self.require_auth()
        if not user_id:
            return
        current_plan = get_plan(user_id)
        content = f"""
        <h1>Subscription Plans</h1>
        <div class="grid">
            <div class="card">
                <h3>Free</h3>
                <p>Basic features</p>
                <p>10 files, 5 tasks</p>
                <form action="/billing_update" method="post">
                    <input type="hidden" name="plan" value="free">
                    <button class="btn" type="submit" {'disabled' if current_plan=='free' else ''}>Current Plan</button>
                </form>
            </div>
            <div class="card">
                <h3>Pro ($9.99/mo)</h3>
                <p>Unlimited files & tasks</p>
                <p>API access</p>
                <form action="/billing_update" method="post">
                    <input type="hidden" name="plan" value="pro">
                    <button class="btn" type="submit" {'disabled' if current_plan=='pro' else ''}>Upgrade</button>
                </form>
            </div>
            <div class="card">
                <h3>Enterprise ($49.99/mo)</h3>
                <p>All Pro features + Teams</p>
                <p>Priority support</p>
                <form action="/billing_update" method="post">
                    <input type="hidden" name="plan" value="enterprise">
                    <button class="btn" type="submit" {'disabled' if current_plan=='enterprise' else ''}>Upgrade</button>
                </form>
            </div>
        </div>
        """
        html = BASE_HTML.replace("{nav_links}", self.get_nav_links()).replace("{content}", content)
        self.serve_page(html)

    def handle_api_keys_page(self):
        user_id = self.require_auth()
        if not user_id:
            return
        c.execute("SELECT id, key, created_at, revoked FROM api_keys WHERE user_id=?", (user_id,))
        keys = c.fetchall()
        key_rows = ""
        for kid, key, created, revoked in keys:
            status = "Revoked" if revoked else "Active"
            revoke_btn = f"<form method='post' action='/api_key_revoke'><input type='hidden' name='key_id' value='{kid}'><button class='btn danger' type='submit' {'disabled' if revoked else ''}>Revoke</button></form>" if not revoked else ""
            key_rows += f"<tr><td>{key}</td><td>{created}</td><td>{status}</td><td>{revoke_btn}</td></tr>"
        content = f"""
        <h1>API Keys</h1>
        <div class="card">
            <form action="/api_key_generate" method="post">
                <button class="btn" type="submit">Generate New API Key</button>
            </form>
        </div>
        <div class="card">
            <h2>Your Keys</h2>
            <table><tr><th>Key</th><th>Created</th><th>Status</th><th>Action</th></tr>{key_rows or '<tr><td colspan="4">No keys</td></tr>'}</table>
        </div>
        <p>Use your API key to access our REST API (prototype).</p>
        """
        html = BASE_HTML.replace("{nav_links}", self.get_nav_links()).replace("{content}", content)
        self.serve_page(html)

    def get_nav_links(self):
        return """
        <a href="/dashboard">Dashboard</a>
        <a href="/files">Files</a>
        <a href="/tasks">Tasks</a>
        <a href="/teams">Teams</a>
        <a href="/analytics">Analytics</a>
        <a href="/settings">Settings</a>
        <a href="/logout">Logout</a>
        """

    # ------------------------------
    # POST Handlers
    # ------------------------------
    def handle_register(self, post_vars):
        username = post_vars.get('username', [''])[0].strip()
        email = post_vars.get('email', [''])[0].strip()
        password = post_vars.get('password', [''])[0]
        if not username or not email or len(password) < 6:
            self.serve_page(BASE_HTML.replace("{nav_links}", "").replace("{content}", "<div class='alert error'>Invalid registration data. Password must be at least 6 chars.</div><a href='/register'>Try again</a>"))
            return
        hashed = hash_password(password)
        try:
            c.execute("INSERT INTO users (username, email, password_hash) VALUES (?,?,?)", (username, email, hashed))
            conn.commit()
            user_id = c.lastrowid
            c.execute("INSERT INTO subscriptions (user_id, plan) VALUES (?, 'free')", (user_id,))
            c.execute("INSERT INTO settings (user_id) VALUES (?)", (user_id,))
            conn.commit()
            token = create_session(user_id)
            self.send_response(302)
            self.send_header('Location', '/dashboard')
            self.send_header('Set-Cookie', f'session={token}; Path=/; HttpOnly')
            self.end_headers()
        except sqlite3.IntegrityError:
            self.serve_page(BASE_HTML.replace("{nav_links}", "").replace("{content}", "<div class='alert error'>Username or email already exists.</div><a href='/register'>Try again</a>"))

    def handle_login(self, post_vars):
        identifier = post_vars.get('username', [''])[0].strip()
        password = post_vars.get('password', [''])[0]
        c.execute("SELECT id, password_hash FROM users WHERE username=? OR email=?", (identifier, identifier))
        row = c.fetchone()
        if row and row[1] == hash_password(password):
            token = create_session(row[0])
            self.send_response(302)
            self.send_header('Location', '/dashboard')
            self.send_header('Set-Cookie', f'session={token}; Path=/; HttpOnly')
            self.end_headers()
        else:
            self.serve_page(BASE_HTML.replace("{nav_links}", "").replace("{content}", "<div class='alert error'>Invalid credentials.</div><a href='/login'>Try again</a>"))

    def handle_upload(self):
        user_id = self.require_auth()
        if not user_id:
            return
        content_type = self.headers.get('Content-Type')
        if not content_type or 'multipart/form-data' not in content_type:
            self.send_error(400, "Expected multipart/form-data")
            return
        # Parse multipart manually (simple version)
        # We'll just read the raw body and extract file data
        # This is a simplified parser; for production use a library
        boundary = content_type.split('boundary=')[1].strip()
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length)
        # Split by boundary
        parts = body.split(b'--' + boundary.encode())
        for part in parts:
            if b'Content-Disposition' in part:
                # Find filename
                header_end = part.find(b'\r\n\r\n')
                headers = part[:header_end].decode('utf-8', errors='ignore')
                file_data = part[header_end+4:]
                # Remove trailing \r\n
                if file_data.endswith(b'\r\n'):
                    file_data = file_data[:-2]
                if 'filename=' in headers:
                    filename_match = re.search(r'filename="([^"]+)"', headers)
                    if filename_match:
                        original_filename = filename_match.group(1)
                        stored_name = secrets.token_hex(8) + "_" + original_filename
                        filepath = os.path.join(UPLOAD_DIR, stored_name)
                        with open(filepath, 'wb') as f:
                            f.write(file_data)
                        size = len(file_data)
                        c.execute("INSERT INTO files (user_id, filename, stored_name, size) VALUES (?,?,?,?)",
                                  (user_id, original_filename, stored_name, size))
                        conn.commit()
                        log_event(user_id, 'file_upload', original_filename)
                        self.redirect('/files')
                        return
        self.send_error(400, "File upload failed")

    def handle_download(self, path):
        user_id = self.require_auth()
        if not user_id:
            return
        file_id = int(path.split('/')[-1])
        c.execute("SELECT filename, stored_name FROM files WHERE id=? AND user_id=?", (file_id, user_id))
        row = c.fetchone()
        if not row:
            self.send_error(404, "File not found")
            return
        original, stored = row
        filepath = os.path.join(UPLOAD_DIR, stored)
        if not os.path.exists(filepath):
            self.send_error(404, "File missing")
            return
        self.send_response(200)
        self.send_header('Content-Type', 'application/octet-stream')
        self.send_header('Content-Disposition', f'attachment; filename="{original}"')
        self.send_header('Content-Length', str(os.path.getsize(filepath)))
        self.end_headers()
        with open(filepath, 'rb') as f:
            shutil.copyfileobj(f, self.wfile)
        log_event(user_id, 'file_download', original)

    def handle_task_create(self, post_vars):
        user_id = self.require_auth()
        if not user_id:
            return
        title = post_vars.get('title', [''])[0].strip()
        description = post_vars.get('description', [''])[0].strip()
        due_date = post_vars.get('due_date', [''])[0]
        if not title:
            self.redirect('/tasks')
            return
        c.execute("INSERT INTO tasks (user_id, title, description, due_date) VALUES (?,?,?,?)",
                  (user_id, title, description, due_date or None))
        conn.commit()
        log_event(user_id, 'task_created', title)
        self.redirect('/tasks')

    def handle_task_toggle(self, post_vars):
        user_id = self.require_auth()
        if not user_id:
            return
        task_id = post_vars.get('task_id', [''])[0]
        c.execute("UPDATE tasks SET completed = 1 - completed WHERE id=? AND user_id=?", (task_id, user_id))
        conn.commit()
        self.redirect('/tasks')

    def handle_team_create(self, post_vars):
        user_id = self.require_auth()
        if not user_id:
            return
        name = post_vars.get('name', [''])[0].strip()
        if name:
            c.execute("INSERT INTO teams (name, owner_id) VALUES (?,?)", (name, user_id))
            team_id = c.lastrowid
            c.execute("INSERT INTO team_members (team_id, user_id, role) VALUES (?,?, 'owner')", (team_id, user_id))
            conn.commit()
            log_event(user_id, 'team_created', name)
        self.redirect('/teams')

    def handle_team_invite(self, post_vars):
        user_id = self.require_auth()
        if not user_id:
            return
        team_id = post_vars.get('team_id', [''])[0]
        username = post_vars.get('username', [''])[0].strip()
        role = post_vars.get('role', ['member'])[0]
        # Find user by username
        c.execute("SELECT id FROM users WHERE username=?", (username,))
        invitee = c.fetchone()
        if invitee:
            c.execute("INSERT OR IGNORE INTO team_members (team_id, user_id, role) VALUES (?,?,?)",
                      (team_id, invitee[0], role))
            conn.commit()
            # Send email notification (simulated)
            send_email(invitee[0], get_user_info(invitee[0])['email'], "Team Invitation", f"You have been invited to join team {team_id}")
        self.redirect('/teams')

    def handle_settings_update(self, post_vars):
        user_id = self.require_auth()
        if not user_id:
            return
        theme = post_vars.get('theme', ['light'])[0]
        notifications = 1 if 'notifications' in post_vars else 0
        c.execute("INSERT INTO settings (user_id, theme, notifications) VALUES (?,?,?) ON CONFLICT(user_id) DO UPDATE SET theme=?, notifications=?",
                  (user_id, theme, notifications, theme, notifications))
        conn.commit()
        self.redirect('/settings')

    def handle_billing_update(self, post_vars):
        user_id = self.require_auth()
        if not user_id:
            return
        plan = post_vars.get('plan', ['free'])[0]
        c.execute("INSERT INTO subscriptions (user_id, plan) VALUES (?,?) ON CONFLICT(user_id) DO UPDATE SET plan=?",
                  (user_id, plan, plan))
        conn.commit()
        log_event(user_id, 'plan_changed', plan)
        self.redirect('/billing')

    def handle_api_key_generate(self, post_vars):
        user_id = self.require_auth()
        if not user_id:
            return
        key = secrets.token_urlsafe(32)
        c.execute("INSERT INTO api_keys (user_id, key) VALUES (?,?)", (user_id, key))
        conn.commit()
        log_event(user_id, 'api_key_generated')
        self.redirect('/api_keys')

    def handle_api_key_revoke(self, post_vars):
        user_id = self.require_auth()
        if not user_id:
            return
        key_id = post_vars.get('key_id', [''])[0]
        c.execute("UPDATE api_keys SET revoked=1 WHERE id=? AND user_id=?", (key_id, user_id))
        conn.commit()
        self.redirect('/api_keys')

    def handle_export_data(self):
        user_id = self.require_auth()
        if not user_id:
            return
        # Gather all user data
        data = {}
        c.execute("SELECT username, email, created_at FROM users WHERE id=?", (user_id,))
        data['user'] = dict(zip(['username','email','created_at'], c.fetchone()))
        c.execute("SELECT plan, started_at FROM subscriptions WHERE user_id=?", (user_id,))
        data['subscription'] = dict(zip(['plan','started_at'], c.fetchone()))
        c.execute("SELECT filename, size, uploaded_at FROM files WHERE user_id=?", (user_id,))
        data['files'] = [dict(zip(['filename','size','uploaded_at'], row)) for row in c.fetchall()]
        c.execute("SELECT title, description, due_date, completed FROM tasks WHERE user_id=?", (user_id,))
        data['tasks'] = [dict(zip(['title','description','due_date','completed'], row)) for row in c.fetchall()]
        c.execute("SELECT id, name FROM teams WHERE owner_id=?", (user_id,))
        data['teams_owned'] = [dict(zip(['id','name'], row)) for row in c.fetchall()]
        c.execute("SELECT t.name, tm.role FROM team_members tm JOIN teams t ON tm.team_id=t.id WHERE tm.user_id=?", (user_id,))
        data['teams_member'] = [dict(zip(['team_name','role'], row)) for row in c.fetchall()]
        c.execute("SELECT event_type, event_data, created_at FROM analytics_events WHERE user_id=?", (user_id,))
        data['activity'] = [dict(zip(['event_type','event_data','created_at'], row)) for row in c.fetchall()]
        json_str = json.dumps(data, indent=2)
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Disposition', 'attachment; filename="export.json"')
        self.send_header('Content-Length', str(len(json_str)))
        self.end_headers()
        self.wfile.write(json_str.encode())

    # ------------------------------
    # API Endpoint (simple)
    # ------------------------------
    def handle_api_request(self, path, query):
        # Expected format: /api/<resource>?apikey=<key>
        parsed = urllib.parse.urlparse(self.path)
        query_params = urllib.parse.parse_qs(parsed.query)
        apikey = query_params.get('apikey', [''])[0]
        if not apikey:
            self.send_json_response({'error': 'Missing API key'}, 401)
            return
        c.execute("SELECT user_id FROM api_keys WHERE key=? AND revoked=0", (apikey,))
        row = c.fetchone()
        if not row:
            self.send_json_response({'error': 'Invalid API key'}, 403)
            return
        user_id = row[0]
        resource = path.split('/api/')[1].split('?')[0]
        if resource == 'me':
            user = get_user_info(user_id)
            self.send_json_response({'user': user})
        elif resource == 'files':
            c.execute("SELECT id, filename, size, uploaded_at FROM files WHERE user_id=?", (user_id,))
            files = [dict(zip(['id','filename','size','uploaded_at'], row)) for row in c.fetchall()]
            self.send_json_response({'files': files})
        elif resource == 'tasks':
            c.execute("SELECT id, title, description, due_date, completed FROM tasks WHERE user_id=?", (user_id,))
            tasks = [dict(zip(['id','title','description','due_date','completed'], row)) for row in c.fetchall()]
            self.send_json_response({'tasks': tasks})
        else:
            self.send_json_response({'error': 'Unknown endpoint'}, 404)

    def send_json_response(self, data, status=200):
        json_str = json.dumps(data)
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(json_str)))
        self.end_headers()
        self.wfile.write(json_str.encode())

# ------------------------------
# Run Server
# ------------------------------
if __name__ == "__main__":
    with socketserver.TCPServer(("", PORT), NovaSaaSHandler) as httpd:
        print(f"NovaSaaS v1000.0 running at http://localhost:{PORT}")
        print("Press Ctrl+C to stop.")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down...")
            conn.close()