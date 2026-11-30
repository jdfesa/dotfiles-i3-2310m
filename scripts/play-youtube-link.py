#!/usr/bin/python3
"""Play one public YouTube link with mpv from the existing Rofi launcher."""

import argparse
from pathlib import Path
import os
import re
import subprocess
from urllib.parse import parse_qs, urlsplit


ROFI = "/usr/bin/rofi"
MPV = "/usr/bin/mpv"
RUNTIME = Path("/opt/bgh-youtube-player")
YT_DLP = RUNTIME / "yt-dlp"
DENO = RUNTIME / "deno"
MODES = ("Audio Only", "Video")
VIDEO_ID = r"[A-Za-z0-9_-]{11}"
HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}
H264 = "bestvideo[height<=720][fps<=60][vcodec^=avc1]"
AAC = "bestaudio[acodec^=mp4a]"


def video_url(value):
    text = value.strip()
    if len(text) > 4096 or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in text):
        raise ValueError("Paste one HTTPS YouTube video or live link.")
    try:
        parsed = urlsplit(text)
        host = parsed.hostname
        if parsed.scheme != "https" or parsed.netloc.lower() != host:
            raise ValueError
        if host == "youtu.be":
            match = re.fullmatch(rf"/({VIDEO_ID})/?", parsed.path)
            video = match[1] if match else None
        elif host in HOSTS and parsed.path == "/watch":
            ids = parse_qs(parsed.query, keep_blank_values=True, max_num_fields=48).get("v", [])
            video = ids[0] if len(ids) == 1 else None
        elif host in HOSTS:
            match = re.fullmatch(rf"/(?:live|shorts)/({VIDEO_ID})/?", parsed.path)
            video = match[1] if match else None
        else:
            video = None
        if video is None or re.fullmatch(VIDEO_ID, video) is None:
            raise ValueError
    except ValueError:
        raise ValueError("Paste one HTTPS YouTube video or live link, not a playlist.") from None
    return f"https://www.youtube.com/watch?v={video}"


def mpv_command(url, mode):
    if mode not in MODES:
        raise ValueError("Choose Audio Only or Video.")
    command = [
        MPV, "--no-config", "--no-input-terminal", "--force-window=immediate",
        "--ao=alsa", "--vo=gpu", "--gpu-api=opengl", "--gpu-context=x11egl",
        "--x11-name=bgh-youtube-player",
        f"--ytdl-raw-options=ignore-config=,no-playlist=,js-runtimes=deno:{DENO}",
    ]
    script_options = f"ytdl_hook-ytdl_path={YT_DLP}"
    if mode == "Audio Only":
        command.extend(("--vid=no", "--audio-display=no", f"--ytdl-format={AAC}/bestaudio/best"))
        script_options += ",osc-audioonlyscreen=yes,osc-visibility=always,osc-fadeduration=0"
    else:
        command.extend(("--hwdec=vaapi-copy", "--hwdec-codecs=h264",
                        f"--ytdl-format={H264}+{AAC}/{H264}+bestaudio/"
                        "best[height<=720][fps<=60][vcodec^=avc1]"))
    return [*command, f"--script-opts={script_options}", "--", url]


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
        url = video_url(value)
    except ValueError as exc:
        show_error(str(exc))
        return 1
    mode = prompt(["-p", "Playback Mode", "-no-custom", "-lines", "2"], "\n".join(MODES) + "\n")
    if mode not in MODES:
        return 0
    if arguments.preview:
        print(f"Playback not started: {mode}.")
        return 0
    if not all(os.access(program, os.X_OK) for program in (MPV, YT_DLP, DENO)):
        show_error("The YouTube player is not ready. Install mpv, yt-dlp and Deno first.")
        return 1
    try:
        os.execv(MPV, mpv_command(url, mode))
    except OSError:
        show_error("Could not start mpv.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
