import json
import os
from pathlib import Path

from content_engine import HISTORY_PATH, generate_script, load_json, save_json
from publisher import post_first_comment, publish_instagram_reel, upload_asset_to_github_release
from renderer import render_reel_cover, render_video
from stock_media import fetch_cover_photo, fetch_scene_media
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

    # Dedicated native, non-promotional Reel cover (real Unsplash portrait photo + hook text)
    cover_queries = script.get("cover_media_queries") or script["scenes"][0].get("media_queries") or ["entrepreneur desk laptop"]
    cover_bg_path, cover_bg_type = fetch_cover_photo(cover_queries, media_dir, used_ids)
    if not cover_bg_path:
        cover_bg_path, cover_bg_type = scene_media[0]
    cover_jpg = OUT_DIR / f"cover-{script['date_ist']}.jpg"
    render_reel_cover(script, cover_bg_path, cover_bg_type, cover_jpg)
    print(f"[REEL] Cover thumbnail ready: {cover_jpg}")

    caption = build_caption(script)
    (OUT_DIR / "caption.txt").write_text(caption, encoding="utf-8")
    first_comment = (script.get("first_comment") or "").strip() or (
        f"Quick question for founders: what's the hardest part of {script['service']} for your business? Drop it below 👇"
    )
    (OUT_DIR / "first_comment.txt").write_text(first_comment, encoding="utf-8")

    if dry_run:
        print(f"[REEL] DRY_RUN=true — skipping Instagram publish. First comment preview: {first_comment}")
        return

    tag = f"media-reel-{script['date_ist']}"
    video_url = upload_asset_to_github_release(final_mp4, tag, content_type="video/mp4")
    cover_url = upload_asset_to_github_release(cover_jpg, tag, content_type="image/jpeg")
    result = publish_instagram_reel(video_url, caption, cover_url=cover_url)
    print(f"[REEL] Published to Instagram Reels with custom cover: {result}")

    media_id = result.get("id", "")
    if media_id and first_comment:
        try:
            c_res = post_first_comment(media_id, first_comment)
            print(f"[REEL] Posted engaging first comment: {c_res}")
        except Exception as exc:
            print(f"[REEL] WARNING: First comment failed (check instagram_manage_comments permission): {exc}")

    history = load_json(HISTORY_PATH)
    history.setdefault("runs", []).append({
        "slot": "reel",
        "date_ist": script["date_ist"],
        "language": script["language"],
        "voice": script["voice"],
        "topic_id": script["topic_id"],
        "service": script["service"],
        "event_blend": script.get("event_blend", ""),
        "ig_media_id": media_id,
    })
    save_json(HISTORY_PATH, history)


if __name__ == "__main__":
    main()
