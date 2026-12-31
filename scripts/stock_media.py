import os
from pathlib import Path
from typing import Literal

import requests

AssetType = Literal["video", "image"]


def _download(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=45) as resp:
        resp.raise_for_status()
        with dest.open("wb") as f:
            for chunk in resp.iter_content(chunk_size=1024 * 64):
                if chunk:
                    f.write(chunk)
    return dest


def _search_coverr_video(query: str, api_key: str) -> str | None:
    """Search Coverr API for high-quality MP4 B-roll videos."""
    resp = requests.get(
        "https://api.coverr.co/videos",
        headers={"Authorization": f"Bearer {api_key}"},
        params={"query": query, "urls": "true", "page_size": 10},
        timeout=20,
    )
    if resp.status_code != 200:
        return None
    hits = resp.json().get("hits", [])
    if not hits:
        return None

    # Prefer vertical/portrait videos first, then fall back to any HD MP4
    for require_vertical in (True, False):
        for hit in hits:
            if hit.get("is_premium"):
                continue
            is_vert = bool(hit.get("is_vertical"))
            if require_vertical and not is_vert:
                continue
            urls = hit.get("urls") or {}
            mp4 = urls.get("mp4_download") or urls.get("mp4") or urls.get("mp4_preview")
            if mp4:
                return mp4
    return None


def _search_unsplash_photo(query: str, access_key: str) -> str | None:
    """Search Unsplash API for portrait full-bleed photos."""
    resp = requests.get(
        "https://api.unsplash.com/search/photos",
        headers={"Authorization": f"Client-ID {access_key}"},
        params={
            "query": query,
            "orientation": "portrait",
            "per_page": 8,
            "content_filter": "high",
        },
        timeout=20,
    )
    if resp.status_code != 200:
        return None
    results = resp.json().get("results", [])
    if not results:
        return None
    urls = results[0].get("urls") or {}
    return urls.get("regular") or urls.get("full") or urls.get("raw")


def fetch_scene_media(query: str, scene_idx: int, media_dir: Path) -> tuple[Path | None, AssetType | None]:
    """Fetch full-bleed vertical stock media from Coverr (videos) and Unsplash (photos)."""
    coverr_key = os.environ.get("COVERR_API_KEY", "").strip()
    unsplash_key = os.environ.get("UNSPLASH_ACCESS_KEY", "").strip()

    queries = [query, "indian business owner office", "modern business finance"]

    for q in queries:
        if coverr_key:
            url = _search_coverr_video(q, coverr_key)
            if url:
                return _download(url, media_dir / f"scene_{scene_idx}.mp4"), "video"
        if unsplash_key:
            url = _search_unsplash_photo(q, unsplash_key)
            if url:
                return _download(url, media_dir / f"scene_{scene_idx}.jpg"), "image"

    return None, None
