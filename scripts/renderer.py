import base64
import html
import random
import re
import subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
LOGO_DARK = ROOT / "assets" / "logo_dark.png"
FONTS_DIR = ROOT / "assets" / "fonts"
MUSIC_DIR = ROOT / "assets" / "music"

ICONS_SVG = {
    "shield": '<path d="M12 2l7 4v6c0 5-3.5 9.5-7 10-3.5-.5-7-5-7-10V6l7-4z"/><path d="M9 12l2 2 4-4"/>',
    "chart": '<path d="M4 19h16"/><rect x="6" y="11" width="3" height="6" rx="1"/><rect x="11" y="7" width="3" height="10" rx="1"/><rect x="16" y="4" width="3" height="13" rx="1"/>',
    "megaphone": '<path d="M3 11v2a2 2 0 002 2h2l5 4V5L7 9H5a2 2 0 00-2 2z"/><path d="M16 9a5 5 0 010 6"/><path d="M19 6a9 9 0 010 12"/>',
    "document": '<path d="M6 2h9l5 5v15a2 2 0 01-2 2H6a2 2 0 01-2-2V4a2 2 0 012-2z"/><path d="M14 2v6h6"/><path d="M8 13h8M8 17h5"/>',
    "spark": '<path d="M12 2l2.4 7.2L22 12l-7.6 2.8L12 22l-2.4-7.2L2 12l7.6-2.8L12 2z"/>',
    "rocket": '<path d="M12 2c4 3 6 7 6 11l-6 4-6-4c0-4 2-8 6-11z"/><circle cx="12" cy="10" r="2"/><path d="M9 18l-2 4M15 18l2 4"/>',
    "users": '<circle cx="9" cy="8" r="3"/><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6"/><circle cx="17" cy="9" r="2.5"/><path d="M17 14c2.5 0 4.5 2 4.5 4.5"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 010 18M12 3a14 14 0 000 18"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/>',
    "rupee": '<path d="M7 4h10M7 9h10M7 4a5 5 0 015 5c0 3-2.5 5-5 5l6 6"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.5 2.5L16 9.5"/>',
}

PILLAR_SHAPE = {
    "tax": '<rect x="3" y="3" width="18" height="18" rx="4" fill="#F4A51C"/>',
    "tone": '<circle cx="12" cy="12" r="9" fill="#F4A51C"/>',
    "growth": '<line x1="19" y1="5" x2="5" y2="19" stroke="#F4A51C" stroke-width="4" stroke-linecap="round"/>',
}


def _font_faces_css() -> str:
    sg_b = (FONTS_DIR / "SpaceGrotesk-Bold.ttf").resolve().as_uri()
    sg_sb = (FONTS_DIR / "SpaceGrotesk-SemiBold.ttf").resolve().as_uri()
    in_r = (FONTS_DIR / "Inter-Regular.ttf").resolve().as_uri()
    in_m = (FONTS_DIR / "Inter-Medium.ttf").resolve().as_uri()
    in_sb = (FONTS_DIR / "Inter-SemiBold.ttf").resolve().as_uri()
    return f"""
    @font-face {{ font-family: 'Space Grotesk'; src: url('{sg_sb}') format('truetype'); font-weight: 600; }}
    @font-face {{ font-family: 'Space Grotesk'; src: url('{sg_b}') format('truetype'); font-weight: 700; }}
    @font-face {{ font-family: 'Inter'; src: url('{in_r}') format('truetype'); font-weight: 400; }}
    @font-face {{ font-family: 'Inter'; src: url('{in_m}') format('truetype'); font-weight: 500; }}
    @font-face {{ font-family: 'Inter'; src: url('{in_sb}') format('truetype'); font-weight: 600 700; }}
    """


def _logo_data_uri() -> str:
    if LOGO_DARK.exists():
        b64 = base64.b64encode(LOGO_DARK.read_bytes()).decode("ascii")
        return f"data:image/png;base64,{b64}"
    return ""


def _highlight_gold(text: str) -> str:
    safe = html.escape(text)
    return re.sub(r"\*\*(.+?)\*\*", r'<span class="gold">\1</span>', safe)


def _safe_zone(slot: str) -> dict:
    if slot == "reel":
        return {"top": 270, "bottom": 470, "left": 64, "right": 152, "sub_margin_v": 410}
    return {"top": 258, "bottom": 365, "left": 68, "right": 68, "sub_margin_v": 340}


def _scene_header_html(script: dict, sz: dict) -> str:
    logo_uri = _logo_data_uri()
    pillar = script.get("pillar", "tax")
    pillar_label = pillar.capitalize()
    shape_markup = PILLAR_SHAPE.get(pillar, PILLAR_SHAPE["tax"])
    logo_img = f'<img src="{logo_uri}" class="logo-img" />' if logo_uri else '<span class="brand-fallback">Tax <span class="gold">&amp;</span> Tone</span>'

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  {_font_faces_css()}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ width: 1080px; height: 1920px; background: transparent; overflow: hidden; font-family: 'Inter', sans-serif; color: #FFF; }}
  .scrim {{
    position: absolute; inset: 0;
    background: linear-gradient(
      180deg,
      rgba(14,23,41,0.52) 0%,
      rgba(14,23,41,0.12) 28%,
      rgba(14,23,41,0.18) 54%,
      rgba(14,23,41,0.82) 84%,
      rgba(14,23,41,0.92) 100%
    );
  }}
  .top-bar {{
    position: absolute;
    top: {sz['top']}px;
    left: {sz['left']}px;
    right: {sz['right']}px;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }}
  .logo-img {{ height: 50px; width: auto; filter: drop-shadow(0 4px 12px rgba(0,0,0,0.45)); }}
  .brand-fallback {{ font-family: 'Space Grotesk', sans-serif; font-weight: 700; font-size: 36px; }}
  .gold {{ color: #F4A51C; }}
  .pillar-chip {{
    display: flex; align-items: center; gap: 10px;
    padding: 10px 22px; border-radius: 999px;
    background: rgba(14,23,41,0.68);
    border: 1.5px solid rgba(244,165,28,0.7);
    font-size: 22px; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase;
  }}
  .progress-bg {{
    position: absolute;
    top: {sz['top'] - 28}px;
    left: {sz['left']}px;
    right: {sz['right']}px;
    height: 6px; border-radius: 99px;
    background: rgba(255,255,255,0.25);
  }}
</style>
</head>
<body>
  <div class="scrim"></div>
  <div class="progress-bg"></div>
  <div class="top-bar">
    {logo_img}
    <div class="pillar-chip">
      <svg width="18" height="18" viewBox="0 0 24 24">{shape_markup}</svg>
      <span>{pillar_label}</span>
    </div>
  </div>
</body>
</html>"""


def _scene_card_html(script: dict, scene: dict, scene_idx: int, is_cta: bool, sz: dict) -> str:
    brand = script["brand"]
    icon_markup = ICONS_SVG.get(scene.get("icon", "spark"), ICONS_SVG["spark"])
    event_blend = script.get("event_blend", "").strip()
    eyebrow = html.escape(event_blend if (scene_idx == 0 and event_blend) else scene.get("badge") or script.get("eyebrow", "Business Fact"))

    card_bottom = sz["bottom"] + (100 if not is_cta else 55)

    if is_cta:
        inner = f"""
        <div class="cta-card">
          <div class="icon-row">
            <div class="icon-badge"><svg viewBox="0 0 24 24" class="icon-svg">{icon_markup}</svg></div>
            <div class="eyebrow-dark">Connect with Tax &amp; Tone</div>
          </div>
          <h1 class="headline-dark">{html.escape(script.get('cta_line', scene.get('headline', 'Let us handle it end-to-end.')))}</h1>
          <div class="contact-list">
            <div class="c-item"><span class="dot-wa"></span><span><strong>{html.escape(brand['phone'])}</strong> &nbsp;·&nbsp; WhatsApp / Call</span></div>
            <div class="c-item"><span class="dot-navy"></span><span><strong>{html.escape(brand['website'])}</strong></span></div>
            <div class="c-item"><span class="dot-navy"></span><span><strong>{html.escape(brand['email'])}</strong></span></div>
          </div>
        </div>
        """
    else:
        inner = f"""
        <div class="glass-card">
          <div class="icon-row">
            <div class="icon-badge-dark"><svg viewBox="0 0 24 24" class="icon-svg-gold">{icon_markup}</svg></div>
            <div class="eyebrow">{eyebrow}</div>
          </div>
          <h1 class="headline">{_highlight_gold(scene.get('headline', ''))}</h1>
          <p class="subtext">{html.escape(scene.get('subtext', ''))}</p>
        </div>
        """

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  {_font_faces_css()}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ width: 1080px; height: 1920px; background: transparent; overflow: hidden; font-family: 'Inter', sans-serif; }}
  .wrap {{
    position: absolute;
    left: {sz['left']}px;
    right: {sz['right']}px;
    bottom: {card_bottom}px;
  }}
  .glass-card {{
    background: rgba(14,23,41,0.72);
    border: 2px solid rgba(244,165,28,0.45);
    border-radius: 30px;
    padding: 36px 40px;
    box-shadow: 0 20px 55px rgba(0,0,0,0.45);
    display: flex; flex-direction: column; gap: 18px;
  }}
  .cta-card {{
    background: #F4A51C;
    border-radius: 30px;
    padding: 38px 40px;
    box-shadow: 0 22px 60px rgba(0,0,0,0.5);
    display: flex; flex-direction: column; gap: 20px;
    color: #0E1729;
  }}
  .icon-row {{ display: flex; align-items: center; gap: 18px; }}
  .icon-badge-dark {{
    width: 72px; height: 72px; border-radius: 20px;
    background: rgba(244,165,28,0.16);
    border: 2px solid #F4A51C;
    display: flex; align-items: center; justify-content: center;
  }}
  .icon-badge {{
    width: 68px; height: 68px; border-radius: 20px;
    background: #0E1729;
    display: flex; align-items: center; justify-content: center;
  }}
  .icon-svg-gold {{ width: 40px; height: 40px; fill: none; stroke: #F4A51C; stroke-width: 2.3; stroke-linecap: round; stroke-linejoin: round; }}
  .icon-svg {{ width: 38px; height: 38px; fill: none; stroke: #F4A51C; stroke-width: 2.3; stroke-linecap: round; stroke-linejoin: round; }}
  .eyebrow {{ font-size: 24px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: #F4A51C; }}
  .eyebrow-dark {{ font-size: 23px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: #0E1729; }}
  .headline {{ font-family: 'Space Grotesk', sans-serif; font-weight: 700; font-size: 54px; line-height: 1.08; letter-spacing: -0.025em; color: #FFF; }}
  .headline-dark {{ font-family: 'Space Grotesk', sans-serif; font-weight: 700; font-size: 44px; line-height: 1.1; letter-spacing: -0.02em; color: #0E1729; }}
  .gold {{ color: #F4A51C; }}
  .subtext {{ font-size: 30px; line-height: 1.35; color: #E3E7EE; font-weight: 500; }}
  .contact-list {{ display: flex; flex-direction: column; gap: 11px; margin-top: 4px; font-size: 27px; color: #0E1729; }}
  .c-item {{ display: flex; align-items: center; gap: 14px; }}
  .dot-wa {{ width: 18px; height: 18px; border-radius: 50%; background: #25D366; border: 3px solid #0E1729; display: inline-block; }}
  .dot-navy {{ width: 14px; height: 14px; border-radius: 50%; background: #0E1729; display: inline-block; margin-left: 2px; }}
</style>
</head>
<body>
  <div class="wrap">{inner}</div>
</body>
</html>"""


def render_reel_cover(
    script: dict,
    hero_media_path: Path | None,
    hero_media_type: str | None,
    out_jpg: Path,
) -> Path:
    """Create a high-CTR 1080x1920 Reel thumbnail centered inside IG's 4:5 / 1:1 grid safe zone."""
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    frame_jpg = out_jpg.with_suffix(".frame.jpg")

    bg_data_uri = ""
    if hero_media_type == "video" and hero_media_path and hero_media_path.exists():
        subprocess.run(
            [
                "ffmpeg", "-y", "-ss", "0.8", "-i", str(hero_media_path),
                "-frames:v", "1",
                "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
                "-q:v", "2",
                str(frame_jpg),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        b64 = base64.b64encode(frame_jpg.read_bytes()).decode("ascii")
        bg_data_uri = f"data:image/jpeg;base64,{b64}"
    elif hero_media_type == "image" and hero_media_path and hero_media_path.exists():
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(hero_media_path),
                "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
                "-q:v", "2",
                str(frame_jpg),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        b64 = base64.b64encode(frame_jpg.read_bytes()).decode("ascii")
        bg_data_uri = f"data:image/jpeg;base64,{b64}"

    logo_uri = _logo_data_uri()
    pillar = script.get("pillar", "tax")
    pillar_label = pillar.capitalize()
    shape_markup = PILLAR_SHAPE.get(pillar, PILLAR_SHAPE["tax"])
    event_blend = script.get("event_blend", "").strip()
    eyebrow = html.escape(event_blend or script.get("eyebrow", "MUST KNOW"))
    headline_html = _highlight_gold(script.get("headline", "Protect & grow your business."))
    service_label = html.escape(script.get("service", "Tax & Tone"))
    bg_img_tag = f'<img class="bg-photo" src="{bg_data_uri}" />' if bg_data_uri else ""
    logo_img = f'<img src="{logo_uri}" class="logo-img" />' if logo_uri else '<span class="gold">Tax &amp; Tone</span>'

    # Everything important sits strictly inside y=420..1500 (safe in 1:1 grid, 4:5 feed, & 9:16 Reels!)
    cover_html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  {_font_faces_css()}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ width: 1080px; height: 1920px; overflow: hidden; font-family: 'Inter', sans-serif; color: #FFF; background: #0E1729; }}
  .bg-photo {{
    position: absolute;
    inset: 0;
    width: 1080px;
    height: 1920px;
    object-fit: cover;
    object-position: center;
    filter: contrast(1.08) saturate(1.12);
  }}
  .scrim {{
    position: absolute; inset: 0;
    background: linear-gradient(
      180deg,
      rgba(14,23,41,0.70) 0%,
      rgba(14,23,41,0.18) 28%,
      rgba(14,23,41,0.32) 48%,
      rgba(14,23,41,0.76) 72%,
      rgba(14,23,41,0.94) 100%
    );
  }}
  .gold-glow {{
    position: absolute;
    inset: 0;
    background: radial-gradient(circle at 82% 24%, rgba(244,165,28,0.22) 0%, rgba(244,165,28,0) 48%);
  }}
  .accent-bar {{ position: absolute; top: 0; left: 0; right: 0; height: 14px; background: #F4A51C; }}
  /* Centered 1080x1080 Instagram Profile Grid Safe Zone (y=420 to y=1500) */
  .safe-grid {{
    position: absolute;
    top: 440px;
    left: 72px;
    right: 72px;
    height: 1030px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    align-items: flex-start;
  }}
  .top-row {{
    width: 100%;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }}
  .logo-img {{ height: 56px; width: auto; filter: drop-shadow(0 6px 18px rgba(0,0,0,0.65)); }}
  .pillar-chip {{
    display: flex; align-items: center; gap: 10px;
    padding: 12px 24px; border-radius: 999px;
    background: rgba(14,23,41,0.78);
    border: 2px solid #F4A51C;
    font-size: 23px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase;
    box-shadow: 0 8px 24px rgba(0,0,0,0.45);
  }}
  .hero-copy {{
    display: flex;
    flex-direction: column;
    gap: 24px;
    width: 100%;
    background: linear-gradient(135deg, rgba(14,23,41,0.76) 0%, rgba(14,23,41,0.52) 100%);
    border: 1.5px solid rgba(255,255,255,0.18);
    border-left: 8px solid #F4A51C;
    border-radius: 26px;
    padding: 34px 38px;
    backdrop-filter: blur(8px);
    box-shadow: 0 22px 54px rgba(0,0,0,0.52);
  }}
  .eyebrow-pill {{
    display: inline-block;
    align-self: flex-start;
    padding: 10px 22px;
    border-radius: 10px;
    background: #F4A51C;
    color: #0E1729;
    font-size: 24px;
    font-weight: 700;
    letter-spacing: 0.07em;
    text-transform: uppercase;
  }}
  .headline {{
    font-family: 'Space Grotesk', sans-serif;
    font-weight: 700;
    font-size: 76px;
    line-height: 1.05;
    letter-spacing: -0.03em;
    text-shadow: 0 8px 28px rgba(0,0,0,0.7);
  }}
  .gold {{ color: #F4A51C; }}
  .service-line {{
    font-size: 30px;
    font-weight: 600;
    color: #E3E7EE;
  }}
  .bottom-row {{
    width: 100%;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }}
  .watch-pill {{
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 18px 32px;
    border-radius: 999px;
    background: #F4A51C;
    color: #0E1729;
    font-family: 'Space Grotesk', sans-serif;
    font-weight: 700;
    font-size: 29px;
    box-shadow: 0 12px 30px rgba(244,165,28,0.4);
  }}
  .play-tri {{
    width: 0; height: 0;
    border-left: 18px solid #0E1729;
    border-top: 11px solid transparent;
    border-bottom: 11px solid transparent;
  }}
  .site {{
    font-size: 28px;
    font-weight: 600;
    color: #F4F6F9;
    text-shadow: 0 4px 16px rgba(0,0,0,0.7);
  }}
</style>
</head>
<body>
  {bg_img_tag}
  <div class="scrim"></div>
  <div class="gold-glow"></div>
  <div class="accent-bar"></div>
  <div class="safe-grid">
    <div class="top-row">
      {logo_img}
      <div class="pillar-chip">
        <svg width="20" height="20" viewBox="0 0 24 24">{shape_markup}</svg>
        <span>{pillar_label}</span>
      </div>
    </div>
    <div class="hero-copy">
      <div class="eyebrow-pill">{eyebrow}</div>
      <h1 class="headline">{headline_html}</h1>
      <div class="service-line">{service_label}</div>
    </div>
    <div class="bottom-row">
      <div class="watch-pill"><span class="play-tri"></span><span>WATCH IN 30s</span></div>
      <div class="site">taxandtone.com</div>
    </div>
  </div>
</body>
</html>"""

    tmp_png = out_jpg.with_suffix(".cover.png")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        page.set_content(cover_html, wait_until="load")
        page.screenshot(path=str(tmp_png))
        browser.close()

    subprocess.run(
        ["ffmpeg", "-y", "-i", str(tmp_png), "-q:v", "2", str(out_jpg)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    frame_jpg.unlink(missing_ok=True)
    tmp_png.unlink(missing_ok=True)
    return out_jpg


def _fmt_ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs == 100:
        cs = 0
        s += 1
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _build_karaoke_ass(subtitle_text: str, audio_duration: float, sz: dict, out_ass: Path) -> Path:
    words = re.findall(r"\S+", (subtitle_text or "").strip())
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: TT,Inter,44,&H001CA5F4,&H00FFFFFF,&H000E1729,&H800E1729,1,0,0,0,100,100,0,0,1,4,2,2,{sz['left']},{sz['right']},{sz['sub_margin_v']},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    if not words:
        out_ass.write_text(header, encoding="utf-8")
        return out_ass

    chunk_size = 4
    chunks = [words[i:i + chunk_size] for i in range(0, len(words), chunk_size)]
    total_chars = max(1, sum(len(w) for w in words))
    usable_dur = max(2.0, audio_duration - 0.15)
    t = 0.05

    lines = []
    for chunk in chunks:
        chunk_chars = sum(len(w) for w in chunk)
        dur = usable_dur * (chunk_chars / total_chars)
        start = _fmt_ass_time(t)
        end = _fmt_ass_time(t + dur)
        k_parts = []
        for w in chunk:
            cs = max(10, int(round((dur * (len(w) / max(1, chunk_chars))) * 100)))
            safe_w = w.replace("{", "").replace("}", "")
            k_parts.append(f"{{\\k{cs}}}{safe_w}")
        lines.append(f"Dialogue: 0,{start},{end},TT,,0,0,0,,{' '.join(k_parts)}")
        t += dur

    out_ass.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")
    return out_ass


def _build_music_bed(duration: float, out_wav: Path) -> Path:
    tracks = list(MUSIC_DIR.glob("*.mp3")) + list(MUSIC_DIR.glob("*.wav"))
    fade_out_st = max(0.0, duration - 1.8)
    if tracks:
        chosen = random.choice(tracks)
        print(f"[MUSIC] Using bundled track: {chosen.name}")
        subprocess.run(
            [
                "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(chosen),
                "-t", f"{duration:.3f}",
                "-af", f"volume=0.14,afade=t=in:st=0:d=1.2,afade=t=out:st={fade_out_st:.3f}:d=1.8",
                str(out_wav),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        return out_wav

    print("[MUSIC] No custom track in assets/music/ — generating warm ambient pad")
    expr = (
        "0.035*sin(2*PI*130.81*t)+0.028*sin(2*PI*196.00*t)"
        "+0.022*sin(2*PI*246.94*t)+0.020*sin(2*PI*293.66*t)"
        "+0.015*sin(2*PI*329.63*t)*(0.75+0.25*sin(2*PI*0.35*t))"
    )
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", f"aevalsrc={expr}:s=44100:d={duration:.3f}",
            "-af", f"lowpass=f=900,afade=t=in:st=0:d=1.4,afade=t=out:st={fade_out_st:.3f}:d=1.8",
            str(out_wav),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    return out_wav


def _render_pngs(script: dict, overlays_dir: Path, sz: dict) -> tuple[Path, list[Path]]:
    overlays_dir.mkdir(parents=True, exist_ok=True)
    header_png = overlays_dir / "header.png"
    cards: list[Path] = []
    scenes = script["scenes"]

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        page.set_content(_scene_header_html(script, sz), wait_until="load")
        page.screenshot(path=str(header_png), omit_background=True)

        for idx, scene in enumerate(scenes):
            is_cta = idx == len(scenes) - 1
            page.set_content(_scene_card_html(script, scene, idx, is_cta, sz), wait_until="load")
            out_png = overlays_dir / f"card_{idx}.png"
            page.screenshot(path=str(out_png), omit_background=True)
            cards.append(out_png)
        browser.close()
    return header_png, cards


def _build_scene_clip(
    media_path: Path | None,
    media_type: str | None,
    header_png: Path,
    card_png: Path,
    duration: float,
    out_mp4: Path,
) -> Path:
    fps = 30
    frames = max(1, int(round(duration * fps)))
    fade_out_st = max(0.0, duration - 0.30)

    card_anim = (
        f"[2:v]format=rgba,fade=t=in:st=0.05:d=0.40:alpha=1,"
        f"fade=t=out:st={fade_out_st:.3f}:d=0.25:alpha=1[card];"
        f"[bg][1:v]overlay=0:0:shortest=1[tmp];"
        f"[tmp][card]overlay=x=0:y='if(lt(t,0.45),64*(1-t/0.45)*(1-t/0.45),0)':shortest=1[v]"
    )

    if media_type == "video" and media_path and media_path.exists():
        bg_chain = (
            f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase,"
            f"crop=1080:1920,setsar=1,fps={fps},trim=duration={duration:.3f},setpts=PTS-STARTPTS[bg];"
        )
        inputs = ["-stream_loop", "-1", "-i", str(media_path)]
    elif media_type == "image" and media_path and media_path.exists():
        bg_chain = (
            f"[0:v]scale=1240:2204:force_original_aspect_ratio=increase,crop=1240:2204,"
            f"zoompan=z='min(zoom+0.0012,1.12)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps={fps},"
            f"setsar=1[bg];"
        )
        inputs = ["-loop", "1", "-t", f"{duration:.3f}", "-i", str(media_path)]
    else:
        bg_chain = f"[0:v]setsar=1[bg];"
        inputs = ["-f", "lavfi", "-i", f"color=c=0x0E1729:s=1080x1920:r={fps}:d={duration:.3f}"]

    cmd = [
        "ffmpeg", "-y",
        *inputs,
        "-loop", "1", "-t", f"{duration:.3f}", "-i", str(header_png),
        "-loop", "1", "-t", f"{duration:.3f}", "-i", str(card_png),
        "-filter_complex", bg_chain + card_anim,
        "-map", "[v]",
        "-t", f"{duration:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
        "-an", str(out_mp4),
    ]
    subprocess.run(cmd, check=True)
    return out_mp4


def render_video(
    script: dict,
    scene_media: list[tuple[Path | None, str | None]],
    voiceover_wav: Path,
    audio_duration: float,
    work_dir: Path,
    out_mp4: Path,
) -> Path:
    work_dir.mkdir(parents=True, exist_ok=True)
    sz = _safe_zone(script.get("slot", "reel"))
    header_png, cards = _render_pngs(script, work_dir / "overlays", sz)

    total_duration = audio_duration + 1.1
    per_scene = total_duration / len(cards)

    clips: list[Path] = []
    for idx, card_png in enumerate(cards):
        media_path, media_type = scene_media[idx]
        clip_path = work_dir / f"clip_{idx}.mp4"
        _build_scene_clip(media_path, media_type, header_png, card_png, per_scene, clip_path)
        clips.append(clip_path)

    concat_list = work_dir / "concat.txt"
    concat_list.write_text(
        "\n".join(f"file '{c.resolve()}'" for c in clips) + "\n",
        encoding="utf-8",
    )
    concat_mp4 = work_dir / "video_concat.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(concat_mp4)],
        check=True,
    )

    sub_text = script.get("subtitle_text") or script.get("voiceover_script", "")
    ass_path = _build_karaoke_ass(sub_text, audio_duration, sz, work_dir / "captions.ass")
    bar_w = 1080 - sz["left"] - sz["right"]
    bar_y = sz["top"] - 28

    music_wav = _build_music_bed(total_duration, work_dir / "music.wav")
    mixed_wav = work_dir / "mixed.wav"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(voiceover_wav),
            "-i", str(music_wav),
            "-filter_complex",
            "[0:a]apad=pad_dur=1.1[vo];[vo][1:a]amix=inputs=2:duration=first:dropout_transition=2,loudnorm=I=-15:TP=-1.5:LRA=11[a]",
            "-map", "[a]",
            "-t", f"{total_duration:.3f}",
            str(mixed_wav),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    ass_esc = str(ass_path.resolve()).replace(":", r"\:")
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(concat_mp4),
            "-i", str(mixed_wav),
            "-f", "lavfi", "-i", f"color=c=0xF4A51C:s={bar_w}x6:r=30:d={total_duration:.3f}",
            "-filter_complex",
            (
                f"[0:v]subtitles='{ass_esc}'[subbed];"
                f"[2:v]scale=w='max(1,min({bar_w},{bar_w}*t/{total_duration:.3f}))':h=6:eval=frame[bar];"
                f"[subbed][bar]overlay=x={sz['left']}:y={bar_y}:shortest=1[v]"
            ),
            "-map", "[v]",
            "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
            "-movflags", "+faststart",
            "-shortest",
            str(out_mp4),
        ],
        check=True,
    )
    return out_mp4
