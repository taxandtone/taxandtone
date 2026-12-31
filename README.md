# Tax & Tone — Daily Video Story & Reel Automation (GitHub Actions)

Cloud-based automation for **@taxandtone** (`taxandtone.com` · `+91 62047 75620`).

## Schedule (IST, every day)

| Target Time | Format | Workflow | Cron (UTC) | Purpose |
|---|---|---|---|---|
| **11:00 AM IST** | Video Story (12–15s) | `daily_story.yml` | `10 5 * * *` (10:40 AM IST) | Business fact of the day tied to a T&T service + lead-gen CTA & contact details |
| **8:00 PM IST** | Reel (~30s) | `daily_reel.yml` | `10 14 * * *` (7:40 PM IST) | Detailed must-know business explainer tied to a T&T service + CTA & contact details |

## Built-in Rules

- **Alternating languages:** English and Hindi alternate daily (anchored at `2027-01-01` in `config/brand.json`).
- **Puck & Aoede voices:** Gemini TTS (`gemini-2.5-flash-preview-tts` → `gemini-2.5-pro-preview-tts`) alternates **Puck** (male) and **Aoede** (female) across both slots and days.
- **Full-bleed Coverr & Unsplash media:** Videos from Coverr and portrait photos from Unsplash fill the full `1080×1920` screen edge-to-edge (`object-fit: cover`, no boxed frames).
- **Icons & animations:** Animated SVG icons, pillar chips (■ Tax / ● Tone / ╱ Growth), progress bars, Ken Burns zoom, fade transitions, and pulsing WhatsApp/website contact card.
- **Festival, holiday & compliance blending:** `config/calendar_events.json` automatically adapts topics for Indian festivals, national holidays, and tax/GST/TDS/ITR due dates.
- **Lead-gen & no-repeat guards:** 45-day `topic_id` cooldown and one distinct service per slot per day (`data/history.json`).

## Required GitHub Secrets

Add these in **Settings → Secrets and variables → Actions**:

- `GEMINI_API_KEY`
- `COVERR_API_KEY`
- `UNSPLASH_ACCESS_KEY`
- `META_PAGE_TOKEN`
- `IG_USER_ID` (`17841457589811856` for `@taxandtone`)
- `META_PAGE_ID` (`1502850839578261`)

*(No Cloudinary secret needed — videos are hosted temporarily via GitHub Releases using the built-in `GITHUB_TOKEN`.)*

## Pushing to Your New GitHub Repo

```bash
cd ~/Downloads/Tax-and-Tone-Brand-Kit/taxandtone-autopost
git init
git add .
git commit -m "Initial Tax & Tone daily Story & Reel automation"
git branch -M main
git remote add origin https://github.com/<your-username>/<your-new-repo>.git
git push -u origin main
```

Run a safe test first from **Actions → Daily Video Story / Daily 30s Reel → Run workflow → `dry_run: true`**.

## Remove Old Local Schedules (Run in Terminal)

```bash
for slot in post-1100 story-1200 post-1300 story-1700 post-1800; do
  label="com.taxandtone.kilo.$slot"
  launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true
  rm -f "$HOME/Library/LaunchAgents/$label.plist"
done
launchctl bootout "gui/$(id -u)/com.taxandtone.stayawake" 2>/dev/null || true
rm -f "$HOME/Library/LaunchAgents/com.taxandtone.stayawake.plist"
```
