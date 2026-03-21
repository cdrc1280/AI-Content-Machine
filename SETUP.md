# 🤖 AI Content Machine — Complete Setup Guide
# For complete beginners — follow every step in order!

---

## WHAT YOU'LL BUILD
An automated system that:
✅ Finds trending topics every day
✅ Writes scripts using AI
✅ Creates videos with voiceover + stock footage
✅ Uploads to YouTube, Facebook, and TikTok automatically
✅ Earns money through ads/monetization
✅ Runs while you sleep

---

## ESTIMATED SETUP TIME: 2-3 hours (one time only)
## MONTHLY COST: $0 (free) to $10/month for a server

---

# PART 1: INSTALL REQUIRED SOFTWARE

## Step 1: Install Python 3.11+
1. Go to: https://www.python.org/downloads/
2. Click "Download Python 3.11.x"
3. Run the installer
4. ✅ IMPORTANT: Check "Add Python to PATH" during installation
5. Open a terminal (Command Prompt on Windows, Terminal on Mac/Linux)
6. Type: `python --version`
7. You should see: Python 3.11.x

## Step 2: Install FFmpeg (required for video processing)
### Windows:
1. Go to: https://github.com/BtbN/FFmpeg-Builds/releases
2. Download: ffmpeg-master-latest-win64-gpl.zip
3. Extract it to C:\ffmpeg
4. Add C:\ffmpeg\bin to your PATH:
   - Search "Environment Variables" in Windows
   - Edit PATH → Add C:\ffmpeg\bin
5. Test: Open Command Prompt, type `ffmpeg -version`

### Mac:
1. Install Homebrew first: https://brew.sh/
2. Run: `brew install ffmpeg`

### Linux (Ubuntu/Debian):
1. Run: `sudo apt-get install ffmpeg`

## Step 3: Download this project
If you have Git: `git clone <your-repo-url>`
Or just: Create a folder and put all these files in it.

## Step 4: Install Python libraries
Open terminal in the project folder and run:
```
pip install -r requirements.txt
```
This installs everything. Wait 2-5 minutes.

---

# PART 2: GET YOUR API KEYS

You need to sign up for these services (all free).

## API Key 1: Anthropic (Claude AI) - FOR SCRIPT WRITING
1. Go to: https://console.anthropic.com/
2. Sign up for a free account
3. Go to "API Keys" section
4. Click "Create Key"
5. Copy the key (starts with "sk-ant-...")
6. You get $5 free credits to start (enough for ~500 videos!)

## API Key 2: Pexels - FOR FREE STOCK VIDEOS
1. Go to: https://www.pexels.com/api/
2. Click "Get Started"
3. Create a free account
4. Click "Your API Key"
5. Copy your API key
6. FREE forever — no limits for reasonable use

## API Key 3: YouTube - FOR AUTO UPLOADING
This is the most complex one. Follow carefully:

1. Go to: https://console.cloud.google.com/
2. Sign in with your Google account
3. Create a new project:
   - Click "Select a project" at top
   - Click "New Project"
   - Name it: "AI Content Machine"
   - Click "Create"

4. Enable YouTube API:
   - Go to "APIs & Services" → "Library"
   - Search "YouTube Data API v3"
   - Click it → Click "Enable"

5. Create OAuth credentials:
   - Go to "APIs & Services" → "Credentials"
   - Click "Create Credentials" → "OAuth client ID"
   - If prompted, configure consent screen:
     * User type: External
     * App name: AI Content Machine
     * Save and continue
   - Application type: "Desktop app"
   - Name: "AI Content Machine"
   - Click "Create"

6. Download the credentials:
   - Click the download button (⬇️) next to your credential
   - Save the file as: client_secret.json
   - Put it in your project folder

7. First time running YouTube upload:
   - A browser will open asking you to authorize
   - Log in with the Google account that owns your YouTube channel
   - Click "Allow"
   - Done! The token is saved for future runs.

## API Key 4: Facebook Page - FOR AUTO POSTING
1. Go to: https://developers.facebook.com/
2. Click "My Apps" → "Create App"
3. Choose "Business" → Continue
4. Name your app → Create

5. Get your Page Access Token:
   - Go to: https://developers.facebook.com/tools/explorer/
   - Select your app
   - Select your Facebook Page (not personal account)
   - Click "Add a Permission"
   - Add: pages_manage_posts, pages_read_engagement, pages_show_list
   - Click "Generate Access Token"
   - Authorize with Facebook
   - Copy the token

6. Get Long-Lived Token (IMPORTANT - regular tokens expire in 1 hour!):
   In your browser, go to this URL (replace YOUR_APP_ID, YOUR_APP_SECRET, SHORT_TOKEN):
   ```
   https://graph.facebook.com/oauth/access_token
   ?grant_type=fb_exchange_token
   &client_id=YOUR_APP_ID
   &client_secret=YOUR_APP_SECRET
   &fb_exchange_token=SHORT_TOKEN
   ```
   This gives you a 60-day token. Repeat every 60 days.

   Your Page ID: 61578609004108 (already in your .env.example)

## API Key 5: TikTok
1. Go to: https://developers.tiktok.com/
2. Sign in with your TikTok account
3. Go to "My Apps" → "Create App"
4. Fill in app details
5. Under "Products", apply for "Content Posting API"
6. Wait 1-3 business days for approval
7. Once approved, go to your app → "Manage" → get your access token

---

# PART 3: CONFIGURE YOUR .env FILE

1. Copy .env.example and rename it to just: .env
2. Open .env in any text editor (Notepad, VS Code, etc.)
3. Replace each "YOUR_KEY_HERE" with your actual keys from Part 2
4. Save the file

Your .env should look like:
```
ANTHROPIC_API_KEY=sk-ant-api03-xxxxxxxxxxxx
PEXELS_API_KEY=xxxxxxxxxxxxxxxxxxxxxx
FACEBOOK_PAGE_ACCESS_TOKEN=EAAxxxxxxxxxx
FACEBOOK_PAGE_ID=61578609004108
TIKTOK_ACCESS_TOKEN=xxxxxxxxxx
```

---

# PART 4: TEST EACH COMPONENT

Before running everything, test each piece:

## Test 1: Trend Finder
```
python trend_finder.py
```
Expected: Shows 10+ trending topics and picks one

## Test 2: Script Generator
```
python script_generator.py
```
Expected: Shows a full 6-scene script

## Test 3: Voice Generator
```
python tts_engine.py
```
Expected: Creates output/audio/test_narration.mp3
Play this file to hear the AI voice!

## Test 4: Media Fetcher
```
python media_fetcher.py
```
Expected: Downloads a stock video to output/images/

## Test 5: Full Run (no upload)
```
python main.py --dry-run
```
Expected: Creates complete video files in output/videos/
Watch these videos to make sure they look good!

## Test 6: Full Run with Upload
```
python main.py
```
Expected: Creates videos AND uploads to all platforms

---

# PART 5: AUTOMATE IT

## Option A: Run on your computer (free)
```
python scheduler.py
```
Keep this terminal open. It will run every day at 9 AM.

## Option B: Run on a cheap VPS server (~$5/month)
This is better because your computer doesn't need to be on.

1. Get a server from DigitalOcean: https://www.digitalocean.com/
   - Choose the $5/month droplet (Ubuntu 22.04)
   
2. Upload your project files:
   ```
   scp -r ai-content-machine/ root@YOUR_SERVER_IP:~/
   ```

3. SSH into your server:
   ```
   ssh root@YOUR_SERVER_IP
   ```

4. Install everything:
   ```
   cd ai-content-machine
   sudo apt-get update
   sudo apt-get install ffmpeg python3-pip
   pip install -r requirements.txt
   ```

5. Run with screen (stays running after you disconnect):
   ```
   screen -S content-machine
   python scheduler.py
   ```
   Press Ctrl+A then D to detach. It keeps running!

## Option C: GitHub Actions (FREE cloud automation)
1. Push your code to a GitHub repository
2. Add your API keys as GitHub Secrets:
   - Go to your repo → Settings → Secrets → Actions
   - Add each key from your .env file
3. Create the file .github/workflows/daily_video.yml
4. Copy the YAML content by running: `python scheduler.py --github-yaml`
5. Commit and push
6. GitHub will run your video machine for FREE every day!

---

# PART 6: MONETIZATION

## YouTube Monetization
Requirements: 1,000 subscribers + 4,000 watch hours
Timeline: Usually 3-6 months with daily uploads
Earnings: $1-$5 per 1,000 views (varies by niche)

To qualify faster:
- Upload daily (the scheduler handles this automatically)
- Use trending topics (the trend finder handles this)
- Enable chapters, end screens, and cards in YouTube Studio

## Facebook Page Monetization  
Requirements: 10,000 followers + 30,000 1-minute views in last 60 days
Or: Turn on In-Stream ads once you have 5,000 followers

## TikTok Creator Fund
Requirements: 10,000 followers + 100,000 views in 30 days
Apply at: TikTok App → Creator Tools → TikTok Creator Fund

---

# FREQUENTLY ASKED QUESTIONS

Q: Is AI-generated content allowed on YouTube?
A: Yes! YouTube allows AI content as long as you disclose it.
   Add "AI-generated content" in your video description.

Q: Will the videos get copyright strikes?
A: No — all stock footage from Pexels is royalty-free for commercial use.
   The voiceover is generated (not copyrighted).

Q: How much can I earn?
A: Realistic numbers:
   - 30 days: 30 videos uploaded, minimal views
   - 90 days: Could hit 1,000 subscribers
   - 6 months: $50-$500/month depending on views
   - 1 year: $200-$2,000+/month if you stick with it

Q: What if a step fails?
A: Each module can be tested individually. Check the error message and 
   make sure your .env keys are correct.

Q: Can I change the voice?
A: Yes! Edit config.py and change DEFAULT_VOICE.
   Available options are listed in the TTS_VOICES dictionary.

Q: Can I upload only to one platform?
A: Yes! Comment out the platforms you don't want in uploader.py

---

# NEED HELP?
If something isn't working:
1. Check that all API keys in .env are correct
2. Run the individual test for the failing component
3. Read the error message carefully — it usually tells you what's wrong
4. Make sure FFmpeg is installed: type `ffmpeg -version` in terminal

Good luck! Once it's set up, you'll be earning while you sleep. 🚀
