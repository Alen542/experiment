import requests
import re
import math

class HariomAPI:
    def __init__(self):
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
        }
        self.base_api = "https://gway.hariom.app/rs/api/ullu2/media/getMediaByTitleYearSlugAndFamilySafe/cdiOpn"

    def extract_slug(self, url):
        match = re.search(r'/media/([^/?]+)', url)
        return match.group(1) if match else None

    def fetch_data(self, url):
        slug = self.extract_slug(url)
        if not slug:
            return None, "Invalid URL format."

        params = {
            "familySafe": "no",
            "titleYearSlug": slug
        }

        try:
            r = requests.get(self.base_api, params=params, headers=self.headers, timeout=15)
            if r.status_code != 200:
                return None, f"API Error: {r.status_code}"
                
            data = r.json()
            main_content = data.get("mainContent", {})
            meta_data = main_content.get("contentMetaData", {})
            title = meta_data.get("title", slug)
            description = meta_data.get("description", "")
            
            # Thumbnail
            thumbnail = None
            posters = meta_data.get("posters", [])
            if posters and posters[0].get("fileId"):
                thumbnail = f"https://media-files.hariom.app{posters[0].get('fileId')}"
                
            episodes_list = []
            seasons = data.get("seasons_", [])
            
            is_series = len(seasons) > 0

            if is_series:
                for season in seasons:
                    s_num = season.get("seasonNumber", 0)
                    for ep in season.get("episodes_", []):
                        ep_num = ep.get("episodeNumber", 0)
                        ep_meta = ep.get("mainContent", {}).get("contentMetaData", {})
                        
                        ep_thumb = thumbnail
                        ep_posters = ep_meta.get("posters", [])
                        if ep_posters and ep_posters[0].get("fileId"):
                            ep_thumb = f"https://media-files.hariom.app{ep_posters[0].get('fileId')}"
                            
                        # Extract m3u8
                        m3u8_url = None
                        src_info = ep.get("mainContent", {}).get("contentSource", {}).get("videoSourceInfo", [])
                        if src_info and src_info[0].get("contentUrl"):
                            m3u8_url = f"{src_info[0].get('preferedMediaServer', '')}{src_info[0].get('contentUrl')}"
                            
                        episodes_list.append({
                            "season": s_num,
                            "episode": ep_num,
                            "name": ep_meta.get("title", f"Episode {ep_num}"),
                            "synopsis": ep_meta.get("description", ""),
                            "thumbnail": ep_thumb,
                            "m3u8": m3u8_url
                        })
            else:
                # Single Movie
                m3u8_url = None
                src_info = main_content.get("contentSource", {}).get("videoSourceInfo", [])
                if src_info and src_info[0].get("contentUrl"):
                    m3u8_url = f"{src_info[0].get('preferedMediaServer', '')}{src_info[0].get('contentUrl')}"
                    
                episodes_list.append({
                    "season": 1,
                    "episode": 1,
                    "name": title,
                    "synopsis": description,
                    "thumbnail": thumbnail,
                    "m3u8": m3u8_url
                })
                
            return {
                "title": title,
                "description": description,
                "thumbnail": thumbnail,
                "is_series": is_series,
                "episodes": episodes_list
            }, None
            
        except Exception as e:
            return None, str(e)
