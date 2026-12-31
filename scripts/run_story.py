import json
import os
from pathlib import Path

from content_engine import HISTORY_PATH, generate_script, load_json, save_json
from publisher import publish_instagram_story, upload_to_github_release
from renderer import render_video
from stock_media import fetch_scene_media
from voiceover import synthesize_voiceover

OUT_DIR = Path(__file__).resolve().parent.parent / "out" / "story"


def main() -> None:
    dry_run = os.environ.get("DRY_RUN", "false").lower() == "true"
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    script = generate_script("story")
    (OUT_DIR / "script.json").write_text(json.dumps(script, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[STORY] Date={script['date_ist']} Lang={script['language']} Voice={script['voice']} Topic={script['topic_id']} Service={script['service']}")

    wav_path = OUT_DIR / "voiceover.wav"
    duration = synthesize_voiceover(script["voiceover_script"], script["voice"], wav_path)
    print(f"[STORY] Voiceover ready: {duration:.2f}s")

    media_dir = OUT_DIR / "media"
    used_ids: set[str] = set()
    scene_media = []
    for idx, scene in enumerate(script["scenes"]):
        queries = scene.get("media_queries") or scene.get("media_query") or ["indian business office"]
        path, kind = fetch_scene_media(queries, idx, media_dir, used_ids, prefer_video=True)
        scene_media.append((path, kind))

    final_mp4 = OUT_DIR / f"story-{script['date_ist']}.mp4"
    render_video(script, scene_media, wav_path, duration, OUT_DIR / "work", final_mp4)
    print(f"[STORY] Rendered: {final_mp4}")

    if dry_run:
        print("[STORY] DRY_RUN=true — skipping Instagram publish.")
        return

    tag = f"media-story-{script['date_ist']}"
    video_url = upload_to_github_release(final_mp4, tag)
    result = publish_instagram_story(video_url)
    print(f"[STORY] Published to Instagram Stories: {result}")

    history = load_json(HISTORY_PATH)
    history.setdefault("runs", []).append({
        "slot": "story",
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
