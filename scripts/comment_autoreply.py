import datetime
import json
import os
import re
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from google import genai
from google.genai import types

ROOT = Path(__file__).resolve().parent.parent
BRAND_PATH = ROOT / "config" / "brand.json"
HISTORY_PATH = ROOT / "data" / "history.json"
STATE_PATH = ROOT / "data" / "comment_replied.json"
GRAPH_BASE = "https://graph.facebook.com/v24.0"
IST = ZoneInfo("Asia/Kolkata")
SELF_USERNAME = "taxandtone"


def load_json(path: Path, default: dict) -> dict:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _generate_unique_reply_and_dm(
    comment_text: str,
    username: str,
    reel_meta: dict,
    brand: dict,
    recent_replies: list[str],
    recent_dms: list[str],
) -> tuple[str, str]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    service = reel_meta.get("service", "tax, branding & growth")
    language = reel_meta.get("language", "English")
    phone = brand["phone"]
    website = brand["website"]
    email = brand["email"]

    fallback_reply = (
        f"Thanks for commenting, @{username}! 🙌 Sent you a quick DM on how we can help with {service}."
    )
    fallback_dm = (
        f"Hi @{username}, thanks for your comment on our Reel about {service}! "
        f"If you'd like a free quick review for your business, reach us on WhatsApp at {phone}, "
        f"email {email}, or visit {website}. Happy to help — Tax & Tone."
    )

    if not api_key:
        return fallback_reply, fallback_dm

    prompt = f"""
You are the friendly founder-side community manager for **Tax & Tone (T&T)** ({brand['tagline']}).
A user just commented on our Instagram Reel about: "{service}" (topic: {reel_meta.get('topic_id', '')}, Reel language: {language}).

Commenter username: @{username}
Comment text: "{comment_text}"

Contact details:
- WhatsApp / Call: {phone}
- Website: {website}
- Email: {email}

Write TWO **unique, natural, human-sounding** messages (NOT robotic, NOT salesy spam):
1. `public_reply`: 1–2 short warm sentences replying specifically to their comment, referencing @{username} naturally, and letting them know we've sent a quick message in their DM/inbox. Max 28 words.
2. `dm_text`: 2–4 short warm sentences tailored directly to what they commented, explaining briefly how Tax & Tone can help with {service} (or offering a free quick business review), and inviting them to reply here or connect on WhatsApp {phone} / {email} / {website}. Max 75 words.

Match the user's comment language naturally (if they wrote in Hindi/Hinglish, reply in warm Hinglish; otherwise crisp Indian English).
DO NOT repeat phrasing from these recent replies/DMs:
Recent replies: {json.dumps(recent_replies[-8:], ensure_ascii=False)}
Recent DMs: {json.dumps(recent_dms[-8:], ensure_ascii=False)}

Return ONLY valid JSON:
{{"public_reply": "...", "dm_text": "..."}}
"""
    try:
        client = genai.Client(api_key=api_key)
        for model in ("gemini-3.8-flash", "gemini-3.5-flash"):
            try:
                resp = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=0.85,
                        response_mime_type="application/json",
                    ),
                )
                match = re.search(r"\{.*\}", resp.text.strip(), re.S)
                if match:
                    parsed = json.loads(match.group(0))
                    pub = (parsed.get("public_reply") or "").strip()
                    dm = (parsed.get("dm_text") or "").strip()
                    if pub and dm:
                        return pub, dm
            except Exception as exc:
                print(f"[AUTO-REPLY] {model} failed: {exc}")
    except Exception as exc:
        print(f"[AUTO-REPLY] Gemini client error: {exc}")

    return fallback_reply, fallback_dm


def _post_comment_reply(comment_id: str, message: str, token: str) -> dict:
    resp = requests.post(
        f"{GRAPH_BASE}/{comment_id}/replies",
        data={"message": message, "access_token": token},
        timeout=25,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Comment reply failed ({resp.status_code}): {resp.text}")
    return resp.json()


def _send_private_reply_dm(ig_user_id: str, comment_id: str, text: str, token: str) -> dict:
    # Official Instagram Messaging Private Reply API using comment_id
    resp = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/messages",
        json={
            "recipient": {"comment_id": comment_id},
            "message": {"text": text},
        },
        params={"access_token": token},
        timeout=25,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Private Reply DM failed ({resp.status_code}): {resp.text}")
    return resp.json()


def main() -> None:
    token = os.environ.get("META_PAGE_TOKEN", "").strip()
    ig_user_id = os.environ.get("IG_USER_ID", "").strip()
    if not token or not ig_user_id:
        raise RuntimeError("Missing META_PAGE_TOKEN or IG_USER_ID")

    brand = load_json(BRAND_PATH, {})
    history = load_json(HISTORY_PATH, {"runs": []})
    state = load_json(STATE_PATH, {"replied": {}, "dm_sent": []})
    replied: dict = state.setdefault("replied", {})
    dm_sent: list = state.setdefault("dm_sent", [])

    # Check the last 12 published Reels that have an IG media ID
    reels = [
        r for r in history.get("runs", [])
        if r.get("slot") == "reel" and r.get("ig_media_id")
    ][-12:]

    if not reels:
        print("[AUTO-REPLY] No published Reels found in history.json yet.")
        return

    recent_replies = [v.get("reply", "") for v in replied.values() if isinstance(v, dict) and v.get("reply")]
    recent_dms = [v.get("dm", "") for v in replied.values() if isinstance(v, dict) and v.get("dm")]
    new_count = 0

    for reel in reels:
        media_id = str(reel["ig_media_id"])
        resp = requests.get(
            f"{GRAPH_BASE}/{media_id}/comments",
            params={
                "fields": "id,text,username,timestamp,from{id,username}",
                "limit": 50,
                "access_token": token,
            },
            timeout=25,
        )
        if resp.status_code != 200:
            print(f"[AUTO-REPLY] Skipping media {media_id} ({resp.status_code}): {resp.text}")
            continue

        for c in resp.json().get("data", []):
            cid = str(c.get("id", ""))
            if not cid or cid in replied:
                continue

            sender = c.get("from") or {}
            username = (c.get("username") or sender.get("username") or "there").strip()
            sender_id = str(sender.get("id", ""))
            text = (c.get("text") or "").strip()

            # Never reply to our own comments or the Reel's first comment
            if username.lower() == SELF_USERNAME or sender_id == ig_user_id or not text:
                continue

            pub_reply, dm_text = _generate_unique_reply_and_dm(
                comment_text=text,
                username=username,
                reel_meta=reel,
                brand=brand,
                recent_replies=recent_replies,
                recent_dms=recent_dms,
            )

            entry = {
                "media_id": media_id,
                "username": username,
                "comment": text,
                "timestamp_ist": datetime.datetime.now(IST).isoformat(),
                "reply": pub_reply,
                "dm": dm_text,
                "reply_ok": False,
                "dm_ok": False,
            }

            try:
                _post_comment_reply(cid, pub_reply, token)
                entry["reply_ok"] = True
                recent_replies.append(pub_reply)
                print(f"[AUTO-REPLY] Replied to @{username} on {media_id}")
            except Exception as exc:
                entry["reply_error"] = str(exc)
                print(f"[AUTO-REPLY] Reply error for {cid}: {exc}")

            try:
                _send_private_reply_dm(ig_user_id, cid, dm_text, token)
                entry["dm_ok"] = True
                dm_sent.append(f"{media_id}:{username}")
                recent_dms.append(dm_text)
                print(f"[AUTO-REPLY] Sent private DM to @{username} for comment {cid}")
            except Exception as exc:
                entry["dm_error"] = str(exc)
                print(f"[AUTO-REPLY] DM error for {cid}: {exc}")

            replied[cid] = entry
            new_count += 1

    if new_count > 0:
        save_json(STATE_PATH, state)
        print(f"[AUTO-REPLY] Processed {new_count} new comment(s).")
    else:
        print("[AUTO-REPLY] No new comments to reply to.")


if __name__ == "__main__":
    main()
