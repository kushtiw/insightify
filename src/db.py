import json
import os
import sqlite3
from pathlib import Path

# Resolved from this file's location so the app and scripts share one database
# no matter which directory they are launched from. When hosted, set DATA_DIR to
# storage that survives restarts.
DATA_DIR = Path(os.environ.get("DATA_DIR") or Path(__file__).resolve().parent.parent / "data")
DB_PATH = DATA_DIR / "plays.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id      TEXT PRIMARY KEY,
    display_name TEXT,
    token_info   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS plays (
    user_id     TEXT NOT NULL REFERENCES users(user_id),
    played_at   TEXT NOT NULL,
    track_id    TEXT,
    track_name  TEXT,
    artist_name TEXT,
    album_name  TEXT,
    duration_ms INTEGER,
    PRIMARY KEY (user_id, played_at)
);
"""


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    """Open the database, creating the data directory and tables if needed."""
    db_path = Path(db_path or DB_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    # Refuse plays for unknown users, so logging can't bring back someone's data
    # just after they delete it.
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    columns = {row[1] for row in conn.execute("PRAGMA table_info(plays)")}
    if "user_id" not in columns:
        conn.close()
        raise RuntimeError(
            f"{db_path} was created before Insightify supported multiple users. "
            "Rename or move it, then start again."
        )
    return conn


def save_user(conn: sqlite3.Connection, user_id: str, display_name: str | None, token_info: dict) -> None:
    """Create a user, or update their name and Spotify token if they already exist."""
    with conn:
        conn.execute(
            "INSERT INTO users (user_id, display_name, token_info) VALUES (?, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET "
            "display_name = excluded.display_name, token_info = excluded.token_info",
            (user_id, display_name, json.dumps(token_info)),
        )


def list_users(conn: sqlite3.Connection) -> list[tuple[str, str | None]]:
    """Return (user_id, display_name) for everyone who has logged in."""
    return conn.execute("SELECT user_id, display_name FROM users ORDER BY user_id").fetchall()


def load_token(conn: sqlite3.Connection, user_id: str) -> dict | None:
    """Return a user's stored Spotify token, or None if they are unknown."""
    row = conn.execute("SELECT token_info FROM users WHERE user_id = ?", (user_id,)).fetchone()
    return json.loads(row[0]) if row else None


def update_token(conn: sqlite3.Connection, user_id: str, token_info: dict) -> None:
    """Replace a user's stored Spotify token, e.g. after it is refreshed."""
    with conn:
        conn.execute(
            "UPDATE users SET token_info = ? WHERE user_id = ?",
            (json.dumps(token_info), user_id),
        )


def delete_user(conn: sqlite3.Connection, user_id: str) -> None:
    """Permanently delete a user's plays and Spotify login."""
    with conn:
        conn.execute("DELETE FROM plays WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM users WHERE user_id = ?", (user_id,))


def _to_row(user_id: str, item: dict) -> tuple:
    """Convert a Spotify play history object into a plays table row."""
    track = item["track"]
    artists = track.get("artists") or []
    return (
        user_id,
        item["played_at"],
        track.get("id"),
        track.get("name"),
        # First artist only, so each play counts once in the artist chart.
        artists[0]["name"] if artists else "Unknown",
        (track.get("album") or {}).get("name"),
        track.get("duration_ms"),
    )


def insert_plays(conn: sqlite3.Connection, user_id: str, items: list[dict]) -> int:
    """Insert a user's play history items, skipping ones already stored.

    Args:
        conn: Open connection from get_connection().
        user_id: Spotify id of the user who played them.
        items: Play history objects from get_recently_played().

    Returns:
        Number of plays that were newly added.
    """
    before = conn.total_changes
    with conn:
        conn.executemany(
            "INSERT OR IGNORE INTO plays "
            "(user_id, played_at, track_id, track_name, artist_name, album_name, duration_ms) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            [_to_row(user_id, item) for item in items],
        )
    return conn.total_changes - before


def count_plays(conn: sqlite3.Connection, user_id: str) -> int:
    """Return the number of plays stored for a user."""
    return conn.execute("SELECT COUNT(*) FROM plays WHERE user_id = ?", (user_id,)).fetchone()[0]


def load_plays(conn: sqlite3.Connection, user_id: str, since: str | None = None) -> list[dict]:
    """Return a user's stored plays, oldest first.

    Args:
        conn: Open connection from get_connection().
        user_id: Spotify id of the user whose plays to return.
        since: Optional UTC timestamp in Spotify's format (e.g. '2026-11-01T00:00:00.000Z');
            only plays at or after it are returned.

    Returns:
        List of dicts with played_at, track_name, artist_name and duration_ms.
    """
    query = "SELECT played_at, track_name, artist_name, duration_ms FROM plays WHERE user_id = ?"
    params = [user_id]
    if since:
        query += " AND played_at >= ?"
        params.append(since)
    query += " ORDER BY played_at"
    cursor = conn.execute(query, params)
    columns = [c[0] for c in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]
