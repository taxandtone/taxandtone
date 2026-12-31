import json
import os
from pathlib import Path

from content_engine import HISTORY_PATH, generate_script, load_json, save_json
from publisher import publish_instagram_reel, upload_asset_to_github_release
from renderer import render_reel_cover, render_video
from stock_media import fetch_scene_media
from voiceover import synthesize_voiceover

OUT_DIR = Path(__file__).resolve().parent.parent / "out" / "reel"


def build_caption(script: dict) -> str:
    brand = script["brand"]
    tags = " ".join(script.get("hashtags", []) + ["#TaxAndTone", "#NumbersInOrder", "#BrandInTune"])
    return (
        f"{script.get('caption', '').strip()}\n\n"
        f"Need help with {script['service']}? Tax & Tone can handle it end-to-end.\n"
        f"WhatsApp / Call: {brand['phone']}\n"
        f"Email: {brand['email']}\n"
        f"Website: {brand['website']}\n\n"
        f"{tags}"
    )


def main() -> None:
    dry_run = os.environ.get("DRY_RUN", "false").lower() == "true"
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    script = generate_script("reel")
    (OUT_DIR / "script.json").write_text(json.dumps(script, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[REEL] Date={script['date_ist']} Lang={script['language']} Voice={script['voice']} Topic={script['topic_id']} Service={script['service']}")

    wav_path = OUT_DIR / "voiceover.wav"
    duration = synthesize_voiceover(script["voiceover_script"], script["voice"], wav_path)
    print(f"[REEL] Voiceover ready: {duration:.2f}s")

    media_dir = OUT_DIR / "media"
    used_ids: set[str] = set()
    scene_media = []
    for idx, scene in enumerate(script["scenes"]):
        queries = scene.get("media_queries") or scene.get("media_query") or ["indian entrepreneur office"]
        path, kind = fetch_scene_media(queries, idx, media_dir, used_ids, prefer_video=True)
        scene_media.append((path, kind))

    final_mp4 = OUT_DIR / f"reel-{script['date_ist']}.mp4"
    render_video(script, scene_media, wav_path, duration, OUT_DIR / "work", final_mp4)
    print(f"[REEL] Rendered: {final_mp4}")

    # High-CTR custom Reel cover thumbnail (centered in IG profile grid safe zone)
    hero_path, hero_type = scene_media[0]
    cover_jpg = OUT_DIR / f"cover-{script['date_ist']}.jpg"
    render_reel_cover(script, hero_path, hero_type, cover_jpg)
    print(f"[REEL] Cover thumbnail ready: {cover_jpg}")

    caption = build_caption(script)
    (OUT_DIR / "caption.txt").write_text(caption, encoding="utf-8")

    if dry_run:
        print("[REEL] DRY_RUN=true — skipping Instagram publish.")
        return

    tag = f"media-reel-{script['date_ist']}"
    video_url = upload_asset_to_github_release(final_mp4, tag, content_type="video/mp4")
    cover_url = upload_asset_to_github_release(cover_jpg, tag, content_type="image/jpeg")
    result = publish_instagram_reel(video_url, caption, cover_url=cover_url)
    print(f"[REEL] Published to Instagram Reels with custom cover: {result}")

    history = load_json(HISTORY_PATH)
    history.setdefault("runs", []).append({
        "slot": "reel",
        "date_ist": script["date_ist"],
        "language": script["language"],
        "voice": script["voice"],
        "topic_id": script["topic_id"],
        "service": script["service"],
        "event_blend": script.get("event_blend", ""),
        "ig_media_id": result.get("id", ""),
    })
    save_json(HISTORY_PATH, history)


if __name__ == "__main__":
    main()
