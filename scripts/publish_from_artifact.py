import json
import os
from pathlib import Path

from publisher import post_first_comment, publish_instagram_reel, upload_asset_to_github_release

ROOT = Path(__file__).resolve().parent.parent
HISTORY_PATH = ROOT / "data" / "history.json"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _find_one(root: Path, pattern: str) -> Path | None:
    matches = sorted(root.rglob(pattern))
    return matches[0] if matches else None


def main() -> None:
    art_dir = Path(os.environ.get("ARTIFACT_DIR", "artifact_reel"))
    if not art_dir.exists():
        raise FileNotFoundError(f"Artifact directory not found: {art_dir}")

    mp4_path = _find_one(art_dir, "reel-*.mp4")
    if not mp4_path:
        raise FileNotFoundError(f"No reel-*.mp4 found inside {art_dir}")

    cover_path = _find_one(art_dir, "cover-*.jpg")
    caption_path = _find_one(art_dir, "caption.txt")
    first_comment_path = _find_one(art_dir, "first_comment.txt")
    script_path = _find_one(art_dir, "script.json")

    caption = caption_path.read_text(encoding="utf-8").strip() if caption_path else ""
    first_comment = first_comment_path.read_text(encoding="utf-8").strip() if first_comment_path else ""
    script = json.loads(script_path.read_text(encoding="utf-8")) if script_path else {}

    date_ist = script.get("date_ist") or mp4_path.stem.replace("reel-", "")
    run_id = os.environ.get("SOURCE_RUN_ID", "manual").strip() or "manual"
    tag = f"media-reel-{date_ist}-run-{run_id}"

    print(f"[PUBLISH-ARTIFACT] MP4={mp4_path.name} Cover={cover_path.name if cover_path else 'none'} Date={date_ist}")

    video_url = upload_asset_to_github_release(mp4_path, tag, content_type="video/mp4")
    cover_url = None
    if cover_path:
        cover_url = upload_asset_to_github_release(cover_path, tag, content_type="image/jpeg")

    result = publish_instagram_reel(video_url, caption, cover_url=cover_url)
    print(f"[PUBLISH-ARTIFACT] Published to Instagram Reels: {result}")

    media_id = result.get("id", "")
    if media_id and first_comment:
        try:
            c_res = post_first_comment(media_id, first_comment)
            print(f"[PUBLISH-ARTIFACT] Posted first comment: {c_res}")
        except Exception as exc:
            print(f"[PUBLISH-ARTIFACT] WARNING: First comment failed (check instagram_manage_comments permission): {exc}")

    history = load_json(HISTORY_PATH)
    history.setdefault("runs", []).append({
        "slot": "reel",
        "date_ist": date_ist,
        "language": script.get("language", ""),
        "voice": script.get("voice", ""),
        "topic_id": script.get("topic_id", ""),
        "service": script.get("service", ""),
        "event_blend": script.get("event_blend", ""),
        "ig_media_id": media_id,
        "source_run_id": run_id,
    })
    save_json(HISTORY_PATH, history)


if __name__ == "__main__":
    main()
