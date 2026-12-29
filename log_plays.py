"""Save recently played tracks to data/plays.db for everyone who has logged in.

Spotify only returns the last 50 plays, so run this regularly (about hourly)
to build up a full listening history:

    python log_plays.py
"""
import sys
from contextlib import closing

from src import db
from src.auth import get_client
from src.fetch import get_recently_played


def main() -> int:
    failed = 0
    with closing(db.get_connection()) as conn:
        users = db.list_users(conn)
        if not users:
            print("Nobody has logged in yet. Open Insightify and log in with Spotify first.")
            return 1

        for user_id, display_name in users:
            name = display_name or user_id
            # One person's expired login shouldn't stop everyone else's logging.
            try:
                items = get_recently_played(get_client(user_id), limit=50)
                added = db.insert_plays(conn, user_id, items)
            except Exception as error:
                failed += 1
                print(f"{name}: failed ({error})", file=sys.stderr)
                continue
            total = db.count_plays(conn, user_id)
            print(f"{name}: added {added} new plays ({len(items)} fetched, {total:,} total)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
