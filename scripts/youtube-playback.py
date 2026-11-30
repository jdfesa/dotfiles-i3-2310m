"""Validate a YouTube video ID and build mpv arguments without desktop I/O."""

import re
from urllib.parse import parse_qs, urlsplit


AUDIO_ONLY = "audio-only"
VIDEO = "video"
VIDEO_ID = r"[A-Za-z0-9_-]{11}"
HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}
H264_FILTER = "[height<=720][fps<=60][vcodec^=avc1]"
H264 = f"bestvideo{H264_FILTER}"
AAC = "bestaudio[acodec^=mp4a]"


def video_id_from_url(value: str) -> str:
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
    return video


def mpv_command(video_id: str, mode: str, *, mpv, yt_dlp, deno, platform_options=(),
                video_options=(), audio_script_options=()) -> list[str]:
    """Build argv from a video ID; paths and platform options come from a trusted caller."""
    if mode not in (AUDIO_ONLY, VIDEO):
        raise ValueError("Choose Audio Only or Video.")
    if re.fullmatch(VIDEO_ID, video_id) is None:
        raise ValueError("Invalid YouTube video ID.")
    command = [
        str(mpv), "--no-config", "--no-input-terminal", *platform_options,
        f"--ytdl-raw-options=ignore-config=,no-playlist=,js-runtimes=deno:{deno}",
    ]
    script_options = [f"ytdl_hook-ytdl_path={yt_dlp}"]
    if mode == AUDIO_ONLY:
        command.extend(("--vid=no", "--audio-display=no", f"--ytdl-format={AAC}/bestaudio/best"))
        script_options.extend(audio_script_options)
    else:
        command.extend((*video_options,
                        f"--ytdl-format={H264}+{AAC}/{H264}+bestaudio/best{H264_FILTER}"))
    return [*command, f"--script-opts={','.join(script_options)}", "--",
            f"https://www.youtube.com/watch?v={video_id}"]
