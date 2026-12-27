import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

from app import extractors


class PlatformDownloadTests(unittest.TestCase):
    def download_with_options(self, fmt, quality=None):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        dest_dir = Path(temp_dir.name)

        ydl_class = MagicMock()
        ydl = Mock()
        ydl_class.return_value.__enter__.return_value = ydl
        ydl.download.side_effect = lambda urls: (dest_dir / "clip.mkv").write_bytes(b"video")
        yt_dlp = SimpleNamespace(YoutubeDL=ydl_class)

        with patch.object(extractors, "_load", return_value=yt_dlp), \
                patch.object(extractors, "convert_video", side_effect=lambda path, output_format: path):
            extractors.download(
                "https://youtube.com/watch?v=example",
                "video",
                fmt,
                quality,
                dest_dir,
                Mock(),
            )

        return ydl_class.call_args.args[0]

    def test_mp4_uses_best_video_and_audio_and_merges_to_mp4(self):
        options = self.download_with_options("mp4")

        self.assertEqual(options["format"], "bv*+ba/b")
        self.assertEqual(options["merge_output_format"], "mp4")

    def test_quality_limit_is_preserved_for_mp4(self):
        options = self.download_with_options("mp4", "720")

        self.assertEqual(options["format"], "bv*[height<=720]+ba/b[height<=720]/b")
        self.assertEqual(options["merge_output_format"], "mp4")

    def test_other_output_formats_keep_mkv_as_intermediate(self):
        options = self.download_with_options("webm")

        self.assertEqual(options["merge_output_format"], "mkv")

    def test_missing_ffmpeg_error_is_explained_clearly(self):
        message = extractors._explain(
            RuntimeError("You have requested merging of multiple formats but ffmpeg is not installed.")
        )
        self.assertIn("FFmpeg", message)
        self.assertNotIn("login", message.lower())


if __name__ == "__main__":
    unittest.main()
