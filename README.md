# Insightify

Spotify analytics dashboard. Log in with your Spotify account to see your top tracks, top artists, recently played, and listening pattern charts — all in a minimal black and green UI.

![stack](https://img.shields.io/badge/stack-Python%20%7C%20Flask%20%7C%20React%20%7C%20Chart.js-1db954?style=flat-square)

## What it does

- **Log in with Spotify** — each person signs in with their own account and only sees their own data
- **Now Playing** — live card that polls every 5 seconds and shows the current track with a progress bar
- **Top Tracks / Artists** — ranked lists switchable across 4 weeks, 6 months, and all time
- **Recently Played** — last 50 tracks with relative timestamps
- **Listening Patterns** — bar charts showing your listening broken down by hour of day, day of week, and most played artists, for the last 7 days, 30 days, or all logged history

## Stack

- **Backend** — Python, Flask, Spotipy (Authorization Code flow)
- **Data** — pandas (aggregates logged plays into hourly/daily/artist distributions)
- **Storage** — SQLite (`data/plays.db`: logins and play history for each user)
- **Frontend** — React 19 + Vite, Chart.js via react-chartjs-2
- **API** — Flask REST endpoints, Vite proxies `/api` requests to Flask in dev

## Project structure

```
insightify/
├── app.py                  # Flask server: login and API routes
├── serve.py                # production server with the hourly logger
├── log_plays.py            # saves recent plays for every user, run it hourly
├── src/
│   ├── auth.py             # Spotify login and per-user clients
│   ├── db.py               # SQLite storage
│   ├── fetch.py            # Spotify API calls
│   └── analytics.py        # pandas pipeline (hourly, daily, top artists)
├── client/
│   ├── src/
│   │   ├── App.jsx         # shows the login screen or dashboard
│   │   ├── api.js          # fetch helper
│   │   └── components/
│   │       ├── Login.jsx
│   │       ├── Dashboard.jsx
│   │       ├── NowPlaying.jsx
│   │       ├── StatCards.jsx
│   │       ├── TopTracks.jsx
│   │       ├── TopArtists.jsx
│   │       ├── RecentlyPlayed.jsx
│   │       └── Analytics.jsx
│   └── vite.config.js      # proxies /api to Flask port 5000
└── requirements.txt
```

## Getting started

You need a Spotify app. Go to the [Spotify developer dashboard](https://developer.spotify.com/dashboard), create an app, and add `http://127.0.0.1:5173/api/auth/callback` as a redirect URI. Copy the client ID and secret. The app's owner needs Spotify Premium.

Spotify limits personal apps to the owner plus five other people. Add each person under **User Management** in the dashboard, or their login will be refused.

**1. Set up the Python environment:**

```bash
python -m venv .venv
.venv\Scripts\activate       # Windows
# source .venv/bin/activate  # Mac/Linux
pip install -r requirements.txt
```

**2. Add your credentials:**

Copy `.env.example` to `.env` and fill in the client ID and secret. Generate `FLASK_SECRET_KEY` with:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

**3. Install frontend dependencies:**

```bash
cd client
npm install
```

**4. Run both servers:**

In one terminal:
```bash
python app.py
```

In another terminal:
```bash
cd client
npm run dev
```

Open **http://127.0.0.1:5173** (not `localhost`, which Spotify doesn't allow) and log in.

**5. Keep the history growing:**

```bash
python log_plays.py
```

Spotify only returns the last 50 plays, so run this about once an hour. Opening the dashboard also saves your latest plays.

## Hosting it

`serve.py` runs everything in one process: the built frontend, the API and the hourly play logger. The `Dockerfile` builds and runs it on any host that supports Docker. The host needs:

- **Storage that survives restarts**, with `DATA_DIR` set to its path. Without it, logins and history are lost on every deploy.
- **One running copy only**, because the database is a single SQLite file.
- **HTTPS**, with `SPOTIFY_REDIRECT_URI` set to `https://your-address/api/auth/callback`. Add the same address in your Spotify app's settings.
- `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET` and `FLASK_SECRET_KEY`, set as environment variables on the host.

## Notes

Spotify restricted several endpoints for new apps in November 2024 (audio features, recommendations, related artists). Everything here uses only what's still available: top tracks, top artists, recently played, now playing, and basic metadata.
