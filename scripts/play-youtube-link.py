#!/usr/bin/python3 -B
"""Play one public YouTube link with mpv from the existing Rofi launcher."""

import argparse
import importlib.util
import os
from pathlib import Path
import subprocess


ROFI = "/usr/bin/rofi"
MPV = "/usr/bin/mpv"
RUNTIME = Path("/opt/bgh-youtube-player")
YT_DLP = RUNTIME / "yt-dlp"
DENO = RUNTIME / "deno"
DESKTOP_OPTIONS = (
    "--force-window=immediate", "--ao=alsa", "--vo=gpu",
    "--gpu-api=opengl", "--gpu-context=x11egl", "--x11-name=bgh-youtube-player",
)
VIDEO_OPTIONS = ("--hwdec=vaapi-copy", "--hwdec-codecs=h264")
AUDIO_CONTROLS = ("osc-audioonlyscreen=yes", "osc-visibility=always", "osc-fadeduration=0")


def load_playback():
    path = Path(__file__).resolve().with_name("youtube-playback.py")
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prompt(args, entries=""):
    result = subprocess.run([ROFI, "-dmenu", *args], input=entries, text=True, capture_output=True)
    return result.stdout.rstrip("\n") if result.returncode == 0 else None


def show_error(message):
    subprocess.run([ROFI, "-e", message], check=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Open a YouTube link in mpv.")
    parser.add_argument("--preview", action="store_true", help="show both prompts without starting playback")
    arguments = parser.parse_args(argv)
    value = prompt(["-p", "YouTube URL", "-mesg", "Paste one video or live link.", "-lines", "0"])
    if value is None or not value.strip():
        return 0
    try:
        playback = load_playback()
        video_id = playback.video_id_from_url(value)
    except (ImportError, OSError):
        show_error("Could not load the YouTube playback module.")
        return 1
    except ValueError as exc:
        show_error(str(exc))
        return 1
    modes = {"Audio Only": playback.AUDIO_ONLY, "Video": playback.VIDEO}
    label = prompt(["-p", "Playback Mode", "-no-custom", "-lines", "2"], "\n".join(modes) + "\n")
    if label not in modes:
        return 0
    if arguments.preview:
        print(f"Playback not started: {label}.")
        return 0
    if not all(os.access(program, os.X_OK) for program in (MPV, YT_DLP, DENO)):
        show_error("The YouTube player is not ready. Install mpv, yt-dlp and Deno first.")
        return 1
    try:
        os.execv(MPV, playback.mpv_command(
            video_id, modes[label], mpv=MPV, yt_dlp=YT_DLP, deno=DENO,
            platform_options=DESKTOP_OPTIONS, video_options=VIDEO_OPTIONS,
            audio_script_options=AUDIO_CONTROLS,
        ))
    except OSError:
        show_error("Could not start mpv.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
