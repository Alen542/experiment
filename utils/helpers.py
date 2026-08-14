import re
import math
import time
import subprocess
from config import Config

def clean_title(title):
    """Removes special characters and replaces spaces with dots for scene naming"""
    # Remove 'Episode X:' prefix if exists
    title = re.sub(r'^Episode\s+\d+:\s*', '', title, flags=re.IGNORECASE)
    # Remove special characters
    title = re.sub(r'[^a-zA-Z0-9\s]', '', title)
    # Replace multiple spaces with single space, then replace with dot
    title = re.sub(r'\s+', '.', title.strip())
    return title

def generate_filename(show_title, season_num, episode_num, ep_title, resolution):
    """Generates the professional scene release filename"""
    c_show = clean_title(show_title)
    c_ep = clean_title(ep_title)
    
    # Format S01E01
    s_str = f"S{int(season_num):02d}" if season_num else "S01"
    e_str = f"E{int(episode_num):02d}" if episode_num else "E01"
    
    parts = [
        c_show,
        f"{s_str}{e_str}",
        c_ep,
        resolution,
        Config.PLATFORM,
        Config.SOURCE,
        Config.LANGUAGE,
        Config.AUDIO_CODEC,
        Config.VIDEO_CODEC,
        Config.GROUP_NAME
    ]
    
    # Remove any empty parts
    parts = [p for p in parts if p]
    filename = ".".join(parts) + ".mp4"
    return filename

def format_bytes(size):
    """Converts bytes to readable format"""
    if not size:
        return "0 B"
    size = int(size)
    power = 2**10
    n = 0
    power_labels = {0: '', 1: 'K', 2: 'M', 3: 'G', 4: 'T'}
    while size > power:
        size /= power
        n += 1
    return f"{size:.2f} {power_labels[n]}B"

def format_time(seconds):
    """Converts seconds to HH:MM:SS"""
    if not seconds:
        return "00:00"
    seconds = int(seconds)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"

def get_video_duration(file_path):
    """Uses ffprobe to get exact video duration in seconds"""
    try:
        cmd = [
            "ffprobe", "-v", "error", 
            "-show_entries", "format=duration", 
            "-of", "default=noprint_wrappers=1:nokey=1", 
            file_path
        ]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        return int(float(result.stdout.strip()))
    except Exception:
        return 0

