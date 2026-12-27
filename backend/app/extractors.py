"""Public posts from supported platforms, handled with yt-dlp.

Only public media is attempted: no cookies, no logins. If a platform asks for
a login or blocks the request, the user gets a plain explanation instead.
"""
import logging
from pathlib import Path

from . import config
from .media import convert_video, ffmpeg_available

log = logging.getLogger("downloder")


class Unsupported(Exception):
    """The post can't be downloaded. The message is safe to show to the user."""


PUBLIC_ONLY = (
    "We couldn't get this one. It may be private, need a login, or the platform may not allow "
    "downloads for it."
)


def _load():
    try:
        import yt_dlp
    except ImportError:
        raise Unsupported("Platform links aren't available because yt-dlp isn't installed on the server.")
    return yt_dlp


def _options(**extra) -> dict:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": config.REQUEST_TIMEOUT,
        "max_filesize": config.MAX_FILE_BYTES,
        "restrictfilenames": True,
        **extra,
    }
    if config.JS_RUNTIMES:
        opts["js_runtimes"] = {name: {} for name in config.JS_RUNTIMES}
    return opts


def _explain(exc: Exception) -> str:
    """Turn a yt-dlp failure into a message a person can act on."""
    log.warning("yt-dlp failed: %s", exc)
    text = str(exc).lower()
    if "larger than" in text:
        return "This video is larger than the server's size limit. Try a lower quality or a shorter video."
    if "not a bot" in text or "sign in" in text:
        return (
            "The platform is asking this server to sign in before it will share the video. "
            "That happens often on hosted servers. Try again later."
        )
    if "ffmpeg" in text:
        return "This download needs FFmpeg installed on the server (and available on PATH)."
    return PUBLIC_ONLY


def analyze(url: str) -> dict:
    yt_dlp = _load()
    try:
        with yt_dlp.YoutubeDL(_options()) as ydl:
            info = ydl.extract_info(url, download=False)
    except yt_dlp.utils.DownloadError as exc:
        raise Unsupported(_explain(exc))

    if info.get("_type") == "playlist":
        entries = [e for e in (info.get("entries") or []) if e]
        if not entries:
            raise Unsupported(PUBLIC_ONLY)
        info = entries[0]

    formats = info.get("formats") or []
    heights = sorted(
        {f["height"] for f in formats if f.get("height") and f.get("vcodec") not in (None, "none")},
        reverse=True,
    )
    has_video = bool(heights) or bool(info.get("url"))
    return {
        "title": info.get("title") or "Untitled",
        "thumbnail": info.get("thumbnail"),
        "duration": info.get("duration"),
        "uploader": info.get("uploader"),
        "qualities": heights,
        "can_video": has_video,
        "can_audio": has_video and ffmpeg_available(),
    }


def download(url: str, kind: str, fmt: str, quality: str | None, dest_dir: Path, on_progress) -> Path:
    """Download a public post. fmt is one of media.VIDEO_FORMATS or media.AUDIO_FORMATS."""
    yt_dlp = _load()

    def hook(status: dict) -> None:
        if status.get("status") == "downloading":
            total = status.get("total_bytes") or status.get("total_bytes_estimate")
            if total:
                on_progress(min(status.get("downloaded_bytes", 0) / total, 1.0) * 0.85)
        elif status.get("status") == "finished":
            on_progress(0.85)

    if kind == "audio":
        converter = {"key": "FFmpegExtractAudio", "preferredcodec": fmt}
        if fmt != "wav":
            converter["preferredquality"] = "192"
        opts = _options(format="bestaudio/best", postprocessors=[converter])
    else:
        if quality and quality.isdigit():
            selector = f"bv*[height<={quality}]+ba/b[height<={quality}]/b"
        else:
            selector = "bv*+ba/b"
        # MP4 is the default output; use MKV as a flexible intermediate for other formats.
        merge_format = "mp4" if fmt == "mp4" else "mkv"
        opts = _options(format=selector, merge_output_format=merge_format)
        if fmt == "mp4":
            opts["format_sort"] = ["res", "ext:mp4:m4a"]  # prefer streams that need no re-encoding for MP4

    opts.update(
        outtmpl=str(dest_dir / "%(title).80s.%(ext)s"),
        progress_hooks=[hook],
    )

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([url])
    except yt_dlp.utils.DownloadError as exc:
        raise Unsupported(_explain(exc))

    files = [p for p in dest_dir.iterdir() if p.is_file() and p.suffix not in (".part", ".ytdl")]
    if not files:
        raise Unsupported(PUBLIC_ONLY)
    result = max(files, key=lambda p: p.stat().st_size)
    if kind == "video":
        on_progress(0.9)
        result = convert_video(result, fmt)
    return result
