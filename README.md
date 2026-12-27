<<<<<<< HEAD
# Downloder (version A)

Paste a link and get two outputs side by side, video and audio. Choose the format for each,
then save either one, or press Download both to prepare MP4 and MP3 together. When both are ready,
the button becomes Save both and downloads the two files with one click (your browser may ask once
to allow multiple downloads).

No accounts, no database. Light, Samsung Digital Wellbeing-style interface.

| Output | Formats |
| --- | --- |
| Video | MP4 (default), WebM, MKV |
| Audio | MP3 (default, 192 kbps), M4A (192 kbps), WAV (uncompressed) |

Converting copies the streams when the new container can hold them, which is fast and keeps
the quality. When it can't (for example H.264 video into WebM), the video is re-encoded, which
takes noticeably longer. WebM is the usual case for that.

## Run it

You need Python 3.11+, Node 18+, and FFmpeg on your PATH.

```bash
# 1. Backend (http://127.0.0.1:8000)
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload

# 2. Frontend (http://localhost:5173), in a second terminal
cd frontend
npm install
npm run dev
```

Run the backend tests with `python -m unittest discover -s tests -t .` from the `backend` folder.

## What it supports

| Link type | How it's handled |
| --- | --- |
| Direct media links (.mp4, .webm, .mp3 ...) | Downloaded, then converted to the format you chose with FFmpeg. |
| Public Instagram, X, Telegram posts and YouTube videos | yt-dlp, public media only. No logins or cookies. |
| Anything else | A clear "not supported" message. |

Whether a platform link works depends on the platform. They change their sites
often, so keep yt-dlp updated (`pip install -U "yt-dlp[default]"`) and expect some links to fail.
Platforms are listed in `backend/app/config.py`.

### YouTube setup

YouTube needs two extra things next to yt-dlp, or it fails with misleading "video not available" errors:

1. `yt-dlp-ejs`, which `pip install -r requirements.txt` already installs through `yt-dlp[default]`.
2. A JavaScript runtime. Install [Deno](https://deno.com) and yt-dlp finds it on its own. To use Node or
   another supported runtime instead, set `DOWNLODER_JS_RUNTIMES=node` before starting the backend.

YouTube's terms of service don't allow downloading outside its own features, and YouTube often blocks
requests from hosting providers. Expect YouTube links to break more often than the others, and read
the terms before you run this as a public service.

## How it fits together

```
backend/app/
  security.py    URL checks and SSRF protection (every link goes through this first)
  direct.py      direct media links, redirects re-validated at every hop
  extractors.py  public posts through yt-dlp, restricted to the platforms in config.py
  media.py       FFmpeg audio extraction and video conversion
  service.py     analyze a link, run download jobs, delete files after 30 minutes
  main.py        API: /api/analyze, /api/jobs, /api/jobs/{id}, /api/jobs/{id}/file
frontend/src/
  App.jsx        page state, polling, Download both / Save both
  components/    URL card, result, video and audio cards with progress rings, supported links
```

## Before you put it online

- Add an egress firewall that blocks private IP ranges. `security.py` explains why.
- Serve the frontend and API from one domain, or set `VITE_API_BASE` and `DOWNLODER_CORS`.
- The job list and rate limiter live in memory, so run a single server process.
- Add a terms page and a takedown contact. People will paste links to content they don't own.

## Next steps

Version B adds accounts (JWT), MongoDB for history, and an admin dashboard.
Version C swaps the in-memory job list in `service.py` for Redis + Celery and adds the React Native app.
=======
# Downloder
A web-based video and audio downloder built with Python FastAPI and yt-dlp, featuring a simple interface for downloading supported online media.
>>>>>>> 9e64d18eedc61a0868e71cf0a33b7cede166b841
