import os
import asyncio
import time
import requests
from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, Message, InlineKeyboardMarkup, InlineKeyboardButton
from config import Config
from utils.state import user_state
from utils.helpers import generate_filename, format_bytes, format_time, get_video_duration
from utils.progress import update_progress_message, pyrogram_progress
from core.video_processor import VideoProcessor

# Helper to import downloader keyboards avoiding circular imports
def get_eps_kb(task_id, page):
    from plugins.downloader import get_episodes_keyboard
    return get_episodes_keyboard(task_id, page)

def get_qual_kb(task_id):
    from plugins.downloader import get_quality_keyboard
    return get_quality_keyboard(task_id)

@Client.on_callback_query(filters.regex(r"^toggle_"))
async def cb_toggle(client: Client, query: CallbackQuery):
    _, task_id, ep_num, page = query.data.split("_")
    ep_num, page = int(ep_num), int(page)
    
    data = user_state.get_data(task_id)
    if not data:
        await query.answer("Session expired.", show_alert=True)
        return
        
    selected = data['selected_eps']
    if ep_num in selected:
        selected.remove(ep_num)
    else:
        selected.add(ep_num)
        
    user_state.update_data(task_id, {"selected_eps": selected})
    await query.edit_message_reply_markup(reply_markup=get_eps_kb(task_id, page))

@Client.on_callback_query(filters.regex(r"^page_"))
async def cb_page(client: Client, query: CallbackQuery):
    _, task_id, page = query.data.split("_")
    page = int(page)
    await query.edit_message_reply_markup(reply_markup=get_eps_kb(task_id, page))

@Client.on_callback_query(filters.regex(r"^selectall_"))
async def cb_select_all(client: Client, query: CallbackQuery):
    _, task_id, page = query.data.split("_")
    page = int(page)
    
    data = user_state.get_data(task_id)
    if not data:
        return
        
    start_idx = page * 50
    end_idx = start_idx + 50
    current_page_eps = data['episodes'][start_idx:end_idx]
    
    selected = data['selected_eps']
    for ep in current_page_eps:
        selected.add(ep['episode'])
        
    user_state.update_data(task_id, {"selected_eps": selected})
    await query.edit_message_reply_markup(reply_markup=get_eps_kb(task_id, page))

@Client.on_callback_query(filters.regex(r"^clear_"))
async def cb_clear(client: Client, query: CallbackQuery):
    _, task_id, page = query.data.split("_")
    page = int(page)
    
    data = user_state.get_data(task_id)
    if not data:
        return
        
    user_state.update_data(task_id, {"selected_eps": set()})
    await query.edit_message_reply_markup(reply_markup=get_eps_kb(task_id, page))

@Client.on_callback_query(filters.regex(r"^cancel_"))
async def cb_cancel(client: Client, query: CallbackQuery):
    _, task_id = query.data.split("_")
    
    user_state.update_data(task_id, {"status": "cancelled"})
    await query.answer("Cancelling batch... Please wait.", show_alert=True)

@Client.on_callback_query(filters.regex(r"^continue_"))
async def cb_continue(client: Client, query: CallbackQuery):
    _, task_id = query.data.split("_")
    data = user_state.get_data(task_id)
    if not data:
        await query.answer("Session expired.", show_alert=True)
        return
        
    if len(data['selected_eps']) == 0:
        await query.answer("Please select at least one episode!", show_alert=True)
        return
        
    text = (
        f"📺 **{data['show_title']}**\n"
        f"✅ Selected Episodes: {len(data['selected_eps'])}\n\n"
        "👇 **Please select video quality:**"
    )
    await query.edit_message_text(text, reply_markup=get_qual_kb(task_id))

@Client.on_callback_query(filters.regex(r"^qual_"))
async def cb_quality(client: Client, query: CallbackQuery):
    _, task_id, quality = query.data.split("_")
    
    data = user_state.get_data(task_id)
    if not data:
        await query.answer("Session expired.", show_alert=True)
        return
        
    user_state.update_data(task_id, {"quality": quality})
    
    await query.answer("Starting download... Please wait!")
    
    # Start Batch Processing
    asyncio.create_task(process_batch(client, query.message, task_id))
    
async def process_batch(client: Client, message: Message, task_id: str):
    data = user_state.get_data(task_id)
    
    selected_nums = sorted(list(data['selected_eps']))
    eps_to_process = [ep for ep in data['episodes'] if ep['episode'] in selected_nums]
    
    total = len(eps_to_process)
    success, skipped, failed = 0, 0, 0
    failed_reasons = []
    
    processor = VideoProcessor()
    
    # Delete the original keyboard message to keep chat clean
    try:
        await message.delete()
    except:
        pass
    
    for idx, ep in enumerate(eps_to_process, 1):
        # Check if cancelled
        if user_state.get_data(task_id).get("status") == "cancelled":
            break
            
        ep_num = ep['episode']
        ep_name = ep['name']
        
        # Build Filename
        fname = generate_filename(
            data['show_title'], 
            ep['season'], 
            ep_num, 
            ep_name, 
            data['quality']
        )
        
        # Generate Episode URL from the slug if possible, or fallback
        # Wait, the episode dictionary from api gives us slug or m3u8.
        # But we need the direct episode URL to run playwright!
        series_base = data['url'].split('?')[0]
        # Actually for single video, the URL is the URL itself
        if data['is_series']:
            ep_url = f"{series_base}/{ep['slug']}" if ep.get('slug') else data['url']
        else:
            ep_url = data['url']
            
        progress_msg = f"🔄 **Processing Episode {idx} / {total}**\n\n🎬 **Title:** {ep_name}\n⏳ **Status:** Preparing Video..."
        cancel_kb = InlineKeyboardMarkup([[InlineKeyboardButton("❌ Cancel Batch", callback_data=f"cancel_{task_id}")]])
        
        # Send a fresh new message for this episode's progress at the bottom of the chat
        current_msg = await client.send_message(message.chat.id, progress_msg, reply_markup=cancel_kb)
        
        header_text = f"🔄 **Processing Episode {idx} / {total}**\n\n🎬 **Title:** {ep_name}"
        
        async def ytdl_progress_hook(d):
            await update_progress_message(
                message=current_msg,
                action="Downloading...",
                percent=d['percent'],
                current_str=f"{d['percent']}%",
                total_str=d['total'],
                speed_str=d['speed'],
                eta_str=d['eta'],
                header_text=header_text,
                reply_markup=cancel_kb
            )
        
        try:
            # 1. Download & Metadata
            final_mp4 = await processor.process_video(
                ep_url, data['quality'], fname, 
                task_id=task_id, api_m3u8=ep.get('m3u8'), ep_num=ep_num,
                progress_cb=ytdl_progress_hook
            )
            
            # 2. Upload to Telegram
            if user_state.get_data(task_id).get("status") == "cancelled":
                if os.path.exists(final_mp4): os.remove(final_mp4)
                break
                
            upload_start_time = time.time()
            
            # Thumbnail Logic
            custom_thumb = os.path.join(Config.BASE_DIR, "custom_thumb.jpg")
            default_thumb = os.path.join(Config.DOWNLOAD_DIR, f"thumb_{ep_num}.jpg")
            thumb_to_use = None
            
            if os.path.exists(custom_thumb):
                thumb_to_use = custom_thumb
            elif ep.get('thumbnail'):
                try:
                    r = requests.get(ep['thumbnail'], timeout=10)
                    if r.status_code == 200:
                        with open(default_thumb, "wb") as f:
                            f.write(r.content)
                        thumb_to_use = default_thumb
                except:
                    pass
            
            # Extract exact duration using ffprobe
            vid_duration = await asyncio.to_thread(get_video_duration, final_mp4)
            
            caption = f"`{fname}`"
            
            await client.send_video(
                chat_id=message.chat.id,
                video=final_mp4,
                caption=caption,
                file_name=fname,
                duration=vid_duration,
                width=1920,
                height=1080,
                thumb=thumb_to_use,
                supports_streaming=True,
                progress=pyrogram_progress,
                progress_args=(upload_start_time, current_msg, header_text, cancel_kb)
            )
            
            success += 1
            
            # Delete the progress message as the video is now successfully uploaded!
            try:
                await current_msg.delete()
            except:
                pass
                
            if os.path.exists(final_mp4):
                os.remove(final_mp4)
            if thumb_to_use == default_thumb and os.path.exists(default_thumb):
                os.remove(default_thumb)
                
        except Exception as e:
            failed += 1
            if "Cancelled by user" in str(e):
                failed_reasons.append(f"EP {ep_num} - Cancelled")
            else:
                failed_reasons.append(f"EP {ep_num} - Processing Error")
                # Log the actual technical error to file
                error_file = os.path.join(Config.BASE_DIR, "error.txt")
                with open(error_file, "a", encoding="utf-8") as f:
                    f.write(f"Batch Error (EP {ep_num}): {str(e)}\n")
                    
            # Delete progress message on failure as well, summary will show the failure
            try:
                await current_msg.delete()
            except:
                pass
            
    # Final Summary
    status = user_state.get_data(task_id).get("status")
    
    summary = f"📊 **Batch Completed**\n\n"
    if status == "cancelled":
        summary = f"🚫 **Batch Cancelled**\n\n"
        
    summary += (
        f"**Total Selected:** {total}\n"
        f"✅ **Uploaded:** {success}\n"
        f"⏭ **Skipped:** {skipped}\n"
        f"❌ **Failed:** {failed}\n\n"
    )
    
    if failed_reasons:
        summary += "**Errors:**\n" + "\n".join(failed_reasons)
        
    await client.send_message(message.chat.id, summary)
    user_state.clear_data(task_id)
