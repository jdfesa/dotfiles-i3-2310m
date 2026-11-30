"""Validate URL boundaries and launch intent without remotely playing media."""

import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]


def load_script(filename):
    path = ROOT / "scripts" / filename
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PLAYBACK = load_script("youtube-playback.py")
PLAYER = load_script("play-youtube-link.py")
ID = "aqz-KE-bpKQ"
WATCH = f"https://www.youtube.com/watch?v={ID}"
BINARIES = {"mpv": "portable/mpv", "yt_dlp": "portable/yt-dlp", "deno": "portable/deno"}


class PlaybackCoreTests(unittest.TestCase):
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
                self.assertEqual(PLAYBACK.video_id_from_url(link), ID)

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
                PLAYBACK.video_id_from_url(link)

    def test_argument_builder_accepts_only_video_ids_and_known_modes(self):
        for invalid_id in ("--script=no", WATCH, ID + "\n"):
            with self.subTest(video_id=invalid_id), self.assertRaises(ValueError):
                PLAYBACK.mpv_command(invalid_id, PLAYBACK.AUDIO_ONLY, **BINARIES)
        with self.assertRaises(ValueError):
            PLAYBACK.mpv_command(ID, "Other", **BINARIES)

    def test_core_can_build_audio_argv_without_desktop_policy(self):
        args = PLAYBACK.mpv_command(ID, PLAYBACK.AUDIO_ONLY, **BINARIES)
        self.assertEqual(args[0], BINARIES["mpv"])
        self.assertIn("--vid=no", args)
        self.assertIn("--audio-display=no", args)
        self.assertFalse(any(arg.startswith(("--hwdec", "--ao=", "--vo=", "--force-window")) for arg in args))
        self.assertIn("--script-opts=ytdl_hook-ytdl_path=portable/yt-dlp", args)
        self.assertIn("--ytdl-raw-options=ignore-config=,no-playlist=,js-runtimes=deno:portable/deno", args)
        self.assertEqual(args[-2:], ["--", WATCH])

    def test_video_format_is_constrained_and_hardware_is_injected(self):
        args = PLAYBACK.mpv_command(
            ID, PLAYBACK.VIDEO, **BINARIES, platform_options=("--vo=gpu",),
            video_options=("--hwdec=auto",), audio_script_options=("osc-audioonlyscreen=yes",),
        )
        self.assertIn("--vo=gpu", args)
        self.assertIn("--hwdec=auto", args)
        self.assertFalse(any("audioonlyscreen" in arg or "vaapi" in arg for arg in args))
        selector = next(arg for arg in args if arg.startswith("--ytdl-format="))
        self.assertIn("[height<=720][fps<=60][vcodec^=avc1]", selector)
        self.assertTrue(all("vcodec^=avc1" in part for part in selector.split("/")))
        self.assertEqual(args[-2:], ["--", WATCH])

    def test_neither_mode_imports_player_config_or_browser_cookies(self):
        for mode in (PLAYBACK.AUDIO_ONLY, PLAYBACK.VIDEO):
            args = PLAYBACK.mpv_command(ID, mode, **BINARIES)
            self.assertIn("--no-config", args)
            self.assertFalse(any("cookie" in arg for arg in args))


class DesktopAdapterTests(unittest.TestCase):
    def test_cancelled_paste_does_not_load_playback(self):
        with (patch.object(PLAYER, "prompt", return_value=None),
              patch.object(PLAYER, "load_playback") as load_playback):
            self.assertEqual(PLAYER.main([]), 0)
            load_playback.assert_not_called()

    def test_missing_core_reports_one_gui_error_without_launching(self):
        with (patch.object(PLAYER, "prompt", return_value=WATCH) as prompt,
              patch.object(PLAYER, "load_playback", side_effect=FileNotFoundError),
              patch.object(PLAYER, "show_error") as error,
              patch.object(PLAYER.os, "execv") as execv):
            self.assertEqual(PLAYER.main([]), 1)
            prompt.assert_called_once()
            error.assert_called_once_with("Could not load the YouTube playback module.")
            execv.assert_not_called()

    def test_invalid_paste_never_reaches_mode_selection(self):
        with (patch.object(PLAYER, "prompt", return_value="file:///etc/passwd") as prompt,
              patch.object(PLAYER, "show_error") as error,
              patch.object(PLAYER.os, "execv") as execv):
            self.assertEqual(PLAYER.main([]), 1)
            prompt.assert_called_once()
            error.assert_called_once()
            execv.assert_not_called()

    def test_cancel_or_preview_never_executes(self):
        for entries, cli in (([WATCH, None], []), ([WATCH, "Audio Only"], ["--preview"])):
            with (
                self.subTest(entries=entries, cli=cli),
                patch.object(PLAYER, "prompt", side_effect=entries) as prompt,
                patch.object(PLAYER.os, "access") as access,
                patch.object(PLAYER.os, "execv") as execv,
                patch("builtins.print"),
            ):
                self.assertEqual(PLAYER.main(cli), 0)
                access.assert_not_called()
                execv.assert_not_called()
                self.assertEqual(prompt.call_args.args[1], "Audio Only\nVideo\n")

    def launch_arguments(self, label):
        with (
            patch.object(PLAYER, "prompt", side_effect=[f"https://youtu.be/{ID}?si=example", label]),
            patch.object(PLAYER.os, "access", return_value=True),
            patch.object(PLAYER.os, "execv") as execv,
        ):
            PLAYER.main([])
            execv.assert_called_once()
            executable, args = execv.call_args.args
        self.assertEqual(executable, "/usr/bin/mpv")
        self.assertEqual(args[-2:], ["--", WATCH])
        self.assertIn("--ao=alsa", args)
        self.assertIn("--gpu-context=x11egl", args)
        return args

    def test_audio_keeps_native_window_and_controls_without_video_decode(self):
        args = self.launch_arguments("Audio Only")
        self.assertIn("--force-window=immediate", args)
        self.assertIn("--vid=no", args)
        self.assertTrue(any("osc-audioonlyscreen=yes" in arg for arg in args))
        self.assertFalse(any(arg.startswith("--hwdec") for arg in args))

    def test_video_selects_local_vaapi_profile(self):
        args = self.launch_arguments("Video")
        self.assertIn("--hwdec=vaapi-copy", args)
        self.assertIn("--hwdec-codecs=h264", args)
        self.assertFalse(any("audioonlyscreen" in arg for arg in args))


if __name__ == "__main__":
    unittest.main()
