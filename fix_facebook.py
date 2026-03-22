"""
fix_facebook.py
===============
Run this ONCE to diagnose and fix your Facebook Page connection.
It will show you exactly which Page ID to use.

Run: python fix_facebook.py
"""

import requests
import config

def check_facebook_token():
    token = config.FACEBOOK_PAGE_ACCESS_TOKEN
    
    if not token or token == "YOUR_KEY_HERE":
        print("❌ FACEBOOK_PAGE_ACCESS_TOKEN is not set in your .env file")
        print("\nHow to get it:")
        print("1. Go to: https://developers.facebook.com/tools/explorer/")
        print("2. Select your App at the top")
        print("3. Click 'Get User Access Token'")
        print("4. Check these permissions:")
        print("   ✅ pages_manage_posts")
        print("   ✅ pages_read_engagement")
        print("   ✅ pages_show_list")
        print("5. Click 'Generate Access Token'")
        print("6. Copy it into your .env file")
        return

    print(f"✅ Token found (first 20 chars): {token[:20]}...")
    print("\nChecking token validity...")

    # Check token info
    debug_resp = requests.get(
        "https://graph.facebook.com/debug_token",
        params={
            "input_token": token,
            "access_token": token  # use same token for simple check
        }
    )
    
    if debug_resp.status_code == 200:
        info = debug_resp.json().get("data", {})
        valid = info.get("is_valid", False)
        expires = info.get("expires_at", 0)
        scopes = info.get("scopes", [])
        
        if valid:
            print(f"✅ Token is VALID")
            print(f"   Permissions: {', '.join(scopes)}")
            
            needed = {"pages_manage_posts", "pages_read_engagement"}
            missing = needed - set(scopes)
            if missing:
                print(f"\n⚠️  Missing permissions: {missing}")
                print("   Regenerate your token with those permissions checked")
        else:
            print("❌ Token is INVALID or EXPIRED")
            print("   Go to https://developers.facebook.com/tools/explorer/ and regenerate it")
            return
    
    # Fetch the pages this token can manage
    print("\n--- Your Facebook Pages ---")
    pages_resp = requests.get(
        "https://graph.facebook.com/v19.0/me/accounts",
        params={"access_token": token}
    )
    
    if pages_resp.status_code == 200:
        pages = pages_resp.json().get("data", [])
        
        if not pages:
            print("❌ No Facebook Pages found with this token.")
            print("   Make sure you selected a PAGE (not personal account) in the Explorer")
            return
        
        print(f"✅ Found {len(pages)} page(s):\n")
        for page in pages:
            print(f"  Page Name: {page.get('name')}")
            print(f"  Page ID:   {page.get('id')}")
            print(f"  Category:  {page.get('category', 'N/A')}")
            print(f"  Token:     {page.get('access_token', '')[:30]}...")
            print()
        
        print("📋 ACTION: Copy the Page ID above into your .env file:")
        print(f"   FACEBOOK_PAGE_ID={pages[0].get('id')}")
        print("\nAlso update FACEBOOK_PAGE_ACCESS_TOKEN with the Page Token above")
        print("(the Page Token, not the User Token — they are different!)")
        
    else:
        print(f"❌ Could not fetch pages: {pages_resp.status_code}")
        print(pages_resp.text)


if __name__ == "__main__":
    print("=" * 50)
    print("FACEBOOK PAGE DIAGNOSTIC TOOL")
    print("=" * 50 + "\n")
    check_facebook_token()
