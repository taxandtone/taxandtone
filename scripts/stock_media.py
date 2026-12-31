import os
import re
from pathlib import Path
from typing import Literal

import requests

AssetType = Literal["video", "image"]

_STOP = {
    "the", "and", "for", "with", "from", "into", "over", "your", "that", "this",
    "free", "stock", "video", "photo", "image", "india", "indian", "business",
}


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(w) > 2 and w not in _STOP}


def _score_match(query: str, text_blob: str, is_vertical: bool) -> float:
    q_toks = _tokens(query)
    b_toks = _tokens(text_blob)
    overlap = len(q_toks & b_toks)
    score = overlap * 3.0
    if is_vertical:
        score += 4.5
    return score


def _download(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=60) as resp:
        resp.raise_for_status()
        with dest.open("wb") as f:
            for chunk in resp.iter_content(chunk_size=1024 * 64):
                if chunk:
                    f.write(chunk)
    return dest


def _search_coverr_videos(query: str, api_key: str, used_ids: set[str]) -> list[tuple[float, str, str]]:
    resp = requests.get(
        "https://api.coverr.co/videos",
        headers={"Authorization": f"Bearer {api_key}"},
        params={"query": query, "urls": "true", "page_size": 18},
        timeout=20,
    )
    if resp.status_code != 200:
        return []
    candidates: list[tuple[float, str, str]] = []
    for hit in resp.json().get("hits", []):
        if hit.get("is_premium"):
            continue
        vid_id = f"coverr:{hit.get('id', '')}"
        if vid_id in used_ids:
            continue
        urls = hit.get("urls") or {}
        mp4 = urls.get("mp4_download") or urls.get("mp4") or urls.get("mp4_preview")
        if not mp4:
            continue
        blob = " ".join([
            str(hit.get("title", "")),
            str(hit.get("description", "")),
            " ".join(hit.get("tags", []) if isinstance(hit.get("tags"), list) else []),
        ])
        is_vert = bool(hit.get("is_vertical"))
        candidates.append((_score_match(query, blob, is_vert), vid_id, mp4))
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates


def _search_unsplash_photos(query: str, access_key: str, used_ids: set[str]) -> list[tuple[float, str, str]]:
    resp = requests.get(
        "https://api.unsplash.com/search/photos",
        headers={"Authorization": f"Client-ID {access_key}"},
        params={
            "query": query,
            "orientation": "portrait",
            "per_page": 15,
            "content_filter": "high",
        },
        timeout=20,
    )
    if resp.status_code != 200:
        return []
    candidates: list[tuple[float, str, str]] = []
    for item in resp.json().get("results", []):
        pid = f"unsplash:{item.get('id', '')}"
        if pid in used_ids:
            continue
        w = item.get("width") or 0
        h = item.get("height") or 0
        is_vert = h >= w
        urls = item.get("urls") or {}
        img_url = urls.get("regular") or urls.get("full") or urls.get("raw")
        if not img_url:
            continue
        tags = " ".join(t.get("title", "") for t in (item.get("tags") or []) if isinstance(t, dict))
        blob = f"{item.get('alt_description', '')} {item.get('description', '')} {tags}"
        candidates.append((_score_match(query, blob, is_vert), pid, img_url))
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates


def fetch_scene_media(
    queries: list[str] | str,
    scene_idx: int,
    media_dir: Path,
    used_ids: set[str],
    prefer_video: bool = True,
) -> tuple[Path | None, AssetType | None]:
    """Fetch high-relevance, deduplicated full-bleed Coverr videos & Unsplash photos."""
    coverr_key = os.environ.get("COVERR_API_KEY", "").strip()
    unsplash_key = os.environ.get("UNSPLASH_ACCESS_KEY", "").strip()

    if isinstance(queries, str):
        query_list = [queries]
    else:
        query_list = [q for q in queries if q and q.strip()]
    query_list.extend([
        "modern office entrepreneur laptop",
        "financial analytics meeting",
        "startup team workspace",
    ])

    # Pass 1: Strictly try Coverr videos first for dynamic reels/stories
    if prefer_video and coverr_key:
        for q in query_list:
            cands = _search_coverr_videos(q, coverr_key, used_ids)
            if cands:
                score, vid_id, url = cands[0]
                if score > 0 or q in query_list[:2]:
                    used_ids.add(vid_id)
                    print(f"[MEDIA] Scene {scene_idx}: VIDEO (score={score:.1f}) q='{q}' id={vid_id}")
                    return _download(url, media_dir / f"scene_{scene_idx}.mp4"), "video"

    # Pass 2: Fall back to keyword-ranked portrait Unsplash photos
    if unsplash_key:
        for q in query_list:
            cands = _search_unsplash_photos(q, unsplash_key, used_ids)
            if cands:
                score, pid, url = cands[0]
                used_ids.add(pid)
                print(f"[MEDIA] Scene {scene_idx}: PHOTO (score={score:.1f}) q='{q}' id={pid}")
                return _download(url, media_dir / f"scene_{scene_idx}.jpg"), "image"

    # Pass 3: Any Coverr video even with low score if nothing else matched
    if coverr_key:
        for q in query_list:
            cands = _search_coverr_videos(q, coverr_key, used_ids)
            if cands:
                score, vid_id, url = cands[0]
                used_ids.add(vid_id)
                print(f"[MEDIA] Scene {scene_idx}: FALLBACK VIDEO q='{q}' id={vid_id}")
                return _download(url, media_dir / f"scene_{scene_idx}.mp4"), "video"

    return None, None

def fetch_cover_photo(
    queries: list[str] | str,
    media_dir: Path,
    used_ids: set[str],
) -> tuple[Path | None, AssetType | None]:
    """Fetch a dedicated, real, portrait Unsplash photo specifically for a high-CTR Reel cover."""
    unsplash_key = os.environ.get("UNSPLASH_ACCESS_KEY", "").strip()
    coverr_key = os.environ.get("COVERR_API_KEY", "").strip()

    if isinstance(queries, str):
        query_list = [queries]
    else:
        query_list = [q for q in queries if q and q.strip()]
    query_list.extend([
        "focused entrepreneur laptop desk",
        "business owner reviewing finances",
        "modern workspace founder portrait",
    ])

    if unsplash_key:
        for q in query_list:
            cands = _search_unsplash_photos(q, unsplash_key, used_ids)
            if cands:
                score, pid, url = cands[0]
                used_ids.add(pid)
                print(f"[COVER MEDIA] PHOTO (score={score:.1f}) q='{q}' id={pid}")
                return _download(url, media_dir / "cover_bg.jpg"), "image"

    # Fallback only if Unsplash returns nothing
    if coverr_key:
        for q in query_list:
            cands = _search_coverr_videos(q, coverr_key, used_ids)
            if cands:
                score, vid_id, url = cands[0]
                used_ids.add(vid_id)
                print(f"[COVER MEDIA] FALLBACK VIDEO FRAME q='{q}' id={vid_id}")
                return _download(url, media_dir / "cover_bg.mp4"), "video"

    return None, None
