"""
tiktok_auth_helper.py
=====================
Automated TikTok OAuth Token Generator & Vault Injector.
Supports https:// Redirect URIs required by TikTok Developer Portal.

Usage:
  python tiktok_auth_helper.py
"""

import os
import sys
import json
import urllib.parse
import webbrowser
import requests
from auth_engine import get_db_connection
from vault_manager import get_user_vault, save_user_vault

# TikTok strictly enforces public https:// domains
REDIRECT_URI = "https://example.com/callback"


def exchange_code_for_token(client_key, client_secret, code, redirect_uri=REDIRECT_URI):
    """Exchange auth code for TikTok user access token."""
    url = "https://open.tiktokapis.com/v2/oauth/token/"
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    data = {
        "client_key": client_key,
        "client_secret": client_secret,
        "code": code,
        "grant_type": "authorization_code",
        "redirect_uri": redirect_uri
    }

    try:
        response = requests.post(url, headers=headers, data=data, timeout=30)
        res_json = response.json()
        if "data" in res_json and "access_token" in res_json["data"]:
            return True, res_json["data"]
        else:
            err_msg = res_json.get("error_description") or res_json.get("message") or response.text
            return False, err_msg
    except Exception as e:
        return False, str(e)


def extract_code_from_input(user_input):
    """Extract code from either raw code or full redirected URL."""
    user_input = user_input.strip()
    if "code=" in user_input:
        parsed = urllib.parse.urlparse(user_input)
        qs = urllib.parse.parse_qs(parsed.query)
        if "code" in qs:
            return qs["code"][0]
        # In case query part didn't parse properly
        parts = user_input.split("code=", 1)[1]
        code = parts.split("&")[0].split("#")[0].strip()
        return code
    return user_input


def main():
    print("=" * 68)
    print("🎵 TIKTOK ACCESS TOKEN GENERATOR & VAULT INJECTOR")
    print("=" * 68)

    client_key = None
    client_secret = None

    for i, arg in enumerate(sys.argv):
        if arg == "--client-key" and i + 1 < len(sys.argv):
            client_key = sys.argv[i + 1]
        elif arg == "--client-secret" and i + 1 < len(sys.argv):
            client_secret = sys.argv[i + 1]

    if not client_key:
        client_key = input("\n1️⃣  Enter your TikTok Client Key (App ID): ").strip()
    if not client_secret:
        client_secret = input("2️⃣  Enter your TikTok Client Secret: ").strip()

    if not client_key or not client_secret:
        print("\n❌ Error: Client Key and Client Secret are required.")
        sys.exit(1)

    # Scopes for Content Posting
    scopes = "user.info.basic,video.upload,video.publish"
    encoded_redirect = urllib.parse.quote(REDIRECT_URI, safe="")
    
    auth_url = (
        f"https://www.tiktok.com/v2/auth/authorize/"
        f"?client_key={client_key}"
        f"&scope={scopes}"
        f"&response_type=code"
        f"&redirect_uri={encoded_redirect}"
    )

    print("\n" + "-" * 68)
    print("📌 STEP 1: SET REDIRECT URI IN TIKTOK DEVELOPER PORTAL")
    print("   In your TikTok App under Redirect URI / Callback URL, enter:")
    print(f"   👉  {REDIRECT_URI}")
    print("   (Click 'Save Changes' in the portal)")
    print("-" * 68)

    print("\n📌 STEP 2: AUTHORIZE IN BROWSER")
    print("Opening authorization link in your browser...")
    print(f"\nIf browser does not open automatically, copy & open this link:\n{auth_url}\n")

    try:
        webbrowser.open(auth_url)
    except Exception:
        pass

    print("-" * 68)
    print("📌 STEP 3: COPY REDIRECTED URL")
    print("1. Click 'Authorize' in TikTok.")
    print("2. The browser will redirect to: https://localhost/?code=XXXXX...")
    print("   (Note: Even if it says 'This site can't be reached', that is normal!)")
    print("3. Copy the FULL URL from your browser's address bar.")
    print("-" * 68)

    redirect_input = input("\n👉 Paste the full redirected URL (or code) here: ").strip()
    auth_code = extract_code_from_input(redirect_input)

    if not auth_code:
        print("❌ Error: No authorization code was found in the input.")
        sys.exit(1)

    print(f"\n⏳ Extracted code: {auth_code[:12]}...")
    print("🔄 Exchanging code for TikTok Access Token...")

    ok, token_data = exchange_code_for_token(client_key, client_secret, auth_code, REDIRECT_URI)
    if ok:
        access_token = token_data.get("access_token")
        refresh_token = token_data.get("refresh_token")
        expires_in = token_data.get("expires_in", 86400)

        print("\n" + "=" * 68)
        print("🎉 SUCCESS! TIKTOK ACCESS TOKEN GENERATED:")
        print(f"Access Token:  {access_token}")
        print(f"Expires In:    {expires_in} seconds ({int(expires_in/3600)} hours)")
        print("=" * 68)

        # Save directly to Admin vault
        conn = get_db_connection()
        admin_row = conn.execute("SELECT id FROM users WHERE is_admin = 1 LIMIT 1").fetchone()
        conn.close()

        if admin_row:
            admin_id = admin_row[0]
            current_keys = get_user_vault(admin_id, mask_secrets=False)
            current_keys["tt_token"] = access_token
            ok_save, msg_save = save_user_vault(admin_id, current_keys)
            if ok_save:
                print("🔒 Access token has been automatically encrypted & saved into your Dashboard Vault!")
            else:
                print(f"⚠️ Could not auto-save to vault: {msg_save}. Please paste manually into Dashboard.")
        else:
            print("💡 Paste this token into Dashboard ➔ 🔑 API Vault ➔ TikTok Access Token.")

    else:
        print(f"\n❌ Failed to exchange code for token: {token_data}")
        print("\nTroubleshooting Tips:")
        print(f"1. Make sure '{REDIRECT_URI}' is saved under Redirect URI in your TikTok app.")
        print("2. Ensure 'Content Posting API' (or Direct Post) is added under Products.")
        print("3. Check that your Client Key and Client Secret are exact.")


if __name__ == "__main__":
    main()
