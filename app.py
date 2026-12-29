import os
import secrets
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from flask import Flask, jsonify, redirect, request, send_from_directory, session
from spotipy.exceptions import SpotifyException, SpotifyOauthError

from src import db
from src.analytics import compute_analytics
from src.auth import LoginRequired, complete_login, get_client, get_login_url
from src.fetch import get_recently_played, get_top_artists, get_top_tracks

CLIENT_DIST = Path(__file__).resolve().parent / 'client' / 'dist'
ANALYTICS_RANGES = {'7d': 7, '30d': 30, 'all': None}

app = Flask(__name__)
# Signs the login cookie. It must stay the same between restarts and be kept private.
app.secret_key = os.environ['FLASK_SECRET_KEY']
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=os.environ['SPOTIFY_REDIRECT_URI'].startswith('https://'),
    PERMANENT_SESSION_LIFETIME=timedelta(days=30),
)


def current_user_id() -> str:
    user_id = session.get('user_id')
    if not user_id:
        raise LoginRequired('Log in with Spotify to continue.')
    return user_id


def requested_timezone():
    """The browser's time zone (e.g. ?tz=America/New_York), or UTC if missing or unknown."""
    try:
        return ZoneInfo(request.args.get('tz', 'UTC'))
    except (KeyError, ValueError, OSError):
        return timezone.utc


def current_client():
    return get_client(current_user_id())


@app.errorhandler(LoginRequired)
@app.errorhandler(SpotifyOauthError)
def handle_login_required(error):
    # SpotifyOauthError here means a refresh failed, e.g. access was revoked.
    app.logger.info('Login required: %s', error)
    return jsonify({'error': 'login_required'}), 401


@app.errorhandler(SpotifyException)
def handle_spotify_error(error):
    if error.http_status == 401:
        return jsonify({'error': 'login_required'}), 401
    app.logger.warning('Spotify API error: %s', error)
    return jsonify({'error': 'spotify_error'}), 502


# Login

@app.route('/api/auth/login')
def auth_login():
    state = secrets.token_urlsafe(24)
    session['oauth_state'] = state
    return redirect(get_login_url(state))


@app.route('/api/auth/callback')
def auth_callback():
    # The state must match the one this browser started with, so nobody can
    # trick someone into logging in to a different account.
    expected = session.pop('oauth_state', None)
    if not expected or not secrets.compare_digest(expected.encode(), request.args.get('state', '').encode()):
        return redirect('/?login_error=expired')
    if 'code' not in request.args:
        return redirect('/?login_error=cancelled')

    try:
        profile = complete_login(request.args['code'])
    except SpotifyException as error:
        app.logger.warning('Spotify refused the login: %s', error)
        # Spotify answers 403 for people not on the app's allowed user list.
        reason = 'not_allowed' if error.http_status == 403 else 'failed'
        return redirect(f'/?login_error={reason}')
    except (SpotifyOauthError, requests.RequestException):
        app.logger.exception('Login failed')
        return redirect('/?login_error=failed')

    session.clear()
    session.permanent = True
    session['user_id'] = profile['id']
    return redirect('/')


@app.route('/api/auth/logout', methods=['POST'])
def auth_logout():
    session.clear()
    return '', 204


@app.route('/api/account/delete', methods=['POST'])
def account_delete():
    user_id = current_user_id()
    with closing(db.get_connection()) as conn:
        db.delete_user(conn, user_id)
    session.clear()
    return '', 204


# Data for the logged-in user

@app.route('/api/me')
def api_me():
    return jsonify(current_client().current_user())


@app.route('/api/top-tracks')
def api_top_tracks():
    time_range = request.args.get('time_range', 'medium_term')
    return jsonify(get_top_tracks(current_client(), limit=50, time_range=time_range))


@app.route('/api/top-artists')
def api_top_artists():
    time_range = request.args.get('time_range', 'medium_term')
    return jsonify(get_top_artists(current_client(), limit=50, time_range=time_range))


@app.route('/api/recently-played')
def api_recently_played():
    return jsonify(get_recently_played(current_client(), limit=50))


@app.route('/api/analytics')
def api_analytics():
    user_id = current_user_id()
    range_key = request.args.get('range', 'all')
    if range_key not in ANALYTICS_RANGES:
        return jsonify({'error': f"range must be one of {', '.join(ANALYTICS_RANGES)}"}), 400

    # Save the latest plays first so the charts are current and history
    # keeps growing whenever the dashboard is open.
    try:
        recent = get_recently_played(get_client(user_id), limit=50)
    except (LoginRequired, SpotifyOauthError):
        raise
    except Exception:
        app.logger.exception('Could not fetch recently played; using stored history only')
        recent = []

    days = ANALYTICS_RANGES[range_key]
    since = None
    if days:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        since = cutoff.strftime('%Y-%m-%dT%H:%M:%S.000Z')
    with closing(db.get_connection()) as conn:
        db.insert_plays(conn, user_id, recent)
        plays = db.load_plays(conn, user_id, since=since)

    result = compute_analytics(plays, requested_timezone())
    result['range'] = range_key
    return jsonify(result)


@app.route('/api/now-playing')
def api_now_playing():
    client = current_client()
    try:
        result = client.currently_playing()
    except (SpotifyException, requests.RequestException):
        return jsonify(None)
    if not result or not result.get('is_playing') or not result.get('item'):
        return jsonify(None)
    item = result['item']
    return jsonify({
        'name': item['name'],
        'artists': [a['name'] for a in item.get('artists', [])],
        'album_art': (item.get('album', {}).get('images') or [{}])[0].get('url'),
        'progress_ms': result.get('progress_ms', 0),
        'duration_ms': item.get('duration_ms', 1),
    })


# The built React app (npm run build). In development, use the Vite server instead.

@app.route('/')
@app.route('/<path:path>')
def frontend(path='index.html'):
    if path == 'index.html' and not (CLIENT_DIST / path).exists():
        return 'Frontend not built. Run "npm run build" in client/, or use the Vite dev server.', 404
    return send_from_directory(CLIENT_DIST, path)


if __name__ == '__main__':
    app.run(debug=True, port=5000)
