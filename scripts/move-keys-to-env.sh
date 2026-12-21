#!/usr/bin/env bash
# One time: moves keys saved in the studio by older versions into .env, then deletes the saved copies.
# Never prints a value. A key that .env already has is kept as it is there.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] || { echo "No .env here. Copy .env.example to .env first."; exit 1; }

in_studio() { docker compose run --rm -T --no-deps --entrypoint python api - "$@"; }

found="$(in_studio <<'PY'
import sys

from app.modules.connections.vault import _fernet
from app.shared.db import connect

NAMES = """pexels_api_key pixabay_api_key youtube_client_id youtube_client_secret facebook_app_id facebook_app_secret
facebook_page_id tiktok_client_key tiktok_client_secret tiktok_redirect_uri telegram_bot_token""".split()
with connect() as conn:
    saved = dict(conn.execute("SELECT name, ciphertext FROM secrets").fetchall())
for name in NAMES:
    if name in saved:
        value = _fernet().decrypt(saved[name].encode()).decode()
        if "\n" in value or "\r" in value:
            print(f"skipped {name.upper()}: it has a line break. Copy it into .env by hand.", file=sys.stderr)
            continue
        quoted = value.replace("'", "\\'")
        print(f"{name.upper()}='{quoted}'")
PY
)"
[ -n "$found" ] || { echo "No saved keys to move."; exit 0; }

safe=()

umask 077
[ -z "$(tail -c 1 .env)" ] || echo >> .env
while IFS= read -r line; do
    name="${line%%=*}"
    if grep -qE "^$name=.+" .env; then
        echo "kept   $name (already in .env)"
        safe+=("$name")
    else
        sed -i "/^$name=\$/d" .env
        printf '%s\n' "$line" >> .env
        echo "moved  $name"
        safe+=("$name")
    fi
done <<<"$found"

# Deletes only what is now in .env. The Page ID stays: the studio saves it with the Page token.
in_studio "${safe[@]}" <<'PY'
import sys

from app.shared.db import connect

names = [n.lower() for n in sys.argv[1:] if n != "FACEBOOK_PAGE_ID"]
with connect() as conn:
    conn.executemany("DELETE FROM secrets WHERE name = ?", [(n,) for n in names])
PY
echo "Done. Now run: docker compose up -d --build"
