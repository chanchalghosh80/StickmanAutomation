# Storyboard JSON Schema (`storyboards/**/*.json`)

Every video (Short or Episode) is driven by a single declarative JSON storyboard. Both `video_pipeline.py` and `build_dashboard.py` read this schema.

## Top-Level Fields

| Field | Type | Description |
|-------|------|-------------|
| `id` | string | Unique slot ID matching `schedule/calendar_2months.json` (e.g. `S01`, `E01`) |
| `series` | enum | `"zombie"`, `"trapped"`, `"haunted"`, `"island"` |
| `format` | enum | `"short"` (1080×1920, 30–60s) or `"episode"` (1920×1080, 5–10m) |
| `title` | string | YouTube title (SEO-optimized, curiosity gap) |
| `hook` | string | Opening 3-second verbal/visual hook |
| `description` | string | Full YouTube video description |
| `tags` | string[] | YouTube tags |
| `thumbnail` | object | `{ "headline": "DAY 1", "subline": "DON'T OPEN IT", "scene_preset": "street", "actor_pose": "run", "threat": "zombie", "accent": "#84cc16" }` |
| `voice` | string | Optional Edge-TTS voice override (defaults to series voice in `config.json`) |
| `scenes` | array | Ordered list of scene objects |

## Scene Object

| Field | Type | Description |
|-------|------|-------------|
| `id` | string | Short scene identifier (e.g. `"sc_01"`) |
| `duration` | number | Base duration in seconds (automatically extended if TTS narration is longer) |
| `hud` | string | Top-left survival stamp (e.g. `"DAY 01 • 02:14 AM"`, `"FLOOR 13 • WATER: 20%"`) |
| `chapter` | string | Optional chapter title card overlay (great for 5–10 min episodes) |
| `background` | enum | `"street"`, `"apartment"`, `"corridor"`, `"stairwell"`, `"mansion"`, `"attic"`, `"basement"`, `"beach"`, `"jungle"`, `"cliff"`, `"shelter"`, `"blackout"` |
| `lighting` | enum | `"flashlight"`, `"flicker"`, `"moonlight"`, `"candle"`, `"storm"`, `"emergency"`, `"sunrise"`, `"pitch_black"` |
| `weather` | enum | `"none"`, `"rain"`, `"ash"`, `"fog"`, `"spores"`, `"embers"` |
| `camera` | enum | `"static"`, `"zoom_in"`, `"zoom_out"`, `"pan_left"`, `"pan_right"`, `"shake_soft"`, `"shake_hard"` |
| `narration` | string | Spoken narration line (also drives kinetic subtitles) |
| `caption_style` | enum | `"kinetic"`, `"typewriter"`, `"warning"`, `"whisper"` |
| `sfx` | string[] | Any of: `heartbeat`, `thunder`, `footsteps`, `door_creak`, `zombie_groan`, `radio_static`, `scream_sting`, `riser`, `knock`, `glass_break`, `water_drip`, `wind_gust`, `match_strike`, `bang`, `siren` |
| `actors` | array | List of stickman actors on screen |
| `props` | array | Environmental props/threats |

## Actor Object

| Field | Type | Description |
|-------|------|-------------|
| `id` | string | Actor name (`"hero"`, `"survivor2"`, `"zombie_1"`, `"ghost"`) |
| `type` | enum | `"human"`, `"zombie"`, `"ghost"`, `"shadow"` |
| `x` | number | Normalized X position (`0.0` left → `1.0` right) |
| `y` | number | Normalized ground Y position (`0.72`–`0.86` typical) |
| `scale` | number | Size multiplier (`1.0` default) |
| `facing` | enum | `"right"` or `"left"` |
| `pose` | enum | `"idle"`, `"walk"`, `"run"`, `"crouch"`, `"panic"`, `"flashlight"`, `"point"`, `"barricade"`, `"climb"`, `"fight"`, `"shamble"`, `"float"`, `"fall"`, `"knock"` |
| `item` | enum | `"none"`, `"flashlight"`, `"axe"`, `"bat"`, `"candle"`, `"radio"`, `"bottle"`, `"backpack"`, `"spear"`, `"key"` |
| `expression` | enum | `"calm"`, `"scared"`, `"shock"`, `"angry"`, `"blank"`, `"dead"` |
| `move_to_x` | number | Optional end X position to smoothly animate across the scene |

## Prop Object

| Field | Type | Description |
|-------|------|-------------|
| `type` | enum | `"door"`, `"barricade"`, `"window"`, `"car"`, `"tree"`, `"palm"`, `"campfire"`, `"bed"`, `"table"`, `"hanging_bulb"`, `"radio_tower"`, `"crate"`, `"blood_pool"`, `"clock"`, `"stairs"`, `"crate_stack"`, `"signpost"`, `"tv_static"` |
| `x` | number | Normalized X position |
| `y` | number | Optional normalized Y position |
| `scale` | number | Optional scale multiplier |
| `label` | string | Optional text label (e.g. `"EXIT"`, `"FLOOR 13"`, `"SOS"`) |
