# Stickman Survival Files — YouTube Horror & Survival Automation

An end-to-end automated YouTube production studio for **Stickman Horror & Survival** storytelling across 4 flagship series, built for **Shorts (30–60 sec, 9:16)** and **Full Episodes (5–10 min, 16:9)** on a **60-day (2-month) upload schedule**.

## The 4 Series (90 videos in 2 months)

| Series | Codename | Accent | 60-Day Arc |
|--------|----------|--------|------------|
| **1. Zombie Apocalypse** | *Dead Signal* | `#84cc16` | 8 Episodes (7–9.5m) + 15 Shorts |
| **2. 30 Days Trapped in a Building** | *Floor 13* | `#f59e0b` | 8 Episodes (7.5–9.5m) + 15 Shorts |
| **3. Survive a Haunted House** | *Blackwood Manor* | `#ef4444` | 7 Episodes (7–9m) + 15 Shorts |
| **4. Escape from a Mysterious Island** | *Zero Coordinates* | `#38bdf8` | 7 Episodes (7–9m) + 15 Shorts |

**Schedule cadence (Jan 1 – Mar 1, 2027):**
- **Shorts (`9:16`, 1080×1920):** Daily at `19:00 IST` → **60 Shorts**
- **Episodes (`16:9`, 1920×1080):** Every alternate day (Days 1, 3, 5, …, 59) at `18:00 IST` → **30 Long Episodes**
- **Total:** **90 videos** with titles, hooks, chapter outlines, tags, thumbnail copy, and upload timestamps.

---

## Project Structure

```
f:\Stickautomation\
├── config.json                        # Channel branding, voices, moods, render presets
├── run_batch.py                       # One-command CLI orchestrator
├── schedule\
│   ├── calendar_2months.json          # Master 60-day schedule (machine-readable)
│   ├── calendar_2months.csv           # Spreadsheet / Notion / Google Sheets import
│   └── calendar_2months.md            # Weekly editorial calendar
├── storyboards\
│   ├── schema.md                      # JSON storyboard specification
│   ├── shorts\                        # S01–S60 vertical Short storyboards (S01–S04 hand-crafted)
│   └── episodes\                      # E01–E30 horizontal Episode storyboards
├── scripts\
│   ├── generate_schedule.py           # Rebuilds the 2-month calendar
│   ├── generate_story.py              # Storyboard generator (offline templates + optional Gemini AI)
│   ├── stickman_renderer.py           # Procedural Stickman Horror animator + thumbnail generator
│   ├── audio_engine.py                # Procedural horror ambience, 15 SFX cues & TTS fallback chain
│   ├── video_pipeline.py              # Frame-to-FFmpeg MP4 renderer + metadata writer
│   ├── upload_youtube.py              # Optional YouTube Data API v3 auto-uploader
│   └── build_dashboard.py             # Generates dashboard/index.html
├── dashboard\
│   └── index.html                     # Interactive studio dashboard
└── output\
    ├── shorts\                        # Rendered MP4s + .meta.json
    ├── episodes\                      # Rendered MP4s + .meta.json
    └── thumbnails\                    # Generated PNG thumbnails
```

---

## Quick Start

### 1. Open the 2-Month Studio Dashboard
Open [dashboard/index.html](dashboard/index.html) in any browser to filter all 90 scheduled videos by series, format, or week, preview thumbnails/MP4s, and copy render commands.

### 2. Render a Single Short (Full 1080×1920 @ 24fps)
```powershell
python run_batch.py --slot S01
```
Add `--preview` for a fast half-resolution 12fps draft, or `--offline-tts` to force Windows SAPI narration instead of `edge-tts`:
```powershell
python run_batch.py --slot S01 --preview --offline-tts
```

### 3. Render the 4-Series Pilot Pack
```powershell
python run_batch.py --pilot
```

### 4. Batch-Render Your Next Week
```powershell
python run_batch.py --next 5 --format short
python run_batch.py --next 2 --format episode
```

### 5. Upgrade Any Script with Gemini AI (Optional)
Set `GEMINI_API_KEY` and regenerate bespoke multi-beat narration for any slot:
```powershell
$env:GEMINI_API_KEY="YOUR_KEY"
python scripts\generate_story.py --slot E01 --use-ai --overwrite
```

### 6. Auto-Generate & Auto-Upload / Schedule to YouTube
1. Ensure your Gemini key is saved in `f:\Stickautomation\.env` (`GEMINI_API_KEY=...`).
2. Enable **YouTube Data API v3** in Google Cloud Console and save OAuth Desktop credentials as `f:\Stickautomation\client_secret.json`.
3. Run the one-time YouTube login:
```powershell
python scripts\upload_youtube.py --auth-only
```
4. Run the full end-to-end daily pipeline (Gemini script → MP4 render → YouTube scheduled upload → dashboard rebuild):
```powershell
python scripts\auto_publish.py --today
```
Or preview safely without uploading:
```powershell
python scripts\auto_publish.py --today --skip-render --upload-dry-run
```
Manual single-slot upload:
```powershell
python scripts\upload_youtube.py --slot S01 --dry-run
python scripts\upload_youtube.py --slot S01 --schedule
```

### 7. GitHub Actions Cloud Workflow (Fully Automated)
Two workflows are included under `.github/workflows/`:
- **[`daily_publish.yml`](.github/workflows/daily_publish.yml)** — Runs every day at **03:30 UTC (09:00 AM IST)** (plus manual **Run workflow** dispatch): generates Gemini scripts, renders MP4/thumbnails on Ubuntu with FFmpeg + DejaVu/Liberation fonts, uploads/schedules to YouTube, saves outputs as 14-day Artifacts, and commits updated storyboards/schedule/dashboard back to `main`.
- **[`ci.yml`](.github/workflows/ci.yml)** — Compiles Python scripts and validates the 60-day schedule (60 daily Shorts + 30 alternate-day Episodes > 3 min) and all 90 storyboards on every push/PR.

Add these **Repository Secrets** under **GitHub → Settings → Secrets and variables → Actions**:
| Secret | Value |
|--------|-------|
| `GEMINI_API_KEY` | Your Google AI Studio Gemini API key |
| `YOUTUBE_TOKEN_JSON` | Full JSON contents of local `token.json` (generated once via `python scripts\upload_youtube.py --auth-only`) |
| `YOUTUBE_CLIENT_SECRET_JSON` | *(Optional)* Full JSON contents of `client_secret.json` |

*(Optional)* Set a repository variable `GEMINI_MODEL` if you want to override the default `gemini-3.5-flash-lite`. If `YOUTUBE_TOKEN_JSON` is not set yet, the workflow safely runs YouTube upload in **dry-run** mode and still uploads the rendered MP4s as workflow artifacts.

---

## Audio & Visual Engine Highlights
- **Articulated Stickman Rigs:** Humans, Zombies, Ghosts, and Shadows with 14 poses (`idle`, `walk`, `run`, `crouch`, `panic`, `flashlight`, `point`, `barricade`, `climb`, `fight`, `shamble`, `float`, `fall`, `knock`), glowing eyes, sweat drops, and held gear (`flashlight` with volumetric cone, `candle`, `axe`, `bat`, `spear`, `radio`, `bottle`, `backpack`, `key`).
- **12 Atmospheric Environments:** `street`, `corridor`, `stairwell`, `apartment`, `basement`, `attic`, `mansion`, `beach`, `jungle`, `cliff`, `shelter`, `blackout`.
- **Horror FX:** Lightning storms, flickering bulbs, volumetric flashlight cones, drifting fog, rain, embers, ash, glowing spores, camera shake/pan/zoom, vignette, film grain, survival HUD badge, chapter cards, and rolling kinetic captions.
- **Zero-Asset Horror Audio:** Synthesizes unique series ambient beds + 15 SFX cues (`heartbeat`, `thunder`, `footsteps`, `door_creak`, `zombie_groan`, `radio_static`, `scream_sting`, `riser`, `knock`, `glass_break`, `water_drip`, `wind_gust`, `match_strike`, `bang`, `siren`), mixed with automatic voice-ducking!
- **Resilient TTS:** Automatically tries `edge-tts` → Windows **SAPI** (offline) → silent timed subtitles.
