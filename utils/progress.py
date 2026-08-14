import time
from utils.helpers import format_bytes

def format_time(seconds):
    seconds = int(seconds)
    mins, secs = divmod(seconds, 60)
    hours, mins = divmod(mins, 60)
    if hours > 0:
        return f"{hours:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"

async def update_progress_message(message, action, percent, current_str, total_str, speed_str, eta_str, header_text="", reply_markup=None):
    """
    Standardized progress bar updater for Telegram.
    """
    now = time.time()
    if not hasattr(message, 'last_update_time'):
        message.last_update_time = 0
        
    # Update every 3 seconds to avoid FloodWait
    if now - message.last_update_time < 3 and percent < 100:
        return
        
    message.last_update_time = now
    
    filled = int(percent / 10)
    bar = "█" * filled + "░" * (10 - filled)
    
    text = (
        f"{header_text}\n\n"
        f"{action}\n"
        f"`{bar} {percent:.1f}%`\n"
        f"{'Downloaded' if 'Download' in action else 'Uploaded'}: {current_str} / {total_str}\n"
        f"Speed: {speed_str}\n"
        f"ETA: {eta_str}"
    )
    
    try:
        await message.edit_text(text, reply_markup=reply_markup)
    except Exception:
        pass

async def pyrogram_progress(current, total, start_time, message, header_text, reply_markup=None):
    """
    Progress callback for Pyrogram's send_video
    """
    percent = (current / total) * 100 if total > 0 else 0
    elapsed = time.time() - start_time
    speed_bytes = current / elapsed if elapsed > 0 else 0
    eta_seconds = (total - current) / speed_bytes if speed_bytes > 0 else 0
    
    current_str = format_bytes(current)
    total_str = format_bytes(total)
    speed_str = format_bytes(speed_bytes) + "/s"
    eta_str = format_time(eta_seconds)
    
    await update_progress_message(
        message=message,
        action="Uploading...",
        percent=percent,
        current_str=current_str,
        total_str=total_str,
        speed_str=speed_str,
        eta_str=eta_str,
        header_text=header_text,
        reply_markup=reply_markup
    )
