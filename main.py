"""Check the Spotify connection of everyone who has logged in."""
from contextlib import closing

from src import db
from src.auth import get_client


def main():
    with closing(db.get_connection()) as conn:
        users = db.list_users(conn)
    if not users:
        print("Nobody has logged in yet.")
    for user_id, _ in users:
        user = get_client(user_id).current_user()
        print(f"Connected as: {user['display_name']}")


if __name__ == "__main__":
    main()
