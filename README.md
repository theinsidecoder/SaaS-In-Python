# NovaSaaS - Single-File Mini SaaS Platform 🚀

**Version 1000.0** – A complete, self-contained Software-as-a-Service application in a single Python file.  
Built with pure Python standard library – no external dependencies, no frameworks, just `http.server` and `sqlite3`.

## ✨ 10 Amazing Features

1. **User Authentication** – Register, login, logout with hashed passwords and session management.
2. **Subscription Plans** – Free, Pro, and Enterprise tiers with plan switching.
3. **File Storage** – Upload, download, and manage files (stored locally).
4. **Task Scheduler** – Create tasks with due dates, mark complete/incomplete.
5. **Team Collaboration** – Create teams, invite users, assign roles.
6. **Analytics Dashboard** – Track your activity events and view counts.
7. **API Key Management** – Generate and revoke API keys; includes a simple REST API.
8. **Email Notification Logs** – Simulated email sending with full log history.
9. **User Settings** – Theme selection, notification preferences.
10. **Data Export** – Download all your data in JSON format.

## 🛠️ Tech Stack

- Python 3.6+
- `http.server` for the web server
- `sqlite3` for database persistence
- HTML/CSS/JS embedded in Python strings

## 🚀 Quick Start

1. **Download** the `novasaas.py` file.
2. **Run** it:
   ```bash
   python novasaas.py
Open your browser to http://localhost:8080

Register a new account and start exploring!

📁 Project Structure
Single file: novasaas.py

Database file: novasaas.db (created automatically)

Upload directory: uploads/ (created automatically)

🧪 Testing the API
Generate an API key from the dashboard.

Use curl or browser:

text
curl "http://localhost:8080/api/me?apikey=YOUR_KEY"
Available endpoints:

/api/me – get your user info

/api/files – list your files

/api/tasks – list your tasks

🔒 Security Notes
Passwords are hashed with SHA-256 (for demo; use bcrypt in production).

Sessions are stored as random tokens with expiry.

File uploads have no size limit (add your own validation for production).

This is a prototype and not hardened for internet exposure.

📝 Customization
Change port: edit PORT variable.

Add new pages/features by extending the handler class.

Modify CSS in BASE_HTML for a different look.

🤝 Contributing
Feel free to fork, enhance, and adapt. This project is intentionally minimal but expandable.

📄 License
MIT License.