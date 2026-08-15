import os
import sys
import time
import json
import asyncio
import subprocess
import glob
import re
from playwright.sync_api import sync_playwright
from config import Config

class VideoProcessor:
    def __init__(self):
        pass

    def _extract_stream_info_sync(self, url, api_m3u8=None, ep_num=None):
        """Runs Playwright synchronously to grab m3u8 and CloudFront cookies via LocalStorage injection"""
        print(f"[*] Extracting stream for Episode {ep_num if ep_num else 'Single'} at {url}")
        m3u8_url = None
        if not os.path.exists(Config.TEMP_COOKIES_DIR):
            os.makedirs(Config.TEMP_COOKIES_DIR)
        cookie_file = os.path.join(Config.TEMP_COOKIES_DIR, f"temp_cookie_{int(time.time())}.txt")
        
        # Load LocalStorage data
        ls_data = {}
        if os.path.exists(Config.COOKIE_FILE):
            try:
                with open(Config.COOKIE_FILE, "r", encoding="utf-8") as f:
                    ls_content = f.read().strip()
                    if ls_content.startswith("'") and ls_content.endswith("'"):
                        ls_content = ls_content[1:-1]
                    if ls_content.startswith('"') and ls_content.endswith('"') and '\\"' in ls_content:
                        ls_data = json.loads(json.loads(ls_content))
                    else:
                        ls_data = json.loads(ls_content)
            except Exception as e:
                print(f"[!] Error reading ls.txt: {e}")
        
        with sync_playwright() as p:
            browser = p.chromium.launch_persistent_context(
                user_data_dir=Config.SESSION_DIR, 
                headless=True,
                args=["--mute-audio"]
            )
            page = browser.pages[0] if browser.pages else browser.new_page()
            page.set_viewport_size({"width": 1920, "height": 1080})
            user_agent = page.evaluate("navigator.userAgent")
            
            # Inject LocalStorage
            print("[*] Injecting session...")
            page.goto("https://hariom.app")
            page.wait_for_selector("body", timeout=10000)
            if ls_data:
                for k, v in ls_data.items():
                    safe_k = k.replace("'", "\\'")
                    safe_v = str(v).replace("'", "\\'").replace("\n", "\\n")
                    page.evaluate(f"localStorage.setItem('{safe_k}', '{safe_v}')")
            
            def handle_request(req):
                nonlocal m3u8_url
                if '.m3u8' in req.url and 'Promo' not in req.url and '.smil/playlist.m3u8' in req.url:
                    m3u8_url = req.url
                    
            page.on("request", handle_request)
            
            print("[*] Navigating to series/movie page...")
            page.goto(url)
            page.wait_for_selector("body")
            
            # Click episode card or play button to trigger video and CloudFront cookies
            page.wait_for_timeout(2000)
            if ep_num:
                locator = page.locator(f"#episode-{ep_num} .episode")
                if locator.count() > 0:
                    locator.scroll_into_view_if_needed()
                    page.wait_for_timeout(1000)
                    try:
                        locator.click(force=True)
                    except:
                        locator.evaluate("node => node.click()")
            else:
                try:
                    page.mouse.click(960, 540)
                except:
                    pass
                
            print("[*] Waiting for m3u8 and CloudFront cookies...")
            wait_range = 15 if api_m3u8 else 30
            for _ in range(wait_range):
                if m3u8_url:
                    break
                page.wait_for_timeout(1000)
                
            # CRITICAL: We MUST wait a few seconds AFTER m3u8 is intercepted (or after click) 
            # so the CloudFront cookies are fully set in the browser by the HTTP response!
            page.wait_for_timeout(4000)
                
            # Fallback to API m3u8 if intercepted fails, but we STILL need CloudFront cookies
            final_m3u8 = m3u8_url if m3u8_url else api_m3u8
                
            cookies = page.context.cookies()
            with open(cookie_file, "w") as f:
                f.write("# Netscape HTTP Cookie File\n\n")
                for c in cookies:
                    if c['name'].startswith("CloudFront"):
                        domain = c['domain']
                        include_sub = "TRUE" if domain.startswith('.') else "FALSE"
                        expires = int(c.get('expires', 0)) if c.get('expires') else 0
                        f.write(f"{domain}\t{include_sub}\t{c['path']}\tTRUE\t{expires}\t{c['name']}\t{c['value']}\n")
                        
            browser.close()
            
        return final_m3u8, cookie_file, user_agent

    async def process_video(self, url, quality, final_filename, task_id=None, progress_cb=None, api_m3u8=None, ep_num=None):
        """Async wrapper for the full processing pipeline"""
        # Step 1: Extract
        m3u8_url, cookie_file, user_agent = await asyncio.to_thread(self._extract_stream_info_sync, url, api_m3u8, ep_num)
        if not m3u8_url:
            raise Exception("Failed to extract m3u8 stream. URL might be invalid or geo-blocked.")
            
        from utils.state import user_state
        temp_mp4 = os.path.join(Config.DOWNLOAD_DIR, f"temp_{int(time.time())}.mp4")
        final_path = os.path.join(Config.DOWNLOAD_DIR, final_filename)
        
        # 1. Download with yt-dlp async
        q_val = quality.replace("p", "") if "p" in quality else "1080"
        format_str = f"bestvideo[height<={q_val}]+bestaudio/best[height<={q_val}]/best"
        if quality.lower() == "best":
            format_str = "best"
            
        ydl_cmd = [
            sys.executable, "-m", "yt_dlp",
            "--cookies", cookie_file,
            "--user-agent", user_agent,
            "--newline",
            "--concurrent-fragments", "10",
            "-f", format_str,
            "-o", temp_mp4,
            m3u8_url
        ]
        
        # Use exec to allow termination and pipe stdout for progress
        process = await asyncio.create_subprocess_exec(
            *ydl_cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT
        )
        
        async def read_stdout():
            while True:
                try:
                    line = await process.stdout.readline()
                except:
                    break
                if not line:
                    break
                line_str = line.decode('utf-8', errors='ignore').strip()
                if "[download]" in line_str and "%" in line_str and "ETA" in line_str:
                    match = re.search(r'\[download\]\s+([\d\.]+)%\s+of\s+~?\s*([^ ]+)\s+at\s+([^ ]+)\s+ETA\s+([^ ]+)', line_str)
                    if match and progress_cb:
                        data = {
                            "percent": float(match.group(1)),
                            "total": match.group(2),
                            "speed": match.group(3),
                            "eta": match.group(4)
                        }
                        await progress_cb(data)
                        
        stdout_task = asyncio.create_task(read_stdout())
        
        while process.returncode is None:
            if task_id and user_state.get_data(task_id) and user_state.get_data(task_id).get("status") == "cancelled":
                process.terminate()
                await process.wait()
                for f in glob.glob(f"{temp_mp4}*"):
                    try: os.remove(f)
                    except: pass
                if os.path.exists(cookie_file): os.remove(cookie_file)
                raise Exception("Cancelled by user")
            try:
                await asyncio.wait_for(process.wait(), timeout=2.0)
            except asyncio.TimeoutError:
                pass
                
        if os.path.exists(cookie_file):
            os.remove(cookie_file)
            
        # Also clean up any lingering parts just in case yt-dlp left them after success
        for f in glob.glob(f"{temp_mp4}.*"):
            try: os.remove(f)
            except: pass
            
        # 2. Process with ffmpeg async
        meta_title = final_filename.replace(".mp4", "")
        
        ffmpeg_cmd = [
            "ffmpeg", "-y", "-i", temp_mp4,
            "-c", "copy",
            "-movflags", "+faststart",
            "-metadata", f"title={meta_title}",
            "-metadata", f"artist={Config.GROUP_NAME}",
            "-metadata", f"album={Config.PLATFORM} {Config.SOURCE}",
            "-metadata", f"publisher={Config.GROUP_NAME}",
            "-metadata", f"copyright=Encoded by {Config.GROUP_NAME}",
            "-metadata", f"comment=Downloaded and Encoded by {Config.GROUP_NAME}",
            "-metadata:s:v:0", f"title={quality} [{Config.GROUP_NAME}]",
            "-metadata:s:a:0", f"title={Config.LANGUAGE} [{Config.GROUP_NAME}]",
            final_path
        ]
        
        process = await asyncio.create_subprocess_exec(*ffmpeg_cmd)
        
        while process.returncode is None:
            if task_id and user_state.get_data(task_id) and user_state.get_data(task_id).get("status") == "cancelled":
                process.terminate()
                await process.wait()
                for f in glob.glob(f"{temp_mp4}*"):
                    try: os.remove(f)
                    except: pass
                if os.path.exists(final_path): os.remove(final_path)
                raise Exception("Cancelled by user")
            try:
                await asyncio.wait_for(process.wait(), timeout=2.0)
            except asyncio.TimeoutError:
                pass
                
        for f in glob.glob(f"{temp_mp4}*"):
            try: os.remove(f)
            except: pass
            
        return final_path
