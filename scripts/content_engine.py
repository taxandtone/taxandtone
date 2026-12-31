import datetime
import json
import os
import re
from pathlib import Path
from zoneinfo import ZoneInfo

from google import genai
from google.genai import types

ROOT = Path(__file__).resolve().parent.parent
BRAND_PATH = ROOT / "config" / "brand.json"
CALENDAR_PATH = ROOT / "config" / "calendar_events.json"
HISTORY_PATH = ROOT / "data" / "history.json"
IST = ZoneInfo("Asia/Kolkata")


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def now_ist() -> datetime.datetime:
    return datetime.datetime.now(IST)


def get_rotation(today: datetime.date, slot: str, brand: dict) -> dict:
    anchor = datetime.date.fromisoformat(brand.get("rotation_anchor_date", "2027-01-01"))
    day_index = (today - anchor).days

    # Alternate Hindi & English by day
    language = "English" if day_index % 2 == 0 else "Hindi"

    # Alternate Puck (male) & Aoede (female): each day has 1 male + 1 female, flipping daily
    slot_offset = 0 if slot == "story" else 1
    is_male = (day_index + slot_offset) % 2 == 0
    voice = brand["voices"]["male"] if is_male else brand["voices"]["female"]
    voice_gender = "male" if is_male else "female"

    return {
        "date_ist": today.isoformat(),
        "day_index": day_index,
        "language": language,
        "voice": voice,
        "voice_gender": voice_gender,
    }


def get_calendar_event(today: datetime.date) -> dict | None:
    cal = load_json(CALENDAR_PATH)
    md = today.strftime("%m-%d")
    iso = today.isoformat()

    for ev in cal.get("moving_2027", []):
        if ev["date"] == iso:
            return ev
    for ev in cal.get("fixed_annual", []):
        if ev["month_day"] == md:
            return ev

    for delta in (1, 2):
        upcoming = today + datetime.timedelta(days=delta)
        u_md = upcoming.strftime("%m-%d")
        for ev in cal.get("fixed_annual", []):
            if ev["month_day"] == u_md and ev.get("type") == "compliance":
                return {**ev, "upcoming_in_days": delta}
    return None


def get_recent_constraints(history: dict, today: datetime.date) -> tuple[set[str], set[str]]:
    cutoff = today - datetime.timedelta(days=45)
    recent_topics: set[str] = set()
    today_services: set[str] = set()

    for entry in history.get("runs", []):
        run_date_str = entry.get("date_ist")
        if not run_date_str:
            continue
        run_date = datetime.date.fromisoformat(run_date_str)
        if run_date >= cutoff and entry.get("topic_id"):
            recent_topics.add(entry["topic_id"])
        if run_date == today and entry.get("service"):
            today_services.add(entry["service"].lower())

    return recent_topics, today_services


def _extract_json(text: str) -> dict:
    text = text.strip()
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise ValueError(f"Model did not return valid JSON:\n{text[:500]}")
    return json.loads(match.group(0))


def generate_script(slot: str) -> dict:
    brand = load_json(BRAND_PATH)
    history = load_json(HISTORY_PATH)
    today = now_ist().date()
    rotation = get_rotation(today, slot, brand)
    event = get_calendar_event(today)
    recent_topics, today_services = get_recent_constraints(history, today)

    all_services = []
    for pillar, items in brand["services"].items():
        for svc in items:
            if svc.lower() not in today_services:
                all_services.append({"pillar": pillar, "service": svc})

    event_block = (
        f"SPECIAL OCCASION TODAY: {json.dumps(event, ensure_ascii=False)}. "
        "Blend this festival, national holiday, or compliance event naturally into the hook, visuals, and message!"
        if event
        else "No major festival/holiday/deadline today. Pick an evergreen high-impact business topic."
    )

    if rotation["language"] == "Hindi":
        lang_rule = (
            "VOICEOVER LANGUAGE: Natural, conversational Indian Hindi written in Devanagari script "
            "(for TTS pronunciation — mix common business terms naturally like जीएसटी, ITR, ब्रांडिंग, टैक्स एंड टोन). "
            "ON-SCREEN TEXT & SUBTITLES (`subtitle_text`): Crisp Hinglish (Roman script, NEVER Devanagari on screen) with ₹/lakh/crore so busy founders read it instantly."
        )
    else:
        lang_rule = (
            "VOICEOVER LANGUAGE: Natural, warm, confident Indian English. "
            "ON-SCREEN TEXT & SUBTITLES (`subtitle_text`): Clean Indian English (₹, lakh, crore, GST, ITR)."
        )

    if slot == "story":
        format_spec = """
FORMAT: 11 AM IST Instagram VIDEO STORY (target duration: 12 to 15 seconds spoken).
PURPOSE: Present ONE sharp "Business Fact of the Day" tied to a single Tax & Tone service.
- Hook the business owner immediately with a surprising, useful fact or rule they must know.
- Do NOT sound like a stiff ad — frame it as a smart, actionable business fact.
- End with a warm lead-generation CTA inviting them to connect with Tax & Tone (T&T) — mention +91 62047 75620, taxandtone.com, and info@taxandtone.com.
- Voiceover word count: 32–42 words (fits naturally in ~12–15 seconds).
- Scenes: **exactly 4 fast, punchy beats** (~3–4s each: 1: Hook Fact, 2: The Rule/Number, 3: Why It Matters, 4: T&T CTA with phone, website & email).
"""
    else:
        format_spec = """
FORMAT: 8 PM IST Instagram REEL (target duration: ~30 seconds spoken).
PURPOSE: Explain ONE important thing every Indian business owner must know, tied directly to a single Tax & Tone service.
- Go deeper than a headline: explain WHAT it is, WHY founders miss it (or what it costs them), and the PRACTICAL step to fix it.
- End with a strong, trust-building lead-generation CTA saying Tax & Tone can handle this end-to-end and to connect at +91 62047 75620, taxandtone.com, or info@taxandtone.com (mention free business review).
- Voiceover word count: 72–88 words (fits naturally in ~28–32 seconds).
- Scenes: **exactly 6 dynamic, fast-paced beats** (~4.5–5.5s each so the Reel stays visually fresh and uses more videos: 1: Hook, 2: Core Fact, 3: Common Mistake, 4: Real Impact, 5: Simple Fix, 6: Strong T&T CTA with phone, website & email).
"""

    prompt = f"""
You are the lead strategist and scriptwriter for **Tax & Tone (T&T)** — "{brand['tagline']}" ({brand['promise']}).
Contact: Phone/WhatsApp {brand['phone']} | Website {brand['website']} | Email {brand['email']}.
Brand Voice: Clear, warm, confident, practical. Never fear-mongering ("You WILL get a notice!"), never hype ("India's #1", "guaranteed", "holistic", "synergy", "leverage"), never invent statistics, prices, or testimonials.
Note: Income-tax Act, 2025 applies from tax year 2026–27; do not quote old section numbers.

TODAY (IST): {today.isoformat()} ({today.strftime('%A')})
{event_block}

{format_spec}

{lang_rule}

AVAILABLE SERVICES (pick EXACTLY ONE; avoid services already used today):
{json.dumps(all_services, ensure_ascii=False)}

DO NOT REUSE any of these recent topic_ids (last 45 days):
{json.dumps(sorted(recent_topics), ensure_ascii=False)}

Return ONLY valid JSON matching this exact schema:
{{
  "topic_id": "short-kebab-case-id",
  "pillar": "tax" | "tone" | "growth",
  "service": "exact service chosen",
  "event_blend": "festival/holiday/deadline name or empty string",
  "eyebrow": "2-3 word label e.g. Business Fact / Must Know / Festive Tip",
  "headline": "short punchy headline (<=9 words), wrap 2-3 key words in **double asterisks** for gold highlight",
  "cover_kicker": "2-3 word non-promotional curiosity tag for Reel thumbnail e.g. YEAR-END MISTAKE / FOUNDER REALITY / HIDDEN COST (no brand name)",
  "cover_hook": "4-7 word scroll-stopping curiosity-gap hook ONLY for the Reel cover thumbnail (e.g. 'Why Founders Overpay **Every March**'), NO brand name, NO CTA, NO 'watch now'",
  "cover_media_queries": ["literal portrait photo query of a real person/moment matching the hook (e.g. 'thoughtful entrepreneur reviewing papers desk')", "broader portrait fallback query"],
  "voiceover_script": "complete single-shot spoken script matching target word count and language",
  "subtitle_text": "exact matching caption text in Roman script (Hinglish if Hindi day, English if English day) with 1-to-1 meaning to voiceover_script for synced word-by-word karaoke subtitles",
  "cta_line": "short lead-gen CTA line for the end card",
  "scenes": [
    {{
      "badge": "1-2 words",
      "headline": "short punchy on-screen title (<=6 words, wrap key word in **gold**)",
      "subtext": "concise supporting line (<=10 words)",
      "icon": "one of: shield, chart, megaphone, document, spark, rocket, users, globe, calendar, rupee, check",
      "media_queries": [
        "literal 2-3 word stock video query (no abstract buzzwords, e.g. 'accountant calculator desk', 'laptop spreadsheet coffee', 'business handshake office')",
        "broader visual fallback query (e.g. 'small business owner', 'office meeting vertical')"
      ]
    }}
  ],
  "caption": "45-80 word Instagram caption driving WhatsApp/DM/email inquiries (short for Story)",
  "first_comment": "1 short, natural, engaging question (<=22 words) from Tax & Tone inviting founders to comment their challenge/answer to spark discussion (empty string for Story)",
  "hashtags": ["#Tag1", "#Tag2", "#Tag3", "#Tag4", "#Tag5"]
}}
"""

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("Missing GEMINI_API_KEY environment variable")

    client = genai.Client(api_key=api_key)
    models = ["gemini-3.8-flash", "gemini-3.5-flash", "gemini-2.5-flash"]
    last_err = None

    for model in models:
        for attempt in range(2):
            try:
                resp = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=0.65,
                        response_mime_type="application/json",
                    ),
                )
                data = _extract_json(resp.text)
                print(f"[CONTENT] Generated using {model} ({len(data.get('scenes', []))} scenes)")
                data.update({
                    "slot": slot,
                    "date_ist": rotation["date_ist"],
                    "language": rotation["language"],
                    "voice": rotation["voice"],
                    "voice_gender": rotation["voice_gender"],
                    "brand": brand,
                })
                return data
            except Exception as exc:
                print(f"[CONTENT] {model} attempt {attempt + 1} failed: {exc}")
                last_err = exc
    raise RuntimeError(f"Failed to generate script after retries: {last_err}")
