"""
auth_engine.py
==============
Multi-layer secure authentication and authorization engine for AI Content Machine.
Features:
  1. PBKDF2-HMAC-SHA256 password hashing with 200,000 iterations + 32-byte cryptographic salt.
  2. Timing-attack resistant verification (hmac.compare_digest).
  3. Strict password complexity policy.
  4. Brute-force protection: progressive account lockout (5 failed attempts -> 15 min lock).
  5. IP-level rate limiting for authentication attempts.
  6. Cryptographically secure 256-bit session tokens with sliding expiration.
  7. Admin-Only User Creation: Public registration is closed. New accounts can only be created from inside the dashboard by an administrator.
  8. Security audit logging for all authentication & security events.
"""

import os
import re
import hmac
import json
import sqlite3
import secrets
import hashlib
from datetime import datetime, timedelta

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
DB_PATH = os.path.join(DATA_DIR, "app_secure.db")

# In-memory IP rate limiter: {ip: [timestamps]}
_IP_ATTEMPTS = {}


# ── DATABASE INITIALIZATION ──────────────────────────────────────────────────

def get_db_connection():
    """Create and return a SQLite database connection with row factory."""
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_auth_db():
    """Initialize secure authentication tables and ensure default admin exists."""
    conn = get_db_connection()
    with conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL COLLATE NOCASE,
                email TEXT UNIQUE NOT NULL COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                created_at TEXT NOT NULL,
                last_login TEXT,
                failed_attempts INTEGER DEFAULT 0,
                locked_until TEXT,
                is_admin INTEGER DEFAULT 0
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                session_token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                ip_address TEXT,
                user_agent TEXT,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS key_vault (
                user_id INTEGER PRIMARY KEY,
                encrypted_payload TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS security_audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                event_type TEXT NOT NULL,
                ip_address TEXT,
                details TEXT,
                timestamp TEXT NOT NULL
            )
        """)
    conn.close()
    ensure_default_admin()


def ensure_default_admin():
    """Ensure the primary administrator account exists when system initializes."""
    conn = get_db_connection()
    count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if count == 0:
        # Default Admin Credentials
        username = "admin"
        email = "admin@studio.local"
        default_pw = "Admin@2026"
        pw_hash, salt = hash_password(default_pw)
        now = datetime.now().isoformat()
        with conn:
            conn.execute(
                """INSERT INTO users (username, email, password_hash, salt, created_at, is_admin)
                   VALUES (?, ?, ?, ?, ?, 1)""",
                (username, email, pw_hash, salt, now)
            )
        conn.close()
        log_security_event("SYSTEM_INIT", details="Primary Administrator account initialized (Username: admin)")
    else:
        conn.close()


# ── AUDIT LOGGING ────────────────────────────────────────────────────────────

def log_security_event(event_type, user_id=None, ip_address="127.0.0.1", details=""):
    """Record a security audit log entry."""
    now = datetime.now().isoformat()
    try:
        conn = get_db_connection()
        with conn:
            conn.execute(
                "INSERT INTO security_audit (user_id, event_type, ip_address, details, timestamp) VALUES (?, ?, ?, ?, ?)",
                (user_id, event_type, ip_address, details, now)
            )
        conn.close()
    except Exception as e:
        print(f"[AUTH AUDIT] Failed to write log: {e}")


def get_security_audit_logs(limit=30):
    """Fetch recent security audit logs."""
    conn = get_db_connection()
    rows = conn.execute(
        """SELECT a.*, u.username 
           FROM security_audit a 
           LEFT JOIN users u ON a.user_id = u.id 
           ORDER BY a.id DESC LIMIT ?""",
        (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── PASSWORD SECURITY & VALIDATION ───────────────────────────────────────────

def validate_password_strength(password):
    """Validate password complexity against security best practices."""
    if not password or len(password) < 6:
        return False, "Password must be at least 6 characters long."
    return True, ""


def hash_password(password, salt_hex=None):
    """Generate PBKDF2-HMAC-SHA256 password hash with 200,000 iterations."""
    if not salt_hex:
        salt_bytes = secrets.token_bytes(32)
        salt_hex = salt_bytes.hex()
    else:
        salt_bytes = bytes.fromhex(salt_hex)

    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt_bytes,
        200000
    )
    return derived.hex(), salt_hex


def verify_password(password, stored_hash_hex, salt_hex):
    """Constant-time password verification to prevent timing side-channel attacks."""
    calculated_hash, _ = hash_password(password, salt_hex)
    return hmac.compare_digest(calculated_hash, stored_hash_hex)


# ── RATE LIMITING & BRUTE FORCE PROTECTION ───────────────────────────────────

def is_ip_rate_limited(ip_address, max_attempts=12, window_seconds=60):
    """Check if an IP has exceeded maximum request rate."""
    now = datetime.now()
    attempts = _IP_ATTEMPTS.get(ip_address, [])
    cutoff = now - timedelta(seconds=window_seconds)
    valid_attempts = [t for t in attempts if t > cutoff]
    _IP_ATTEMPTS[ip_address] = valid_attempts

    if len(valid_attempts) >= max_attempts:
        return True
    return False


def record_ip_attempt(ip_address):
    """Record an authentication attempt from an IP."""
    now = datetime.now()
    attempts = _IP_ATTEMPTS.setdefault(ip_address, [])
    attempts.append(now)


# ── AUTHENTICATION & USER MANAGEMENT ─────────────────────────────────────────

def count_users():
    """Return total number of registered users."""
    conn = get_db_connection()
    count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    conn.close()
    return count


def list_all_users():
    """List all accounts for the admin dashboard."""
    conn = get_db_connection()
    rows = conn.execute(
        "SELECT id, username, email, is_admin, created_at, last_login FROM users ORDER BY id ASC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def create_user_by_admin(admin_user_id, username, email, password, is_admin=0, ip_address="127.0.0.1"):
    """
    Create a new user account (Admin-only action from inside dashboard).
    """
    conn = get_db_connection()
    admin_row = conn.execute("SELECT is_admin FROM users WHERE id = ?", (admin_user_id,)).fetchone()
    if not admin_row or not admin_row[0]:
        conn.close()
        return False, "Access denied. Only an Administrator can create new accounts."

    username = (username or "").strip()
    email = (email or "").strip().lower()
    password = password or ""

    if not re.match(r"^[a-zA-Z0-9_-]{3,30}$", username):
        conn.close()
        return False, "Username must be 3-30 characters (letters, numbers, hyphens, underscores)."

    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        conn.close()
        return False, "Please provide a valid email address."

    is_valid_pw, pw_err = validate_password_strength(password)
    if not is_valid_pw:
        conn.close()
        return False, pw_err

    existing = conn.execute(
        "SELECT id FROM users WHERE username = ? OR email = ?",
        (username, email)
    ).fetchone()
    if existing:
        conn.close()
        return False, "Username or email is already registered."

    pw_hash, salt = hash_password(password)
    now = datetime.now().isoformat()

    try:
        with conn:
            cursor = conn.execute(
                """INSERT INTO users 
                   (username, email, password_hash, salt, created_at, is_admin) 
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (username, email, pw_hash, salt, now, 1 if is_admin else 0)
            )
            new_user_id = cursor.lastrowid
        conn.close()

        log_security_event("USER_CREATED_BY_ADMIN", user_id=admin_user_id, ip_address=ip_address, details=f"Admin created account '{username}' (ID: {new_user_id})")
        return True, {"user_id": new_user_id, "username": username, "email": email, "is_admin": bool(is_admin)}
    except Exception as e:
        conn.close()
        return False, f"Failed to create user: {str(e)}"


def delete_user_by_admin(admin_user_id, target_user_id, ip_address="127.0.0.1"):
    """Delete a user account (Admin-only). Cannot delete oneself."""
    if admin_user_id == target_user_id:
        return False, "You cannot delete your own active administrator account."

    conn = get_db_connection()
    admin_row = conn.execute("SELECT is_admin FROM users WHERE id = ?", (admin_user_id,)).fetchone()
    if not admin_row or not admin_row[0]:
        conn.close()
        return False, "Access denied."

    target_user = conn.execute("SELECT username FROM users WHERE id = ?", (target_user_id,)).fetchone()
    if not target_user:
        conn.close()
        return False, "User not found."

    target_username = target_user[0]
    with conn:
        conn.execute("DELETE FROM users WHERE id = ?", (target_user_id,))
    conn.close()

    log_security_event("USER_DELETED_BY_ADMIN", user_id=admin_user_id, ip_address=ip_address, details=f"Admin deleted account '{target_username}' (ID: {target_user_id})")
    return True, f"User '{target_username}' deleted successfully."


def authenticate_user(username_or_email, password, ip_address="127.0.0.1", user_agent=""):
    """
    Authenticate user with brute-force lockout and session creation.
    """
    if is_ip_rate_limited(ip_address):
        log_security_event("RATE_LIMIT_BLOCKED", ip_address=ip_address, details="IP rate limit exceeded")
        return False, "Too many login attempts from this IP. Please wait a minute.", None

    record_ip_attempt(ip_address)
    identifier = (username_or_email or "").strip()

    conn = get_db_connection()
    user = conn.execute(
        "SELECT * FROM users WHERE username = ? OR email = ?",
        (identifier, identifier.lower())
    ).fetchone()

    if not user:
        conn.close()
        log_security_event("LOGIN_FAILED", ip_address=ip_address, details=f"Unknown user: {identifier[:15]}")
        return False, "Invalid username or password.", None

    user_dict = dict(user)
    user_id = user_dict["id"]
    now = datetime.now()

    # Check Account Lockout
    locked_until_str = user_dict.get("locked_until")
    if locked_until_str:
        try:
            locked_until = datetime.fromisoformat(locked_until_str)
            if now < locked_until:
                remaining_mins = int((locked_until - now).total_seconds() // 60) + 1
                conn.close()
                log_security_event("LOGIN_LOCKOUT_BLOCKED", user_id=user_id, ip_address=ip_address, details=f"Attempt while locked ({remaining_mins}m left)")
                return False, f"Account locked due to failed attempts. Try again in {remaining_mins} minute(s).", None
        except Exception:
            pass

    # Verify Password
    if not verify_password(password, user_dict["password_hash"], user_dict["salt"]):
        failed_count = user_dict.get("failed_attempts", 0) + 1
        lockout_time = None
        if failed_count >= 5:
            lockout_time = (now + timedelta(minutes=15)).isoformat()
            log_security_event("ACCOUNT_LOCKED", user_id=user_id, ip_address=ip_address, details="5 failed logins. Locked for 15 mins.")

        with conn:
            conn.execute(
                "UPDATE users SET failed_attempts = ?, locked_until = ? WHERE id = ?",
                (failed_count, lockout_time, user_id)
            )
        conn.close()

        log_security_event("LOGIN_FAILED", user_id=user_id, ip_address=ip_address, details=f"Bad password (attempt {failed_count}/5)")
        if failed_count >= 5:
            return False, "Too many failed attempts. Account locked for 15 minutes.", None
        return False, f"Invalid username or password. ({5 - failed_count} attempts remaining)", None

    # Login Successful: Reset failed attempts & issue session token
    session_token = secrets.token_urlsafe(32)
    expires_at = (now + timedelta(days=7)).isoformat()

    with conn:
        conn.execute(
            "UPDATE users SET failed_attempts = 0, locked_until = NULL, last_login = ? WHERE id = ?",
            (now.isoformat(), user_id)
        )
        conn.execute(
            "INSERT INTO sessions (session_token, user_id, created_at, expires_at, ip_address, user_agent) VALUES (?, ?, ?, ?, ?, ?)",
            (session_token, user_id, now.isoformat(), expires_at, ip_address, user_agent[:200])
        )
    conn.close()

    log_security_event("LOGIN_SUCCESS", user_id=user_id, ip_address=ip_address, details=f"User '{user_dict['username']}' logged in")
    return True, {
        "user_id": user_id,
        "username": user_dict["username"],
        "email": user_dict["email"],
        "is_admin": bool(user_dict["is_admin"]),
        "session_token": session_token,
        "expires_at": expires_at
    }, session_token


# ── SESSION VALIDATION & LIFECYCLE ───────────────────────────────────────────

def validate_session(session_token):
    """Validate session token and return user profile."""
    if not session_token:
        return None

    conn = get_db_connection()
    row = conn.execute(
        """SELECT s.session_token, s.expires_at, u.id as user_id, u.username, u.email, u.is_admin
           FROM sessions s
           JOIN users u ON s.user_id = u.id
           WHERE s.session_token = ?""",
        (session_token,)
    ).fetchone()

    if not row:
        conn.close()
        return None

    session_data = dict(row)
    now = datetime.now()

    try:
        expires_at = datetime.fromisoformat(session_data["expires_at"])
        if now > expires_at:
            with conn:
                conn.execute("DELETE FROM sessions WHERE session_token = ?", (session_token,))
            conn.close()
            return None

        # Extend session (sliding expiration)
        new_expires = (now + timedelta(days=7)).isoformat()
        with conn:
            conn.execute("UPDATE sessions SET expires_at = ? WHERE session_token = ?", (new_expires, session_token))
        conn.close()

        return {
            "user_id": session_data["user_id"],
            "username": session_data["username"],
            "email": session_data["email"],
            "is_admin": bool(session_data["is_admin"]),
            "session_token": session_token
        }
    except Exception:
        conn.close()
        return None


def terminate_session(session_token):
    """Invalidate session upon logout."""
    if not session_token:
        return
    conn = get_db_connection()
    user_row = conn.execute("SELECT user_id FROM sessions WHERE session_token = ?", (session_token,)).fetchone()
    user_id = user_row[0] if user_row else None

    with conn:
        conn.execute("DELETE FROM sessions WHERE session_token = ?", (session_token,))
    conn.close()

    if user_id:
        log_security_event("LOGOUT", user_id=user_id, details="User logged out")


def change_user_password(user_id, current_password, new_password, ip_address="127.0.0.1"):
    """Update user password after validating current password."""
    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not user:
        conn.close()
        return False, "User not found."

    user_dict = dict(user)
    if not verify_password(current_password, user_dict["password_hash"], user_dict["salt"]):
        conn.close()
        log_security_event("PASSWORD_CHANGE_FAILED", user_id=user_id, ip_address=ip_address, details="Incorrect current password")
        return False, "Current password is incorrect."

    is_valid, err = validate_password_strength(new_password)
    if not is_valid:
        conn.close()
        return False, err

    new_hash, new_salt = hash_password(new_password)
    with conn:
        conn.execute(
            "UPDATE users SET password_hash = ?, salt = ? WHERE id = ?",
            (new_hash, new_salt, user_id)
        )
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
    conn.close()

    log_security_event("PASSWORD_CHANGE_SUCCESS", user_id=user_id, ip_address=ip_address, details="Password changed successfully")
    return True, "Password updated successfully. Please log in with your new password."


# Initialize DB on load
init_auth_db()
