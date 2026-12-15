# Library: what videos are made with

**Why:** looks and voices are reused, and everything has a license or a consent record.
**UI:** Library. **Code:** `backend/app/modules/{looks,voices,licenses}`, `frontend/src/features/library`.

## Rules
- Art styles are described by traits. Names of artists, studios and their characters are refused (`looks/schemas.SIGNATURE_LOOK`).
- A narrator is an invented character, drawn once per art style. Changing the style draws its preview and narrators again (`looks/store.change_art_style`).
- Another person's voice needs their signed consent, every voice needs a recording (`voices/store.cloning_block`). Files are encrypted; each step is in the audit trail.
- Music without a saved license is never used (`licenses/store.require_license`).

## Traps
- No cloning service is connected. `voices/store.start_clone` is where one goes.
- Claude draws vector art only. Another generator implements `looks/artist.Artist`.

Tests: `backend/tests/test_assets.py`.
