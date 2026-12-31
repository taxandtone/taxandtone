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


def _search_pexels_video(query: str, api_key: str) -> str | None:
    resp = requests.get(
        "https://api.pexels.com/videos/search",
        headers={"Authorization": api_key},
        params={"query": query, "orientation": "portrait", "per_page": 6, "size": "medium"},
        timeout=20,
    )
    if resp.status_code != 200:
        return None
    for vid in resp.json().get("videos", []):
        files = sorted(
            vid.get("video_files", []),
            key=lambda x: abs((x.get("height") or 0) - 1920),
        )
        for vf in files:
            h = vf.get("height") or 0
            w = vf.get("width") or 0
            if vf.get("file_type") == "video/mp4" and h >= w and h >= 720:
                return vf["link"]
    return None


def _search_pexels_photo(query: str, api_key: str) -> str | None:
    resp = requests.get(
        "https://api.pexels.com/v1/search",
        headers={"Authorization": api_key},
        params={"query": query, "orientation": "portrait", "per_page": 6},
        timeout=20,
    )
    if resp.status_code != 200:
        return None
    photos = resp.json().get("photos", [])
    if not photos:
        return None
    src = photos[0].get("src", {})
    return src.get("large2x") or src.get("portrait") or src.get("original")


def _search_pixabay_video(query: str, api_key: str) -> str | None:
    resp = requests.get(
        "https://pixabay.com/api/videos/",
        params={"key": api_key, "q": query, "per_page": 8, "safesearch": "true"},
        timeout=20,
    )
    if resp.status_code != 200:
        return None
    for hit in resp.json().get("hits", []):
        vids = hit.get("videos", {})
        for tier in ("large", "medium", "small"):
            cand = vids.get(tier) or {}
            url = cand.get("url")
            if url:
                return url
    return None


def _search_pixabay_photo(query: str, api_key: str) -> str | None:
    resp = requests.get(
        "https://pixabay.com/api/",
        params={
            "key": api_key,
            "q": query,
            "image_type": "photo",
            "orientation": "vertical",
            "per_page": 8,
            "safesearch": "true",
        },
        timeout=20,
    )
    if resp.status_code != 200:
        return None
    hits = resp.json().get("hits", [])
    if not hits:
        return None
    return hits[0].get("largeImageURL") or hits[0].get("webformatURL")


def fetch_scene_media(query: str, scene_idx: int, media_dir: Path) -> tuple[Path | None, AssetType | None]:
    """Fetch vertical full-bleed stock media from Pexels and Pixabay."""
    pexels_key = os.environ.get("PEXELS_API_KEY", "").strip()
    pixabay_key = os.environ.get("PIXABAY_API_KEY", "").strip()

    queries = [query, "indian business owner office", "modern business growth"]

    for q in queries:
        if pexels_key:
            url = _search_pexels_video(q, pexels_key)
            if url:
                return _download(url, media_dir / f"scene_{scene_idx}.mp4"), "video"
        if pixabay_key:
            url = _search_pixabay_video(q, pixabay_key)
            if url:
                return _download(url, media_dir / f"scene_{scene_idx}.mp4"), "video"
        if pexels_key:
            url = _search_pexels_photo(q, pexels_key)
            if url:
                return _download(url, media_dir / f"scene_{scene_idx}.jpg"), "image"
        if pixabay_key:
            url = _search_pixabay_photo(q, pixabay_key)
            if url:
                return _download(url, media_dir / f"scene_{scene_idx}.jpg"), "image"

    return None, None
