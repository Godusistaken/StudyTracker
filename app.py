
import os
from cs50 import SQL
from flask import Flask, flash, redirect, render_template, request, session, jsonify
from flask_session import Session
from werkzeug.security import check_password_hash, generate_password_hash
from functools import wraps

app = Flask(__name__)

# Configure session to use filesystem
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"
Session(app)

# Use study.db as your database
db = SQL("sqlite:///study.db")

@app.after_request
def after_request(response):
    """Ensure responses aren't cached"""
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Expires"] = 0
    response.headers["Pragma"] = "no-cache"
    return response

def login_required(f):
    """Decorator to require login for routes"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get("user_id") is None:
            return redirect("/login")
        return f(*args, **kwargs)
    return decorated_function

@app.route("/")
@login_required
def index():
    """Main dashboard: Timer and Task List"""
    user = db.execute("SELECT username FROM users WHERE id = ?", session["user_id"])[0]

    # Study statistics
    today_sessions = db.execute("SELECT SUM(duration) as total FROM sessions WHERE user_id = ? AND date = CURRENT_DATE", session["user_id"])[0]
    total_sessions = db.execute("SELECT SUM(duration) as total FROM sessions WHERE user_id = ?", session["user_id"])[0]

    # Active tasks for today


    tasks = db.execute("SELECT * FROM tasks WHERE user_id = ? AND date = CURRENT_DATE AND is_deleted = 0", session["user_id"])

    # Tamamlanan görevleri (silinmiş olsa bile) saymak için:
    completed_data = db.execute("SELECT COUNT(*) as count FROM tasks WHERE user_id = ? AND completed = 1", session["user_id"])
    completed_count = completed_data[0]["count"] if completed_data else 0

    # Weekly progress for chart/list
    weekly = db.execute("SELECT date, SUM(duration) as total FROM sessions WHERE user_id = ? GROUP BY date ORDER BY date DESC LIMIT 7", session["user_id"])

    return render_template("index.html", user=user, today=today_sessions["total"] or 0,
                           total=total_sessions["total"] or 0, tasks=tasks,
                           weekly=weekly, completed_count=completed_count)

@app.route("/register", methods=["GET", "POST"])
def register():
    """Register new user"""
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        confirmation = request.form.get("confirmation")

        if not username:
            return render_template("register.html", error="Must provide username")
        if not password:
            return render_template("register.html", error="Must provide password")
        if password != confirmation:
            return render_template("register.html", error="Passwords do not match")

        try:
            db.execute("INSERT INTO users (username, hash) VALUES (?, ?)", username, generate_password_hash(password))
        except:
            return render_template("register.html", error="Username already taken")

        rows = db.execute("SELECT * FROM users WHERE username = ?", username)
        session["user_id"] = rows[0]["id"]
        flash("Registered successfully!")
        return redirect("/")

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    """Log user in"""
    session.clear()
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        if not username or not password:
            return render_template("login.html", error="Must provide username and password")

        rows = db.execute("SELECT * FROM users WHERE username = ?", username)
        if len(rows) != 1 or not check_password_hash(rows[0]["hash"], password):
            return render_template("login.html", error="Invalid username and/or password")

        session["user_id"] = rows[0]["id"]
        return redirect("/")

    return render_template("login.html")

@app.route("/logout")
def logout():
    """Log user out"""
    session.clear()
    return redirect("/login")

@app.route("/save_session", methods=["POST"])
@login_required
def save_session():
    """Save completed study session via AJAX"""
    duration = request.json.get("duration")
    if duration and duration > 0:
        db.execute("INSERT INTO sessions (user_id, duration) VALUES (?, ?)", session["user_id"], duration)
    return jsonify({"success": True})

@app.route("/add_task", methods=["POST"])
@login_required
def add_task():
    """Add a new study task"""
    title = request.form.get("title")
    if title:
        db.execute("INSERT INTO tasks (user_id, title) VALUES (?, ?)", session["user_id"], title)
    return redirect("/")

@app.route("/complete_task/<int:task_id>")
@login_required
def complete_task(task_id):
    """Mark task as done"""
    db.execute("UPDATE tasks SET completed = 1 WHERE id = ? AND user_id = ?", task_id, session["user_id"])
    return redirect("/")

@app.route("/delete_task/<int:task_id>")
@login_required
def delete_task(task_id):
    """Delete a task"""
    db.execute("UPDATE tasks SET is_deleted = 1 WHERE id = ? AND user_id = ?", task_id, session["user_id"])
    return redirect("/")
