from pyrogram import Client, filters
from pyrogram.types import Message
import logging
from config import Config
@Client.on_message(filters.command("start") & filters.private)
async def start_cmd(client: Client, message: Message):
    if message.from_user.id != Config.ADMIN_ID:
        await message.reply("🚫 You are not authorized to use this bot.")
        return
        
    welcome_text = (
        f"👋 **Welcome to {Config.GROUP_NAME} Video Downloader Bot!**\n\n"
        "Send me a valid Hariom media URL to begin.\n"
        "I will extract the episodes, let you select quality, and upload them directly here.\n\n"
        "Send /help if you need assistance."
    )
    await message.reply(welcome_text)

@Client.on_message(filters.command("help") & filters.private)
async def help_cmd(client: Client, message: Message):
    if message.from_user.id != Config.ADMIN_ID:
        return
        
    help_text = (
        "**🛠 How to use this bot:**\n\n"
        "1. Send a URL (e.g., `https://hariom.app/media/...`)\n"
        "2. The bot will analyze if it's a single video or series.\n"
        "3. For series, select the episodes you want to download.\n"
        "4. Choose video quality (e.g., 1080p, 720p).\n"
        "5. The bot will download, add custom SBRips metadata, and upload directly to Telegram.\n\n"
        "**🖼 Thumbnail Management:**\n"
        "• Send any photo to set it as a custom thumbnail.\n"
        "• Use /viewthumb to see the current thumbnail.\n"
        "• Use /delthumb to remove it and use default thumbnails.\n\n"
        "**Note:** Please wait for a batch process to finish before sending a new URL."
    )
    await message.reply(help_text)

@Client.on_message(filters.photo & filters.private)
async def handle_photo(client: Client, message: Message):
    if message.from_user.id != Config.ADMIN_ID:
        return
        
    msg = await message.reply("🔄 **Saving custom thumbnail...**")
    
    import os
    thumb_path = os.path.join(Config.BASE_DIR, "custom_thumb.jpg")
    
    await message.download(file_name=thumb_path)
    
    await msg.edit_text("✅ **Custom thumbnail saved successfully!**\nThis will be used for all future video uploads.\nSend /viewthumb to see it, or /delthumb to remove it.")

@Client.on_message(filters.command("viewthumb") & filters.private)
async def view_thumb_cmd(client: Client, message: Message):
    if message.from_user.id != Config.ADMIN_ID:
        return
        
    import os
    thumb_path = os.path.join(Config.BASE_DIR, "custom_thumb.jpg")
    
    if os.path.exists(thumb_path):
        await message.reply_photo(photo=thumb_path, caption="🖼 **This is your current custom thumbnail.**\nIt will be used for all uploads.")
    else:
        await message.reply("⚠️ **No custom thumbnail found.**\nThe bot is currently using default episode thumbnails. Send a photo to set one.")

@Client.on_message(filters.command("delthumb") & filters.private)
async def del_thumb_cmd(client: Client, message: Message):
    if message.from_user.id != Config.ADMIN_ID:
        return
        
    import os
    thumb_path = os.path.join(Config.BASE_DIR, "custom_thumb.jpg")
    
    if os.path.exists(thumb_path):
        os.remove(thumb_path)
        await message.reply("🗑 **Custom thumbnail deleted!**\nThe bot will now use the default episode thumbnails from the website.")
    else:
        await message.reply("⚠️ **No custom thumbnail found.**")
