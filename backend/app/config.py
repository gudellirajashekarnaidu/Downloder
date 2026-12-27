"""Settings for Downloder. Override with environment variables."""
import os
import shutil
from pathlib import Path


def _refresh_ffmpeg_path() -> None:
    """On Windows, pick up FFmpeg from the registry PATH if the terminal inherited a stale PATH."""
    if os.name != "nt" or shutil.which("ffmpeg"):
        return
    import winreg

    locations = (
        (winreg.HKEY_CURRENT_USER, r"Environment"),
        (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
    )
    current = os.environ.get("PATH", "")
    extra = []
    for root, subkey in locations:
        try:
            with winreg.OpenKey(root, subkey) as key:
                value, _ = winreg.QueryValueEx(key, "Path")
        except OSError:
            continue
        for entry in str(value).split(os.pathsep):
            entry = os.path.expandvars(entry.strip())
            if entry and os.path.isfile(os.path.join(entry, "ffmpeg.exe")) and entry not in current:
                extra.append(entry)
    if extra:
        os.environ["PATH"] = os.pathsep.join([*extra, current])


_refresh_ffmpeg_path()

BASE_DIR = Path(__file__).resolve().parent.parent

# Where processed files live until they expire. This folder is emptied every time the
# server starts, so point it at a dedicated folder and nothing else.
WORK_DIR = Path(os.getenv("DOWNLODER_WORK_DIR", BASE_DIR / "work"))
FILE_TTL_SECONDS = int(os.getenv("DOWNLODER_FILE_TTL", "1800"))  # 30 minutes
MAX_FILE_BYTES = int(os.getenv("DOWNLODER_MAX_FILE_MB", "500")) * 1024 * 1024

# Network behaviour for direct links.
REQUEST_TIMEOUT = 15
MAX_REDIRECTS = 5
ALLOWED_PORTS = {80, 443}

# Abuse protection: requests per minute per IP (analyze + create job).
RATE_LIMIT_PER_MINUTE = int(os.getenv("DOWNLODER_RATE_LIMIT", "20"))

# Browser origins allowed to call the API (the Vite dev server by default).
ALLOWED_ORIGINS = os.getenv("DOWNLODER_CORS", "http://localhost:5173").split(",")

# Page links (posts, reels, videos) are handled by the extractor engine, and ONLY for
# these hosts. Keeping this list short is also an SSRF defence: the extractor
# is never pointed at arbitrary user-supplied sites.
# Add a host here only after checking that platform's terms.
EXTRACTOR_PLATFORMS = {
    "instagram.com": "Instagram",
    "x.com": "X",
    "twitter.com": "X",
    "t.me": "Telegram",
    "youtube.com": "YouTube",  # also covers m.youtube.com and music.youtube.com
    "youtu.be": "YouTube",
}

# YouTube needs a JavaScript runtime next to yt-dlp. Deno is picked up automatically.
# If you use another one, name it here, for example DOWNLODER_JS_RUNTIMES=node
JS_RUNTIMES = [r.strip() for r in os.getenv("DOWNLODER_JS_RUNTIMES", "").split(",") if r.strip()]
if not JS_RUNTIMES and not shutil.which("deno") and shutil.which("node"):
    JS_RUNTIMES = ["node"]
