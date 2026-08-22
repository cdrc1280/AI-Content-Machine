# 🤖 AI Content Machine — Complete Setup & Operation Guide

Welcome to the modernized **AI Content Machine (Google Flow & Secure Encrypted Vault Edition)**.
This automated system creates high-retention faceless videos with voiceovers, subtitles, cinematic color grading, stock footage, and auto-posts them to **YouTube, Facebook, and TikTok**.

---

## 🌟 Key Features
- **Multi-Layer Authentication & Security**: PBKDF2-HMAC-SHA256 password hashing (200k iterations), brute-force lockout guard, and audit logging.
- **Zero-Plaintext Encrypted Key Vault**: API keys are encrypted with AES-128/256 into an isolated SQLite vault and never stored in plaintext `.env`.
- **Interactive Web Dashboard (`http://localhost:8765`)**: Studio control, custom prompt/niche input, live console logs, and analytics.
- **Google Flow / Gemini AI Engine**: Fast, ultra-cost-effective script generation with anti-AI-slop writing rules.
- **Anti-AI Detection Guard**: Container metadata sanitization (stripping synthetic FFmpeg tags) and analog texture variations.
- **Multi-Clip Assembly & Animated Subtitles**: Word-by-word synced animated captions with custom color accents and audio ducking.
- **Zero-Storage Auto-Cleanup**: Automatically deletes heavy video/audio scratch files immediately after uploading to keep your disk clean.
- **Multi-Platform Distribution**: YouTube (Landscape + Shorts), Facebook (Page + Reels), TikTok FYP.

---

# PART 1: QUICK START (SECURE DASHBOARD)

### 1. Start the Dashboard:
```powershell
python dashboard.py
```
Your browser will automatically open: **`http://localhost:8765`**

### 2. Administrator Sign-In:
1. When you launch the dashboard, log in with your primary Administrator account:
   - **Username**: `admin`
   - **Password**: `Admin@2026`
2. Click **`🔐 Sign In to Studio`**.
3. *(Optional)* Go to the **"🛡️ Security"** tab to change your password or create authorized team accounts.

### 3. Enter Your API Keys in the Encrypted Vault:
1. Go to the **"🔑 API Vault"** tab in the dashboard.
2. Enter your **Google Gemini API Key** and **Pexels API Key**.
3. Click **`🔐 Encrypt & Save to Vault`**.
4. The system encrypts your keys using military-grade AES encryption and loads them into runtime memory. Your `.env` file remains completely clean of plaintext keys!

---

# PART 2: STUDIO CONTROLS & GENERATION

1. **Enter Prompt/Niche**: In the **"🚀 Studio"** tab, type any topic (e.g., *"5 Ancient Secrets Scientists Still Cannot Explain"*) or click a quick inspiration chip.
2. **Select Quantity**: 1, 2, 3, or 5 videos.
3. **Select Duration**: 30s (Shorts/Reels), 60s (Standard Viral), or 90s (Extended Story).
4. **Choose Mode**:
   - Click **`✨ Generate & Auto-Post`** to create and distribute everywhere.
   - Click **`🧪 Test Run`** to render locally without uploading (Dry-Run mode).
5. Watch the **Real-Time Execution Console** as your video is generated!

---

# PART 3: GETTING YOUR API KEYS

### 1. Google Flow / Gemini API (PRIMARY SCRIPT ENGINE) — FREE
1. Go to: [https://aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey)
2. Sign in with your Google account.
3. Click **"Create API Key"**.
4. Copy your API key (starts with `AIzaSy...` or `AQ...`).
5. Paste it in your Dashboard **"🔑 API Vault"** tab and click **"Encrypt & Save to Vault"**.

---

### 2. Pexels API (FREE STOCK FOOTAGE) — FREE
1. Go to: [https://www.pexels.com/api/](https://www.pexels.com/api/)
2. Sign up for a free account.
3. Copy your API key into your Dashboard **"🔑 API Vault"**.

---

### 3. YouTube API (AUTO-UPLOADING)
1. Go to Google Cloud Console: [https://console.cloud.google.com/](https://console.cloud.google.com/)
2. Enable **"YouTube Data API v3"**.
3. Create OAuth 2.0 Desktop credentials and save as **`client_secret.json`** in your project root.
4. The first upload will prompt you once to authorize your channel.

---

### 4. Facebook Page API (AUTO-POSTING & REELS)
1. Go to: [https://developers.facebook.com/tools/explorer/](https://developers.facebook.com/tools/explorer/)
2. Generate a User Token with permissions: `pages_manage_posts`, `pages_read_engagement`, `pages_show_list`.
3. Run the automated token exchange tool:
   ```powershell
   python token_manager.py --setup YOUR_TOKEN_HERE
   ```
4. Paste the resulting Page Token and Page ID into your Dashboard **"🔑 API Vault"**.

---

# PART 4: SECURITY & ZERO-STORAGE SPECIFICATIONS

- **Password Hashing**: PBKDF2 with HMAC-SHA256, 200,000 iterations, 32-byte cryptographic random salt per user.
- **Brute-Force Guard**: 5 consecutive failed logins triggers a 15-minute account lockout.
- **Session Tokens**: 256-bit URL-safe cryptographic tokens with sliding 7-day expiration.
- **Audit Logs**: All login attempts, failed attempts, and vault updates are logged in the **"🛡️ Security"** tab.
- **Zero-Storage Mode**: Stock clips and scratch renders are automatically purged upon upload so your disk never fills up.
