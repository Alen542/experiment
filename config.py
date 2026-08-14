import os
from dotenv import load_dotenv

# Base directory of the bot (the 'bot' folder itself)
_base_dir = os.path.dirname(os.path.abspath(__file__))

# Load environment variables from bot/.env
load_dotenv(os.path.join(_base_dir, ".env"))

class Config:
    BASE_DIR = _base_dir
    # Telegram credentials from .env
    API_ID = int(os.environ.get("API_ID", 0))
    API_HASH = os.environ.get("API_HASH", "")
    BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
    ADMIN_ID = int(os.environ.get("ADMIN_ID", 0))
    
    # Paths (Strictly inside the bot folder)
    # Storage Directories
    SESSION_DIR = os.path.join(BASE_DIR, "hariom_profile") # Playwright
    PYROGRAM_SESSION_DIR = os.path.join(BASE_DIR, "sessions") # Telegram Session
    TEMP_COOKIES_DIR = os.path.join(BASE_DIR, "cookies") # Temp yt-dlp cookies
    DOWNLOAD_DIR = os.path.join(BASE_DIR, "downloads")
    COOKIE_FILE = os.path.join(BASE_DIR, "ls.txt")
    
    # Ensure download directory exists inside bot/
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    
    # Formatting
    GROUP_NAME = "SBRips"
    PLATFORM = "Hariom"
    SOURCE = "WEB-DL"
    LANGUAGE = "Hin"
    AUDIO_CODEC = "AAC.2.0"
    VIDEO_CODEC = "x264"
