"""Validate URL boundaries and launch intent without remotely playing media."""

import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("youtube_player", ROOT / "scripts/play-youtube-link.py")
PLAYER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PLAYER)
ID = "aqz-KE-bpKQ"
WATCH = f"https://www.youtube.com/watch?v={ID}"


class YoutubePlayerTests(unittest.TestCase):
    def test_normalizes_one_link_without_tracking_or_playlist(self):
        for link in (
            WATCH,
            WATCH + "&list=PLExample&t=42&si=example",
            f"  https://youtu.be/{ID}?si=example  \n",
            f"https://music.youtube.com/watch?v={ID}",
            f"https://www.youtube.com/live/{ID}?si=example",
            f"https://m.youtube.com/shorts/{ID}",
        ):
            with self.subTest(link=link):
                self.assertEqual(PLAYER.video_url(link), WATCH)

    def test_rejects_arbitrary_urls_inputs_and_ambiguous_ids(self):
        for link in (
            "", "/etc/passwd", "file:///etc/passwd", "--script=/tmp/script",
            f"http://youtu.be/{ID}", f"https://youtu.be.evil.test/{ID}",
            f"https://youtu.be@evil.test/{ID}", f"https://bad@youtu.be/{ID}",
            f"https://youtu.be:443/{ID}", f"https://www.youtube.com/watch?v={ID}&v=another-id0",
            "https://www.youtube.com/playlist?list=PLExample",
            f"https://www.you\ntube.com/watch?v={ID}", WATCH + "; echo example",
            WATCH + "%00",
        ):
            with self.subTest(link=link), self.assertRaises(ValueError):
                PLAYER.video_url(link)

    def test_audio_keeps_controls_but_does_not_decode_video(self):
        args = PLAYER.mpv_command(WATCH, "Audio Only")
        self.assertIn("--vid=no", args)
        self.assertIn("--audio-display=no", args)
        self.assertIn("--force-window=immediate", args)
        self.assertTrue(any("osc-audioonlyscreen=yes" in arg for arg in args))
        self.assertFalse(any(arg.startswith("--hwdec") for arg in args))
        self.assertEqual(args[-2:], ["--", WATCH])

    def test_video_restricts_format_and_selects_hardware_decoder(self):
        args = PLAYER.mpv_command(WATCH, "Video")
        self.assertIn("--hwdec=vaapi-copy", args)
        self.assertIn("--hwdec-codecs=h264", args)
        self.assertIn("--gpu-context=x11egl", args)
        selector = next(arg for arg in args if arg.startswith("--ytdl-format="))
        self.assertIn("[height<=720][fps<=60][vcodec^=avc1]", selector)
        self.assertTrue(all("vcodec^=avc1" in part for part in selector.split("/")))
        self.assertEqual(args[-2:], ["--", WATCH])
        with self.assertRaises(ValueError):
            PLAYER.mpv_command(WATCH, "Other")

    def test_neither_mode_imports_player_config_or_browser_cookies(self):
        for mode in PLAYER.MODES:
            args = PLAYER.mpv_command(WATCH, mode)
            self.assertIn("--no-config", args)
            self.assertIn("--ao=alsa", args)
            self.assertTrue(any("ignore-config=,no-playlist=" in arg for arg in args))
            self.assertFalse(any("cookie" in arg for arg in args))

    def test_cancel_or_preview_never_executes(self):
        for entries, cli in (([None], []), ([WATCH, None], []), ([WATCH, "Audio Only"], ["--preview"])):
            with (
                self.subTest(entries=entries, cli=cli),
                patch.object(PLAYER, "prompt", side_effect=entries) as prompt,
                patch.object(PLAYER.os, "execv") as execv,
                patch("builtins.print"),
            ):
                self.assertEqual(PLAYER.main(cli), 0)
                execv.assert_not_called()
                if len(entries) > 1:
                    self.assertEqual(prompt.call_args.args[1], "Audio Only\nVideo\n")

    def test_only_a_valid_selected_mode_can_launch(self):
        with (
            patch.object(PLAYER, "prompt", side_effect=[WATCH, "Video"]),
            patch.object(PLAYER.os, "access", return_value=True),
            patch.object(PLAYER.os, "execv") as execv,
        ):
            PLAYER.main([])
            execv.assert_called_once_with(PLAYER.MPV, PLAYER.mpv_command(WATCH, "Video"))


if __name__ == "__main__":
    unittest.main()
