import os
import sys
import asyncio
import logging

# Set up logging to a file to prevent Windows terminal Unicode crashes
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("bot.log", encoding="utf-8")]
)

# Add parent directory to Python path to allow 'bot' module imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyrogram import Client, idle
from pyrogram.types import BotCommand
from config import Config

# Ensure required directories exist
os.makedirs(Config.DOWNLOAD_DIR, exist_ok=True)

if not Config.API_ID or not Config.API_HASH or not Config.BOT_TOKEN:
    print("[!] Missing Telegram API credentials in .env file!", flush=True)
    print("Please fill API_ID, API_HASH, and BOT_TOKEN in bot/.env", flush=True)
    exit(1)

# Ensure sessions directory exists
if not os.path.exists(os.path.join(Config.BASE_DIR, "sessions")):
    os.makedirs(os.path.join(Config.BASE_DIR, "sessions"))

# Initialize Pyrofork Client
app = Client(
    "sessions/HariomDownloaderBot",
    api_id=Config.API_ID,
    api_hash=Config.API_HASH,
    bot_token=Config.BOT_TOKEN,
    plugins=dict(root="plugins"),
    workdir=Config.BASE_DIR
)

async def run_bot():
    print(f"[*] Starting {Config.GROUP_NAME} Telegram Bot...", flush=True)
    
    # 🚨 CRITICAL FIX: If a webhook was set previously, Telegram will NOT send messages to local bot!
    print("[*] Clearing any existing Telegram Webhooks to ensure local delivery...", flush=True)
    import requests
    try:
        r = requests.post(f"https://api.telegram.org/bot{Config.BOT_TOKEN}/deleteWebhook", json={"drop_pending_updates": True}, timeout=5)
        print(f"[*] Webhook clear response: {r.json().get('description', 'OK')}", flush=True)
    except:
        pass

    await app.start()
    
    # Verify Bot Token and Connection
    try:
        me = await app.get_me()
        print(f"\n[SUCCESS] Connected to Telegram Servers!", flush=True)
        print(f"[SUCCESS] Bot Token Authorized! Logged in as: @{me.username} ({me.first_name})", flush=True)
    except Exception as e:
        print(f"\n[ERROR] Failed to authorize bot token: {e}", flush=True)
        
    print("[*] Registering bot commands in Telegram UI...", flush=True)
    commands = [
        BotCommand("start", "Start the bot"),
        BotCommand("help", "How to use the bot"),
        BotCommand("viewthumb", "View the current custom thumbnail"),
        BotCommand("delthumb", "Delete custom thumbnail")
    ]
    await app.set_bot_commands(commands)
    print("[SUCCESS] Bot commands registered!", flush=True)
    
    print("\n[*] Bot is running and ready! Send a message on Telegram to test.", flush=True)
    await idle()

if __name__ == "__main__":
    loop = asyncio.get_event_loop()
    loop.run_until_complete(run_bot())
