import re
import uuid
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from config import Config
from core.hariom_api import HariomAPI
from utils.state import user_state

def get_quality_keyboard(task_id):
    """Returns standard quality selection keyboard"""
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("1080p", callback_data=f"qual_{task_id}_1080p"),
            InlineKeyboardButton("720p", callback_data=f"qual_{task_id}_720p")
        ],
        [
            InlineKeyboardButton("480p", callback_data=f"qual_{task_id}_480p"),
            InlineKeyboardButton("360p", callback_data=f"qual_{task_id}_360p")
        ],
        [
            InlineKeyboardButton("Best (Auto)", callback_data=f"qual_{task_id}_best")
        ],
        [
            InlineKeyboardButton("❌ Cancel", callback_data=f"cancel_{task_id}")
        ]
    ])

def get_episodes_keyboard(task_id, page=0, episodes_per_page=50):
    """Returns paginated episode selection keyboard"""
    data = user_state.get_data(task_id)
    if not data:
        return None
        
    episodes = data['episodes']
    selected = data['selected_eps']
    
    total_eps = len(episodes)
    total_pages = (total_eps + episodes_per_page - 1) // episodes_per_page
    
    start_idx = page * episodes_per_page
    end_idx = min(start_idx + episodes_per_page, total_eps)
    
    current_page_eps = episodes[start_idx:end_idx]
    
    keyboard = []
    row = []
    
    # Build episode grid (5 per row)
    for ep in current_page_eps:
        ep_num = ep['episode']
        # ✅ mark if selected
        btn_text = f"✅ EP {ep_num}" if ep_num in selected else f"EP {ep_num}"
        row.append(InlineKeyboardButton(btn_text, callback_data=f"toggle_{task_id}_{ep_num}_{page}"))
        
        if len(row) == 5:
            keyboard.append(row)
            row = []
            
    if row:
        keyboard.append(row)
        
    # Pagination controls
    nav_row = []
    if page > 0:
        nav_row.append(InlineKeyboardButton("⬅️ Prev", callback_data=f"page_{task_id}_{page-1}"))
    if page < total_pages - 1:
        nav_row.append(InlineKeyboardButton("Next ➡️", callback_data=f"page_{task_id}_{page+1}"))
        
    if nav_row:
        keyboard.append(nav_row)
        
    # Actions
    keyboard.append([
        InlineKeyboardButton("✅ Select All (Page)", callback_data=f"selectall_{task_id}_{page}"),
        InlineKeyboardButton("🗑 Clear Selection", callback_data=f"clear_{task_id}_{page}")
    ])
    
    sel_count = len(selected)
    keyboard.append([
        InlineKeyboardButton(f"▶️ Continue ({sel_count} Selected)", callback_data=f"continue_{task_id}")
    ])
    
    keyboard.append([
        InlineKeyboardButton("❌ Cancel", callback_data=f"cancel_{task_id}")
    ])
    
    return InlineKeyboardMarkup(keyboard)

@Client.on_message(filters.regex(r"https?://(?:www\.)?hariom\.app/media/.+") & filters.private)
async def handle_url(client: Client, message: Message):
    if message.from_user.id != Config.ADMIN_ID:
        return
        
    url = message.text.strip()
    msg = await message.reply("🔄 **Analyzing URL, please wait...**")
    
    import asyncio
    api = HariomAPI()
    data, error = await asyncio.to_thread(api.fetch_data, url)
    
    if error or not data:
        import os
        error_file = os.path.join(Config.BASE_DIR, "error.txt")
        with open(error_file, "a", encoding="utf-8") as f:
            f.write(f"Extract Error for {url}: {error}\n")
            
        await msg.edit_text("❌ **Failed to process this URL.**\nPlease make sure the link is correct or try again later.")
        return
        
    task_id = str(uuid.uuid4())[:8]
    
    # Store session data
    user_state.set_data(task_id, {
        "url": url,
        "show_title": data['title'],
        "episodes": data['episodes'],
        "thumbnail": data['thumbnail'],
        "is_series": data['is_series'],
        "selected_eps": set(),
        "quality": None,
        "status": "selecting"
    })
    
    if not data['is_series']:
        # Single Movie / Video
        # Auto-select the only item
        user_state.update_data(task_id, {"selected_eps": {data['episodes'][0]['episode']}})
        
        text = (
            f"🎬 **{data['title']}**\n\n"
            f"**Type:** Single Video\n\n"
            "👇 **Please select video quality:**"
        )
        await msg.edit_text(text, reply_markup=get_quality_keyboard(task_id))
    else:
        # Multiple Episodes
        total_eps = len(data['episodes'])
        text = (
            f"📺 **{data['title']}**\n\n"
            f"**Total Episodes:** {total_eps}\n\n"
            "👇 **Please select the episodes you want to download:**"
        )
        await msg.edit_text(text, reply_markup=get_episodes_keyboard(task_id, page=0))
