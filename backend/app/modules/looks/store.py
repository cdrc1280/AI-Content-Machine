"""Art styles, narrators and their drawings. A look is one stored drawing, so it never drifts."""

import sqlite3

from app.modules.content.schemas import Scene
from app.modules.costs.ledger import Account, charge_to
from app.modules.looks.artist import PREVIEW_SIZE, Artist, ClaudeArtist
from app.modules.looks.schemas import ArtStyle, ArtStyleForm, Avatar, AvatarForm, Drawing, DrawingStatus
from app.modules.looks.svg import without
from app.shared.clock import now_iso
from app.shared.db import connect, transaction
from app.shared.errors import NotFound, RuleViolation, StepFailed

D = DrawingStatus
artist: Artist = ClaudeArtist()
PREVIEW_SCENE = Scene(
    narration="A lighthouse keeper climbs the last stairs as a storm rolls in over the sea.",
    on_screen_text="",
    search_query="lighthouse keeper storm",
)
IN_USE = (
    "SELECT 1 FROM series WHERE {column} = :id UNION SELECT 1 FROM videos WHERE {column} = :id"
    " AND status IN ('queued', 'producing', 'needs_review') UNION SELECT 1 FROM batches"
    " WHERE {column} = :id AND status = 'queued'"
)


def list_art_styles() -> list[ArtStyle]:
    with connect() as conn:
        previews = _drawings(conn, "avatar_id IS NULL")
        rows = conn.execute("SELECT * FROM art_styles ORDER BY id").fetchall()
    by_style = {d.art_style_id: d for d in previews}
    return [
        ArtStyle(
            **ArtStyleForm.model_validate_json(r["body"]).model_dump(), id=r["id"], preview=by_style.get(r["id"])
        )
        for r in rows
    ]


def get_art_style(art_style_id: int) -> ArtStyleForm:
    with connect() as conn:
        row = conn.execute("SELECT body FROM art_styles WHERE id = ?", (art_style_id,)).fetchone()
    if row is None:
        raise NotFound("Art style not found")
    return ArtStyleForm.model_validate_json(row["body"])


def add_art_style(form: ArtStyleForm) -> int:
    with transaction() as conn:
        cursor = conn.execute(
            "INSERT INTO art_styles (body, updated_at) VALUES (?, ?)", (form.model_dump_json(), now_iso())
        )
        style_id = int(cursor.lastrowid or 0)
        _queue(conn, style_id)
    return style_id


def change_art_style(art_style_id: int, form: ArtStyleForm) -> None:
    """Everything drawn in this style is drawn again, narrators included, so nothing keeps the old look."""
    with transaction() as conn:
        changed = conn.execute(
            "UPDATE art_styles SET body = ?, updated_at = ? WHERE id = ?",
            (form.model_dump_json(), now_iso(), art_style_id),
        ).rowcount
        if not changed:
            raise NotFound("Art style not found")
        conn.execute(
            "UPDATE drawings SET status = ?, error = NULL, updated_at = ? WHERE art_style_id = ?",
            (D.QUEUED, now_iso(), art_style_id),
        )


def delete_art_style(art_style_id: int) -> None:
    with transaction() as conn:
        _require_unused(conn, "art_style_id", art_style_id)
        conn.execute("DELETE FROM art_styles WHERE id = ?", (art_style_id,))


def preview_art_style(art_style_id: int) -> None:
    get_art_style(art_style_id)
    with transaction() as conn:
        conn.execute("DELETE FROM drawings WHERE art_style_id = ? AND avatar_id IS NULL", (art_style_id,))
        _queue(conn, art_style_id)


def list_avatars() -> list[Avatar]:
    with connect() as conn:
        looks = _drawings(conn, "avatar_id IS NOT NULL")
        rows = conn.execute("SELECT * FROM avatars ORDER BY id").fetchall()
    return [
        Avatar(
            **AvatarForm.model_validate_json(r["body"]).model_dump(),
            id=r["id"],
            looks=[d for d in looks if d.avatar_id == r["id"]],
        )
        for r in rows
    ]


def add_avatar(form: AvatarForm) -> int:
    with connect() as conn:
        cursor = conn.execute(
            "INSERT INTO avatars (body, updated_at) VALUES (?, ?)", (form.model_dump_json(), now_iso())
        )
    return int(cursor.lastrowid or 0)


def change_avatar(avatar_id: int, form: AvatarForm) -> None:
    """Existing looks stay as they are: a running series keeps its narrator until the owner draws a new look."""
    with connect() as conn:
        changed = conn.execute(
            "UPDATE avatars SET body = ?, updated_at = ? WHERE id = ?",
            (form.model_dump_json(), now_iso(), avatar_id),
        ).rowcount
    if not changed:
        raise NotFound("Narrator not found")


def delete_avatar(avatar_id: int) -> None:
    with transaction() as conn:
        for look in conn.execute("SELECT id FROM drawings WHERE avatar_id = ?", (avatar_id,)).fetchall():
            _require_unused(conn, "avatar_look_id", look["id"])
        conn.execute("DELETE FROM avatars WHERE id = ?", (avatar_id,))


def draw_avatar(avatar_id: int, art_style_id: int) -> int:
    get_art_style(art_style_id)
    with transaction() as conn:
        row = conn.execute("SELECT body FROM avatars WHERE id = ?", (avatar_id,)).fetchone()
        if row is None:
            raise NotFound("Narrator not found")
        return _queue(conn, art_style_id, avatar_id, row["body"])


def delete_look(drawing_id: int) -> None:
    with transaction() as conn:
        _require_unused(conn, "avatar_look_id", drawing_id)
        conn.execute("DELETE FROM drawings WHERE id = ? AND avatar_id IS NOT NULL", (drawing_id,))


def drawing_svg(drawing_id: int) -> str:
    with connect() as conn:
        row = conn.execute("SELECT svg, avatar_id FROM drawings WHERE id = ?", (drawing_id,)).fetchone()
    if row is None or not row["svg"]:
        raise NotFound("This picture is not drawn yet")
    return without(row["svg"], "mouth-open") if row["avatar_id"] else str(row["svg"])


def avatar_frames(look_id: int) -> tuple[AvatarForm, str, str]:
    """The narrator as it was when drawn, with the mouth closed and open."""
    with connect() as conn:
        row = conn.execute("SELECT * FROM drawings WHERE id = ?", (look_id,)).fetchone()
    if row is None or row["status"] != D.DONE:
        raise StepFailed("The narrator's picture is not finished. Check it in the Library, then try again.")
    svg = row["svg"]
    return (
        AvatarForm.model_validate_json(row["avatar_body"]),
        without(svg, "mouth-open"),
        without(svg, "mouth-closed"),
    )


def require_look(conn: sqlite3.Connection, art_style_id: int | None, look_id: int | None) -> None:
    """A narrator appears only in the art style it was drawn in."""
    if art_style_id and not conn.execute("SELECT 1 FROM art_styles WHERE id = ?", (art_style_id,)).fetchone():
        raise NotFound("Art style not found")
    if not look_id:
        return
    row = conn.execute("SELECT * FROM drawings WHERE id = ? AND avatar_id IS NOT NULL", (look_id,)).fetchone()
    if row is None:
        raise NotFound("Narrator look not found")
    if row["art_style_id"] != art_style_id:
        raise RuleViolation("Draw this narrator in the chosen art style first")
    if row["status"] != D.DONE:
        raise RuleViolation("This narrator is still being drawn")


def draw_next() -> bool:
    """Draws one waiting picture. Runs in the worker."""
    with connect() as conn:
        row = conn.execute("SELECT * FROM drawings WHERE status = ? ORDER BY id LIMIT 1", (D.QUEUED,)).fetchone()
    if row is None:
        return False
    style = get_art_style(row["art_style_id"])
    svg, error = row["svg"], None
    try:
        with charge_to(Account()):
            if row["avatar_id"]:
                svg = artist.avatar(AvatarForm.model_validate_json(row["avatar_body"]), style)
            else:
                svg = artist.scene(PREVIEW_SCENE, style, PREVIEW_SIZE, "")
    except StepFailed as e:
        error = str(e)
    with connect() as conn:
        # Only if the style was not edited while Claude was drawing; otherwise it stays queued and is drawn again.
        conn.execute(
            "UPDATE drawings SET status = ?, svg = ?, error = ?, updated_at = ? WHERE id = ? AND updated_at = ?",
            (D.FAILED if error else D.DONE, svg, error, now_iso(), row["id"], row["updated_at"]),
        )
    return True


def _queue(conn: sqlite3.Connection, style_id: int, avatar_id: int | None = None, body: str | None = None) -> int:
    cursor = conn.execute(
        "INSERT INTO drawings (art_style_id, avatar_id, avatar_body, updated_at) VALUES (?, ?, ?, ?)",
        (style_id, avatar_id, body, now_iso()),
    )
    return int(cursor.lastrowid or 0)


def _drawings(conn: sqlite3.Connection, where: str) -> list[Drawing]:
    rows = conn.execute(f"SELECT * FROM drawings WHERE {where} ORDER BY id")  # noqa: S608  fixed text only
    return [Drawing(**{k: r[k] for k in Drawing.model_fields}) for r in rows]


def _require_unused(conn: sqlite3.Connection, column: str, value: int) -> None:
    if conn.execute(IN_USE.format(column=column), {"id": value}).fetchone():
        raise RuleViolation("A series or a waiting video uses this")
