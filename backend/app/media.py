"""FFmpeg helpers (standard library only)."""
import re
import shutil
import subprocess
from pathlib import Path

VIDEO_FORMATS = ("mp4", "webm", "mkv")
AUDIO_FORMATS = ("mp3", "m4a", "wav")

AUDIO_CODECS = {
    "mp3": ["-codec:a", "libmp3lame", "-b:a", "192k"],
    "m4a": ["-codec:a", "aac", "-b:a", "192k"],
    "wav": ["-codec:a", "pcm_s16le"],
}

# Used only when the streams can't simply be copied into the new container.
VIDEO_REENCODE = {
    "mp4": ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"],
    "webm": ["-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0", "-deadline", "good", "-cpu-used", "5",
             "-row-mt", "1", "-c:a", "libopus", "-b:a", "128k"],
    "mkv": ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k"],
}


class MediaError(RuntimeError):
    """Processing failed. The message is safe to show to the user."""


class BadFormat(ValueError):
    """The requested output format doesn't fit the request. Safe to show to the user."""


def ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None


def normalize_format(kind: str, fmt: str | None) -> str:
    """Default to the first format for the kind, and reject a mismatch such as video + mp3."""
    allowed = VIDEO_FORMATS if kind == "video" else AUDIO_FORMATS
    if fmt is None:
        return allowed[0]
    if fmt not in allowed:
        choices = ", ".join(f.upper() for f in allowed)
        raise BadFormat(f"{fmt.upper()} isn't available for {kind}. Choose {choices}.")
    return fmt


def safe_stem(name: str, fallback: str = "media") -> str:
    """File name without extension, reduced to characters that are safe everywhere."""
    stem = Path(name).stem
    stem = re.sub(r"[^A-Za-z0-9._ -]+", "_", stem).strip(" ._-")
    return stem[:80] or fallback


def _ffmpeg(args: list, timeout: int) -> None:
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *args]
    subprocess.run(cmd, check=True, capture_output=True, timeout=timeout)


def _require_ffmpeg(what: str) -> None:
    if not ffmpeg_available():
        raise MediaError(f"{what} isn't available because FFmpeg isn't installed on the server.")


def extract_audio(source: Path, fmt: str = "mp3") -> Path:
    """Pull the audio track out of a media file and save it in the chosen format."""
    fmt = normalize_format("audio", fmt)
    target = source.with_name(f"{safe_stem(source.name)}.{fmt}")
    if target == source:
        return source
    _require_ffmpeg("Audio extraction")
    try:
        _ffmpeg(["-i", str(source), "-vn", *AUDIO_CODECS[fmt], str(target)], timeout=600)
    except subprocess.TimeoutExpired:
        target.unlink(missing_ok=True)
        raise MediaError("Extracting the audio took too long. Try a shorter video.")
    except subprocess.CalledProcessError:
        target.unlink(missing_ok=True)
        raise MediaError("This file doesn't contain audio that can be extracted.")
    source.unlink(missing_ok=True)
    return target


def convert_video(source: Path, fmt: str = "mp4") -> Path:
    """Put a video into the chosen container.

    First tries to copy the streams across, which is fast and keeps the quality.
    If the new container can't hold those streams (for example H.264 in WebM),
    the video is re-encoded, which takes longer.
    """
    fmt = normalize_format("video", fmt)
    if source.suffix.lower() == f".{fmt}":
        return source
    _require_ffmpeg("Video conversion")

    target = source.with_name(f"{safe_stem(source.name)}.{fmt}")
    keep = ["-map", "0:v:0", "-map", "0:a:0?"]  # first video and audio only; the "?" allows silent video
    copy = ["-c", "copy", *(["-movflags", "+faststart"] if fmt == "mp4" else [])]

    attempts = [(copy, 900), (VIDEO_REENCODE[fmt], 3600)]
    for index, (codec_args, timeout) in enumerate(attempts):
        try:
            _ffmpeg(["-i", str(source), *keep, *codec_args, str(target)], timeout=timeout)
            break
        except subprocess.TimeoutExpired:
            target.unlink(missing_ok=True)
            raise MediaError("Converting this video took too long. Try a shorter video or another format.")
        except subprocess.CalledProcessError:
            target.unlink(missing_ok=True)
            if index == len(attempts) - 1:
                raise MediaError(f"This video couldn't be converted to {fmt.upper()}. Try another format.")
    source.unlink(missing_ok=True)
    return target
