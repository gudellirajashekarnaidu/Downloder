import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from app.media import (BadFormat, MediaError, convert_video, extract_audio, ffmpeg_available,
                       normalize_format, safe_stem)

HAS_TOOLS = ffmpeg_available() and shutil.which("ffprobe") is not None


def make_video(path: Path, audio: bool = True) -> None:
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "lavfi", "-i", "testsrc=duration=1:size=160x120:rate=10"]
    if audio:
        cmd += ["-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-shortest"]
    cmd += ["-pix_fmt", "yuv420p", str(path)]
    subprocess.run(cmd, check=True)


def probe(path: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=format_name:stream=codec_type,codec_name",
         "-of", "json", str(path)],
        check=True, capture_output=True, text=True,
    ).stdout
    data = json.loads(out)
    return {
        "container": data["format"]["format_name"],
        "codecs": {s["codec_type"]: s["codec_name"] for s in data["streams"]},
    }


class SafeStemTests(unittest.TestCase):
    def test_strips_unsafe_characters(self):
        self.assertEqual(safe_stem("../../etc/pass wd?.mp4"), "pass wd")
        self.assertEqual(safe_stem("***.mp4"), "media")
        self.assertLessEqual(len(safe_stem("a" * 300 + ".mp4")), 80)


class NormalizeFormatTests(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(normalize_format("video", None), "mp4")
        self.assertEqual(normalize_format("audio", None), "mp3")

    def test_accepts_valid_choices(self):
        for fmt in ("mp4", "webm", "mkv"):
            self.assertEqual(normalize_format("video", fmt), fmt)
        for fmt in ("mp3", "m4a", "wav"):
            self.assertEqual(normalize_format("audio", fmt), fmt)

    def test_rejects_mismatched_kind(self):
        with self.assertRaises(BadFormat):
            normalize_format("video", "mp3")
        with self.assertRaises(BadFormat):
            normalize_format("audio", "mkv")


@unittest.skipUnless(HAS_TOOLS, "FFmpeg and ffprobe not installed")
class ExtractAudioTests(unittest.TestCase):
    def check(self, fmt, container_part, codec):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "clip.mp4"
            make_video(video)
            out = extract_audio(video, fmt)
            self.assertEqual(out.suffix, f".{fmt}")
            self.assertFalse(video.exists(), "the source file should be removed")
            info = probe(out)
            self.assertIn(container_part, info["container"])
            self.assertEqual(info["codecs"].get("audio"), codec)
            self.assertNotIn("video", info["codecs"])

    def test_mp3(self):
        self.check("mp3", "mp3", "mp3")

    def test_m4a(self):
        self.check("m4a", "mp4", "aac")

    def test_wav(self):
        self.check("wav", "wav", "pcm_s16le")

    def test_video_without_audio_gives_clear_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "silent.mp4"
            make_video(video, audio=False)
            with self.assertRaises(MediaError):
                extract_audio(video, "mp3")


@unittest.skipUnless(HAS_TOOLS, "FFmpeg and ffprobe not installed")
class ConvertVideoTests(unittest.TestCase):
    def test_same_format_is_left_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "clip.mp4"
            make_video(video)
            self.assertEqual(convert_video(video, "mp4"), video)
            self.assertTrue(video.exists())

    def test_mp4_to_mkv_copies_streams(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "clip.mp4"
            make_video(video)
            out = convert_video(video, "mkv")
            info = probe(out)
            self.assertIn("matroska", info["container"])
            self.assertEqual(info["codecs"]["video"], "h264")  # copied, not re-encoded
            self.assertFalse(video.exists())

    def test_mp4_to_webm_reencodes_when_needed(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "clip.mp4"
            make_video(video)
            out = convert_video(video, "webm")
            info = probe(out)
            self.assertIn("webm", info["container"])
            self.assertEqual(info["codecs"]["video"], "vp9")
            self.assertEqual(info["codecs"]["audio"], "opus")

    def test_mkv_to_mp4_and_silent_video(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "silent.mkv"
            make_video(video, audio=False)
            out = convert_video(video, "mp4")
            info = probe(out)
            self.assertIn("mp4", info["container"])
            self.assertEqual(info["codecs"]["video"], "h264")
            self.assertNotIn("audio", info["codecs"])


if __name__ == "__main__":
    unittest.main()
