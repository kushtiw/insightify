import os
from contextlib import closing

import spotipy
from dotenv import load_dotenv
from spotipy.cache_handler import CacheHandler, MemoryCacheHandler
from spotipy.oauth2 import SpotifyOAuth

from src import db

load_dotenv()

SCOPES = " ".join([
    "user-top-read",
    "user-read-recently-played",
    "user-read-currently-playing",
])


class LoginRequired(Exception):
    """There is no usable Spotify login for this user."""


class DatabaseCacheHandler(CacheHandler):
    """Keeps one user's Spotify token in the database instead of a shared file."""

    def __init__(self, user_id: str):
        self.user_id = user_id

    def get_cached_token(self):
        with closing(db.get_connection()) as conn:
            return db.load_token(conn, self.user_id)

    def save_token_to_cache(self, token_info):
        with closing(db.get_connection()) as conn:
            db.update_token(conn, self.user_id, token_info)


class WebOAuth(SpotifyOAuth):
    """SpotifyOAuth for a web server: never prompts for a login on the server itself."""

    def get_auth_response(self, open_browser=None):
        raise LoginRequired("Log in with Spotify to continue.")


def _oauth(cache_handler: CacheHandler) -> WebOAuth:
    return WebOAuth(
        client_id=os.environ["SPOTIFY_CLIENT_ID"],
        client_secret=os.environ["SPOTIFY_CLIENT_SECRET"],
        redirect_uri=os.environ["SPOTIFY_REDIRECT_URI"],
        scope=SCOPES,
        cache_handler=cache_handler,
        open_browser=False,
        # Always show Spotify's consent page so people can switch accounts.
        show_dialog=True,
    )


def get_login_url(state: str) -> str:
    """Return the Spotify page to send someone to so they can log in."""
    return _oauth(MemoryCacheHandler()).get_authorize_url(state=state)


def complete_login(code: str) -> dict:
    """Exchange Spotify's callback code for a token and save the user.

    Returns:
        The user's Spotify profile.
    """
    cache = MemoryCacheHandler()
    _oauth(cache).get_access_token(code, as_dict=False, check_cache=False)
    token_info = cache.get_cached_token()
    profile = spotipy.Spotify(auth=token_info["access_token"]).current_user()
    with closing(db.get_connection()) as conn:
        db.save_user(conn, profile["id"], profile.get("display_name"), token_info)
    return profile


def get_client(user_id: str) -> spotipy.Spotify:
    """Return a Spotipy client that acts as the given logged-in user."""
    return spotipy.Spotify(auth_manager=_oauth(DatabaseCacheHandler(user_id)))
