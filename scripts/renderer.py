import html
import re
import subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright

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


def _highlight_gold(text: str) -> str:
    safe = html.escape(text)
    return re.sub(r"\*\*(.+?)\*\*", r'<span class="gold">\1</span>', safe)


def _overlay_html(script: dict, scene: dict, scene_idx: int, total_scenes: int, is_cta: bool) -> str:
    brand = script["brand"]
    pillar = script.get("pillar", "tax")
    pillar_label = pillar.capitalize()
    icon_markup = ICONS_SVG.get(scene.get("icon", "spark"), ICONS_SVG["spark"])
    shape_markup = PILLAR_SHAPE.get(pillar, PILLAR_SHAPE["tax"])
    event_blend = script.get("event_blend", "").strip()
    eyebrow = html.escape(event_blend if (scene_idx == 0 and event_blend) else script.get("eyebrow", "Business Fact"))
    progress_pct = int(((scene_idx + 1) / total_scenes) * 100)

    if is_cta:
        main_card = f"""
        <div class="cta-block">
          <div class="icon-ring">
            <svg viewBox="0 0 24 24" class="icon-svg">{icon_markup}</svg>
          </div>
          <div class="eyebrow">Tax &amp; Tone · {pillar_label}</div>
          <h1 class="headline">{_highlight_gold(script.get('cta_line', scene.get('headline', '')))}</h1>
          <p class="subtext">{html.escape(scene.get('subtext', 'One team. One call. Free business review.'))}</p>
          <div class="contact-strip">
            <div class="contact-item">
              <span class="dot-wa"></span>
              <span>WhatsApp / Call: <strong>{html.escape(brand['phone'])}</strong></span>
            </div>
            <div class="contact-item">
              <span class="dot-gold"></span>
              <span>{html.escape(brand['website'])}</span>
            </div>
          </div>
        </div>
        """
    else:
        main_card = f"""
        <div class="content-block">
          <div class="icon-ring">
            <svg viewBox="0 0 24 24" class="icon-svg">{icon_markup}</svg>
          </div>
          <div class="eyebrow">{eyebrow}</div>
          <h1 class="headline">{_highlight_gold(scene.get('headline', ''))}</h1>
          <p class="subtext">{html.escape(scene.get('subtext', ''))}</p>
        </div>
        """

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@600;700&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1080px;
    height: 1920px;
    background: transparent;
    overflow: hidden;
    font-family: 'Inter', -apple-system, sans-serif;
    color: #FFFFFF;
  }}
  /* Scrim keeps full-bleed media visible edge-to-edge without boxing it in frames */
  .scrim {{
    position: absolute;
    inset: 0;
    background: linear-gradient(
      180deg,
      rgba(14,23,41,0.72) 0%,
      rgba(14,23,41,0.22) 32%,
      rgba(14,23,41,0.45) 58%,
      rgba(14,23,41,0.92) 86%,
      rgba(14,23,41,0.97) 100%
    );
  }}
  /* Respect IG Story / Reel safe zones: top >= 250px, bottom >= 330px */
  .top-bar {{
    position: absolute;
    top: 250px;
    left: 64px;
    right: 64px;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }}
  .brand-pill {{
    display: flex;
    align-items: center;
    gap: 14px;
    font-family: 'Space Grotesk', sans-serif;
    font-weight: 700;
    font-size: 32px;
    letter-spacing: -0.02em;
  }}
  .amp {{ color: #F4A51C; }}
  .pillar-chip {{
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 10px 22px;
    border-radius: 999px;
    background: rgba(14,23,41,0.68);
    border: 1.5px solid rgba(244,165,28,0.55);
    font-size: 24px;
    font-weight: 600;
    letter-spacing: 0.04em;
    text-transform: uppercase;
  }}
  .progress-track {{
    position: absolute;
    top: 218px;
    left: 64px;
    right: 64px;
    height: 6px;
    background: rgba(255,255,255,0.22);
    border-radius: 99px;
    overflow: hidden;
  }}
  .progress-fill {{
    width: {progress_pct}%;
    height: 100%;
    background: #F4A51C;
    border-radius: 99px;
  }}
  .content-block, .cta-block {{
    position: absolute;
    left: 68px;
    right: 68px;
    bottom: 390px;
    display: flex;
    flex-direction: column;
    gap: 24px;
  }}
  .icon-ring {{
    width: 96px;
    height: 96px;
    border-radius: 26px;
    background: rgba(244,165,28,0.18);
    border: 2px solid #F4A51C;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 12px 32px rgba(244,165,28,0.25);
  }}
  .icon-svg {{
    width: 52px;
    height: 52px;
    fill: none;
    stroke: #F4A51C;
    stroke-width: 2.2;
    stroke-linecap: round;
    stroke-linejoin: round;
  }}
  .eyebrow {{
    font-size: 28px;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #F4A51C;
  }}
  .headline {{
    font-family: 'Space Grotesk', sans-serif;
    font-weight: 700;
    font-size: 68px;
    line-height: 1.08;
    letter-spacing: -0.025em;
    text-shadow: 0 6px 24px rgba(0,0,0,0.55);
  }}
  .gold {{ color: #F4A51C; }}
  .subtext {{
    font-size: 36px;
    line-height: 1.38;
    color: #E3E7EE;
    font-weight: 500;
    text-shadow: 0 4px 16px rgba(0,0,0,0.6);
  }}
  .contact-strip {{
    margin-top: 8px;
    padding: 26px 32px;
    border-radius: 22px;
    background: rgba(14,23,41,0.88);
    border: 2px solid #F4A51C;
    display: flex;
    flex-direction: column;
    gap: 12px;
    font-size: 32px;
  }}
  .contact-item {{
    display: flex;
    align-items: center;
    gap: 16px;
  }}
  .dot-wa {{
    width: 18px;
    height: 18px;
    border-radius: 50%;
    background: #25D366;
    display: inline-block;
  }}
  .dot-gold {{
    width: 18px;
    height: 18px;
    border-radius: 50%;
    background: #F4A51C;
    display: inline-block;
  }}
  .footer {{
    position: absolute;
    left: 68px;
    right: 68px;
    bottom: 330px;
    display: flex;
    justify-content: space-between;
    font-size: 24px;
    color: rgba(201,210,224,0.88);
    font-weight: 500;
  }}
</style>
</head>
<body>
  <div class="scrim"></div>
  <div class="progress-track"><div class="progress-fill"></div></div>
  <div class="top-bar">
    <div class="brand-pill">
      <svg width="32" height="32" viewBox="0 0 24 24">{shape_markup}</svg>
      <span>Tax <span class="amp">&amp;</span> Tone</span>
    </div>
    <div class="pillar-chip">{pillar_label}</div>
  </div>
  {main_card}
  <div class="footer">
    <span>{html.escape(brand['phone'])}</span>
    <span>{html.escape(brand['website'])}</span>
  </div>
</body>
</html>"""


def _render_overlay_pngs(script: dict, overlays_dir: Path) -> list[Path]:
    overlays_dir.mkdir(parents=True, exist_ok=True)
    scenes = script["scenes"]
    paths: list[Path] = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        for idx, scene in enumerate(scenes):
            is_cta = idx == len(scenes) - 1
            html_str = _overlay_html(script, scene, idx, len(scenes), is_cta)
            page.set_content(html_str, wait_until="networkidle")
            out_png = overlays_dir / f"overlay_{idx}.png"
            page.screenshot(path=str(out_png), omit_background=True)
            paths.append(out_png)
        browser.close()
    return paths


def _build_scene_clip(
    media_path: Path | None,
    media_type: str | None,
    overlay_png: Path,
    duration: float,
    out_mp4: Path,
) -> Path:
    fps = 30
    frames = max(1, int(round(duration * fps)))
    fade_out_start = max(0.0, duration - 0.35)

    # Full-bleed edge-to-edge scaling with NO letterboxing/boxing + animated fade/zoom
    if media_type == "video" and media_path and media_path.exists():
        cmd = [
            "ffmpeg", "-y",
            "-stream_loop", "-1", "-i", str(media_path),
            "-loop", "1", "-t", f"{duration:.3f}", "-i", str(overlay_png),
            "-filter_complex",
            (
                f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase,"
                f"crop=1080:1920,setsar=1,fps={fps},trim=duration={duration:.3f},setpts=PTS-STARTPTS[bg];"
                f"[1:v]format=rgba,fade=t=in:st=0:d=0.45:alpha=1,fade=t=out:st={fade_out_start:.3f}:d=0.3:alpha=1[ov];"
                f"[bg][ov]overlay=0:0:shortest=1[v]"
            ),
            "-map", "[v]",
            "-t", f"{duration:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
            "-an", str(out_mp4),
        ]
    elif media_type == "image" and media_path and media_path.exists():
        # Smooth Ken Burns zoom on full-bleed photo
        cmd = [
            "ffmpeg", "-y",
            "-loop", "1", "-t", f"{duration:.3f}", "-i", str(media_path),
            "-loop", "1", "-t", f"{duration:.3f}", "-i", str(overlay_png),
            "-filter_complex",
            (
                f"[0:v]scale=1240:2204:force_original_aspect_ratio=increase,crop=1240:2204,"
                f"zoompan=z='min(zoom+0.0009,1.10)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps={fps},"
                f"setsar=1[bg];"
                f"[1:v]format=rgba,fade=t=in:st=0:d=0.45:alpha=1,fade=t=out:st={fade_out_start:.3f}:d=0.3:alpha=1[ov];"
                f"[bg][ov]overlay=0:0:shortest=1[v]"
            ),
            "-map", "[v]",
            "-t", f"{duration:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
            "-an", str(out_mp4),
        ]
    else:
        # Clean navy fallback background if both APIs return nothing
        cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", f"color=c=0x0E1729:s=1080x1920:r={fps}:d={duration:.3f}",
            "-loop", "1", "-t", f"{duration:.3f}", "-i", str(overlay_png),
            "-filter_complex",
            (
                f"[1:v]format=rgba,fade=t=in:st=0:d=0.45:alpha=1[ov];"
                f"[0:v][ov]overlay=0:0:shortest=1[v]"
            ),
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
    overlays = _render_overlay_pngs(script, work_dir / "overlays")

    # Add 0.8s tail after voiceover finishes so CTA stays readable
    total_duration = audio_duration + 0.8
    per_scene = total_duration / len(overlays)

    clips: list[Path] = []
    for idx, overlay in enumerate(overlays):
        media_path, media_type = scene_media[idx]
        clip_path = work_dir / f"clip_{idx}.mp4"
        _build_scene_clip(media_path, media_type, overlay, per_scene, clip_path)
        clips.append(clip_path)

    concat_list = work_dir / "concat.txt"
    concat_list.write_text(
        "\n".join(f"file '{c.resolve()}'" for c in clips) + "\n",
        encoding="utf-8",
    )

    video_only = work_dir / "video_only.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(video_only)],
        check=True,
    )

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(video_only),
            "-i", str(voiceover_wav),
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
            "-movflags", "+faststart",
            "-shortest",
            str(out_mp4),
        ],
        check=True,
    )
    return out_mp4
