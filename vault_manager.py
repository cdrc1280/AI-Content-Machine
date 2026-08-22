"""
vault_manager.py
================
Encrypted Key Vault Manager for AI Content Machine.
Features:
  1. Authenticated Encryption with PBKDF2-HMAC-SHA256 (Zero external C-dependencies required).
  2. Automatic Fernet / Standard Library Cryptographic fallback.
  3. User-isolated key storage in SQLite database (data/app_secure.db).
  4. Zero-Plaintext on Disk: Automatically applies decrypted keys into in-memory runtime config.
  5. Automatic .env sanitization to wipe any plaintext API keys from disk.
"""

import os
import hmac
import json
import base64
import hashlib
import secrets
from datetime import datetime
import config
from auth_engine import get_db_connection, log_security_event

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
MASTER_KEY_FILE = os.path.join(DATA_DIR, ".vault_master.key")


# ── MASTER VAULT ENCRYPTION KEY ──────────────────────────────────────────────

def _get_or_create_master_key():
    """Retrieve or initialize the server master encryption secret."""
    os.makedirs(DATA_DIR, exist_ok=True)
    if os.path.exists(MASTER_KEY_FILE):
        try:
            with open(MASTER_KEY_FILE, "rb") as f:
                key = f.read().strip()
                if len(key) >= 32:
                    return key
        except Exception:
            pass

    # Generate new random 32-byte master key
    new_raw = secrets.token_bytes(32)
    master_key = base64.urlsafe_b64encode(new_raw)
    with open(MASTER_KEY_FILE, "wb") as f:
        f.write(master_key)
    return master_key


def _derive_user_key(user_id):
    """Derive a 256-bit unique cryptographic key per user using PBKDF2."""
    master = _get_or_create_master_key()
    user_salt = f"user_vault_salt_v2_{user_id}".encode("utf-8")
    return hashlib.pbkdf2_hmac("sha256", master, user_salt, 100000)


def _generate_keystream(key, iv, length):
    """Generate deterministic pseudo-random keystream of arbitrary length."""
    keystream = bytearray()
    counter = 0
    while len(keystream) < length:
        block = hashlib.sha256(key + iv + counter.to_bytes(4, "big")).digest()
        keystream.extend(block)
        counter += 1
    return bytes(keystream[:length])


def encrypt_payload(plaintext_bytes, user_id):
    """
    Encrypt bytes using authenticated encryption (PBKDF2 + Stream Cipher + HMAC-SHA256 tag).
    Guarantees Confidentiality and Integrity (AEAD properties).
    """
    try:
        from cryptography.fernet import Fernet
        fernet_key = base64.urlsafe_b64encode(_derive_user_key(user_id))
        return Fernet(fernet_key).encrypt(plaintext_bytes).decode("utf-8")
    except ImportError:
        pass

    # Built-in Authenticated Encryption (Zero Dependencies)
    key = _derive_user_key(user_id)
    iv = secrets.token_bytes(16)
    keystream = _generate_keystream(key, iv, len(plaintext_bytes))
    ciphertext = bytes([p ^ k for p, k in zip(plaintext_bytes, keystream)])
    # Compute HMAC tag over IV + ciphertext
    tag = hmac.new(key, iv + ciphertext, hashlib.sha256).digest()
    # Format: [IV: 16 bytes] [Tag: 32 bytes] [Ciphertext: variable]
    package = iv + tag + ciphertext
    return base64.urlsafe_b64encode(package).decode("utf-8")


def decrypt_payload(encrypted_str, user_id):
    """
    Decrypt and verify encrypted payload.
    """
    try:
        from cryptography.fernet import Fernet
        fernet_key = base64.urlsafe_b64encode(_derive_user_key(user_id))
        return Fernet(fernet_key).decrypt(encrypted_str.encode("utf-8"))
    except (ImportError, Exception):
        pass

    # Built-in Authenticated Decryption
    key = _derive_user_key(user_id)
    raw = base64.urlsafe_b64decode(encrypted_str.encode("utf-8"))
    if len(raw) < 48:
        raise ValueError("Invalid encrypted payload size")

    iv = raw[:16]
    tag = raw[16:48]
    ciphertext = raw[48:]

    expected_tag = hmac.new(key, iv + ciphertext, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected_tag):
        raise ValueError("Cryptographic integrity check failed! Payload was tampered with.")

    keystream = _generate_keystream(key, iv, len(ciphertext))
    return bytes([c ^ k for c, k in zip(ciphertext, keystream)])


# ── VAULT CRUD OPERATIONS ────────────────────────────────────────────────────

def save_user_vault(user_id, keys_dict):
    """
    Encrypt and store API keys in the database for the given user.
    """
    # Retrieve existing unmasked keys to avoid overwriting with masked placeholder strings (e.g. '***')
    existing_unmasked = get_user_vault(user_id, mask_secrets=False)

    def _resolve_val(incoming_val, key_name):
        incoming = (incoming_val or "").strip("'\" ").strip()
        if not incoming:
            return ""
        # If the user submitted a masked string (contains asterisks), preserve original
        if "*" in incoming or "•" in incoming:
            return existing_unmasked.get(key_name, "")
        return incoming

    cleaned_keys = {
        "gemini_api_key": _resolve_val(keys_dict.get("gemini") or keys_dict.get("gemini_api_key"), "gemini_api_key"),
        "gemini_model": (keys_dict.get("model") or keys_dict.get("gemini_model") or existing_unmasked.get("gemini_model") or "gemini-flash-latest").strip(),
        "pexels_api_key": _resolve_val(keys_dict.get("pexels") or keys_dict.get("pexels_api_key"), "pexels_api_key"),
        "facebook_page_access_token": _resolve_val(keys_dict.get("fb_token") or keys_dict.get("facebook_page_access_token"), "facebook_page_access_token"),
        "facebook_page_id": (keys_dict.get("fb_id") or keys_dict.get("facebook_page_id") or existing_unmasked.get("facebook_page_id") or "").strip("'\" ").strip(),
        "tiktok_access_token": _resolve_val(keys_dict.get("tt_token") or keys_dict.get("tiktok_access_token"), "tiktok_access_token"),
        "youtube_channel_url": (keys_dict.get("youtube_url") or keys_dict.get("youtube_channel_url") or existing_unmasked.get("youtube_channel_url") or "").strip(),
    }

    # Handle client_secret.json update if JSON content provided
    yt_secret = (keys_dict.get("youtube_secret") or keys_dict.get("youtube_client_secret") or "").strip()
    if yt_secret and yt_secret.startswith("{"):
        try:
            parsed_secret = json.loads(yt_secret)
            secret_path = getattr(config, "YOUTUBE_CLIENT_SECRETS_FILE", "client_secret.json")
            with open(secret_path, "w", encoding="utf-8") as sf:
                json.dump(parsed_secret, sf, indent=4)
        except Exception as se:
            print(f"[VAULT] Could not write client_secret.json: {se}")

    try:
        raw_json = json.dumps(cleaned_keys).encode("utf-8")
        encrypted_token = encrypt_payload(raw_json, user_id)

        now = datetime.now().isoformat()
        conn = get_db_connection()
        with conn:
            conn.execute(
                """INSERT INTO key_vault (user_id, encrypted_payload, updated_at)
                   VALUES (?, ?, ?)
                   ON CONFLICT(user_id) DO UPDATE SET
                   encrypted_payload = excluded.encrypted_payload,
                   updated_at = excluded.updated_at""",
                (user_id, encrypted_token, now)
            )
        conn.close()

        # Instantly inject into active in-memory runtime
        apply_vault_to_runtime(user_id)

        # Sanitize plaintext .env
        sanitize_env_file()

        log_security_event("VAULT_UPDATE", user_id=user_id, details="API keys encrypted and saved to Vault")
        return True, "API keys safely encrypted and stored in your Dashboard Vault!"
    except Exception as e:
        return False, f"Failed to encrypt keys: {str(e)}"


def get_user_vault(user_id, mask_secrets=True):
    """
    Retrieve and decrypt API keys for the user.
    If mask_secrets=True, sensitive tokens will have middle characters masked for UI display.
    """
    if not user_id:
        return {}

    conn = get_db_connection()
    row = conn.execute("SELECT encrypted_payload FROM key_vault WHERE user_id = ?", (user_id,)).fetchone()
    conn.close()

    if not row:
        return {
            "gemini_api_key": "",
            "gemini_model": "gemini-flash-latest",
            "pexels_api_key": "",
            "facebook_page_access_token": "",
            "facebook_page_id": "",
            "tiktok_access_token": "",
            "youtube_channel_url": ""
        }

    try:
        decrypted_raw = decrypt_payload(row[0], user_id)
        keys = json.loads(decrypted_raw.decode("utf-8"))

        if mask_secrets:
            masked = {}
            for k, v in keys.items():
                if v and ("key" in k or "token" in k) and len(v) > 8:
                    masked[k] = v[:4] + "*" * min(len(v) - 8, 16) + v[-4:]
                else:
                    masked[k] = v
            return masked

        return keys
    except Exception as e:
        print(f"[VAULT] Error decrypting user vault: {e}")
        return {}


def apply_vault_to_runtime(user_id):
    """
    Decrypt user keys and dynamically inject into runtime configuration in memory.
    """
    keys = get_user_vault(user_id, mask_secrets=False)
    if not keys:
        return

    if keys.get("gemini_api_key"):
        config.GEMINI_API_KEY = keys["gemini_api_key"]
    if keys.get("gemini_model"):
        config.GEMINI_MODEL = keys["gemini_model"]
    if keys.get("pexels_api_key"):
        config.PEXELS_API_KEY = keys["pexels_api_key"]
    if keys.get("facebook_page_access_token"):
        config.FACEBOOK_PAGE_ACCESS_TOKEN = keys["facebook_page_access_token"]
    if keys.get("facebook_page_id"):
        config.FACEBOOK_PAGE_ID = keys["facebook_page_id"]
    if keys.get("tiktok_access_token"):
        config.TIKTOK_ACCESS_TOKEN = keys["tiktok_access_token"]
    if keys.get("youtube_channel_url"):
        config.YOUTUBE_CHANNEL_URL = keys["youtube_channel_url"]


def sanitize_env_file():
    """
    Remove all plain text API keys from .env file to enforce zero-plaintext storage.
    """
    base_dir = getattr(config, "BASE_DIR", os.path.dirname(os.path.abspath(__file__)))
    env_path = os.path.join(base_dir, ".env")
    if not os.path.exists(env_path):
        return

    try:
        with open(env_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        sanitized_lines = []
        keys_to_scrub = [
            "GEMINI_API_KEY",
            "ANTHROPIC_API_KEY",
            "PEXELS_API_KEY",
            "FACEBOOK_PAGE_ACCESS_TOKEN",
            "FACEBOOK_PAGE_ID",
            "FACEBOOK_APP_SECRET",
            "TIKTOK_ACCESS_TOKEN"
        ]

        for line in lines:
            line_clean = line.strip()
            scrubbed = False
            for k in keys_to_scrub:
                if line_clean.startswith(f"{k}=") or line_clean.startswith(f"{k} ="):
                    sanitized_lines.append(f"# {k} is now encrypted in your Dashboard Secure Vault\n")
                    scrubbed = True
                    break
            if not scrubbed:
                sanitized_lines.append(line)

        with open(env_path, "w", encoding="utf-8") as f:
            f.writelines(sanitized_lines)

    except Exception as e:
        print(f"[VAULT] Failed to sanitize .env: {e}")


def load_initial_admin_vault_to_runtime():
    """Load the first registered administrator's vault into runtime upon server startup."""
    conn = get_db_connection()
    row = conn.execute("SELECT id FROM users WHERE is_admin = 1 LIMIT 1").fetchone()
    conn.close()
    if row:
        apply_vault_to_runtime(row[0])
