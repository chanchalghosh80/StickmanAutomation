"""Generate complete Stickman Horror & Survival storyboard JSON files.

Works offline out-of-the-box with a rich procedural storyboard template engine
tailored to all 4 series (Zombie, Trapped 30 Days, Haunted House, Mysterious Island).
If GEMINI_API_KEY is set and --use-ai is passed, uses google-genai to write bespoke scripts!

Usage:
  python scripts/generate_story.py --slot S05
  python scripts/generate_story.py --slot E01 --use-ai --overwrite
  python scripts/generate_story.py --format episode --use-ai --overwrite
  python scripts/generate_story.py --all-missing
"""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"
SCHEDULE_PATH = ROOT / "schedule" / "calendar_2months.json"

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
except ImportError:
    pass

VALID_BACKGROUNDS = {
    "street", "apartment", "corridor", "stairwell", "mansion", "attic",
    "basement", "beach", "jungle", "cliff", "shelter", "blackout",
}
VALID_LIGHTINGS = {
    "flashlight", "flicker", "moonlight", "candle", "storm",
    "emergency", "sunrise", "pitch_black",
}
VALID_WEATHERS = {"none", "rain", "ash", "fog", "spores", "embers"}
VALID_CAMERAS = {
    "static", "zoom_in", "zoom_out", "pan_left", "pan_right",
    "shake_soft", "shake_hard",
}
VALID_CAPTION_STYLES = {"kinetic", "typewriter", "warning", "whisper"}
VALID_SFX = {
    "heartbeat", "thunder", "footsteps", "door_creak", "zombie_groan",
    "radio_static", "scream_sting", "riser", "knock", "glass_break",
    "water_drip", "wind_gust", "match_strike", "bang", "siren",
}
VALID_ACTOR_TYPES = {"human", "zombie", "ghost", "shadow"}
VALID_POSES = {
    "idle", "walk", "run", "crouch", "panic", "flashlight", "point",
    "barricade", "climb", "fight", "shamble", "float", "fall", "knock",
}
VALID_ITEMS = {
    "none", "flashlight", "axe", "bat", "candle", "radio",
    "bottle", "backpack", "spear", "key",
}
VALID_EXPRESSIONS = {"calm", "scared", "shock", "angry", "blank", "dead"}
MIN_EPISODE_SEC = 210.0  # 3.5 minutes (guarantees > 3 min long videos)
WORDS_PER_SEC = 2.35     # ~141 wpm typical dramatic horror TTS pace


SERIES_DEFAULTS: Dict[str, dict] = {
    "zombie": {
        "backgrounds": ["street", "corridor", "apartment", "stairwell", "blackout"],
        "lightings": ["flashlight", "emergency", "flicker", "moonlight"],
        "weather": "ash",
        "threat": "zombie",
        "threat_pose": "shamble",
        "item": "flashlight",
        "sfx_pool": ["siren", "zombie_groan", "heartbeat", "footsteps", "bang", "radio_static"],
    },
    "trapped": {
        "backgrounds": ["apartment", "corridor", "stairwell", "basement", "blackout"],
        "lightings": ["flicker", "emergency", "flashlight", "pitch_black"],
        "weather": "none",
        "threat": "shadow",
        "threat_pose": "idle",
        "item": "bottle",
        "sfx_pool": ["water_drip", "knock", "heartbeat", "door_creak", "riser", "radio_static"],
    },
    "haunted": {
        "backgrounds": ["mansion", "attic", "corridor", "basement", "blackout"],
        "lightings": ["candle", "storm", "flicker", "pitch_black"],
        "weather": "rain",
        "threat": "ghost",
        "threat_pose": "float",
        "item": "candle",
        "sfx_pool": ["thunder", "door_creak", "knock", "heartbeat", "scream_sting", "wind_gust"],
    },
    "island": {
        "backgrounds": ["beach", "jungle", "cliff", "shelter", "blackout"],
        "lightings": ["moonlight", "flashlight", "storm", "sunrise"],
        "weather": "fog",
        "threat": "shadow",
        "threat_pose": "idle",
        "item": "radio",
        "sfx_pool": ["wind_gust", "radio_static", "footsteps", "heartbeat", "riser", "thunder"],
    },
}


def _build_offline_scenes(slot: dict, config: dict) -> List[dict]:
    series = slot["series"]
    is_short = slot["format"] == "short"
    sd = SERIES_DEFAULTS[series]
    bgs = sd["backgrounds"]
    lights = sd["lightings"]
    sfx_pool = sd["sfx_pool"]

    if is_short:
        target = max(30, min(60, int(slot.get("target_duration_sec", 44))))
        beats = [
            ("HOOK", slot["hook"], "zoom_in", "flashlight", "shock", [sfx_pool[0], "riser"], "warning"),
            ("DISCOVERY", "I stayed completely frozen, counting every second in the dark. Whatever was outside already knew I was awake.", "shake_soft", "crouch", "scared", [sfx_pool[1]], "kinetic"),
            ("ESCALATION", "The air turned freezing cold. A single shadow crept across the floor and stopped right in front of me.", "pan_right", "panic", "shock", [sfx_pool[2], sfx_pool[3]], "kinetic"),
            ("MISTAKE", "I reached for the nearest exit—and realized too late that the lock had been opened from the inside.", "zoom_in", "flashlight", "scared", [sfx_pool[4]], "warning"),
            ("CLIMAX", "Then the light flickered once. Twice. On the third blink, it was standing two inches from my face.", "shake_hard", "run", "shock", ["scream_sting", "bang"], "warning"),
            ("CTA", "What would you do in that moment? Comment your survival choice below—and watch the full episode on our channel.", "zoom_out", "point", "calm", ["heartbeat"], "kinetic"),
        ]
        per_beat = round(target / len(beats), 1)
        scenes = []
        for idx, (label, text, cam, pose, expr, sfx, cstyle) in enumerate(beats):
            show_threat = idx in {2, 3, 4}
            actors = [
                {
                    "id": "hero",
                    "type": "human",
                    "x": 0.28 if show_threat else 0.48,
                    "y": 0.69,
                    "scale": 1.15,
                    "facing": "right",
                    "pose": pose,
                    "item": sd["item"] if idx < 5 else "none",
                    "expression": expr,
                    "move_to_x": 0.16 if pose == "run" else (0.34 if show_threat else 0.50),
                }
            ]
            if show_threat:
                actors.append(
                    {
                        "id": "threat_1",
                        "type": sd["threat"],
                        "x": 0.78 - (idx - 2) * 0.10,
                        "y": 0.69,
                        "scale": 1.25 + (idx - 2) * 0.12,
                        "facing": "left",
                        "pose": sd["threat_pose"],
                        "expression": "blank",
                    }
                )
            props = []
            if bgs[idx % len(bgs)] == "apartment":
                props.append({"type": "door", "x": 0.78, "label": "LOCKED"})
            elif bgs[idx % len(bgs)] == "corridor":
                props.append({"type": "hanging_bulb", "x": 0.50, "y": 0.18})
            elif bgs[idx % len(bgs)] == "beach":
                props.append({"type": "radio_tower", "x": 0.80})
            elif bgs[idx % len(bgs)] == "mansion":
                props.append({"type": "clock", "x": 0.82, "label": "12:07"})

            scenes.append(
                {
                    "id": f"sc_{idx + 1:02d}",
                    "duration": per_beat,
                    "hud": f"{slot['thumb_headline']} • {label}",
                    "background": bgs[idx % len(bgs)],
                    "lighting": lights[idx % len(lights)],
                    "weather": sd["weather"] if idx in {0, 2, 4} else "none",
                    "camera": cam,
                    "narration": text,
                    "caption_style": cstyle,
                    "sfx": sfx,
                    "actors": actors,
                    "props": props,
                }
            )
        return scenes

    # Full Episode (5-10 min): expand chapter outline into 6 chapters × 4 rich scenes (24 scenes)
    chapters = slot.get("chapter_outline") or [
        "00:00 The Warning",
        "01:30 First Step",
        "03:00 No Turning Back",
        "04:30 The Trap",
        "06:00 Breaking Point",
        "07:30 Cliffhanger",
    ]
    target = int(slot.get("target_duration_sec", 450))
    n_scenes = len(chapters) * 4
    per_scene = round(target / n_scenes, 1)
    scenes = []
    for ci, ch in enumerate(chapters):
        ch_title = re.sub(r"^\d+:\d+\s*", "", ch)
        for bi in range(4):
            idx = ci * 4 + bi
            show_threat = (ci >= 2 and bi >= 2) or (ci == 5 and bi == 3)
            narr = (
                slot["hook"]
                if idx == 0
                else f"Chapter {ci + 1}, {ch_title}. Every minute felt heavier than the last. "
                     f"I checked my gear, listened to the silence, and pushed one step deeper before the light failed again."
            )
            actors = [
                {
                    "id": "hero",
                    "type": "human",
                    "x": 0.24 + (bi * 0.06),
                    "y": 0.78,
                    "scale": 1.15,
                    "facing": "right",
                    "pose": ["flashlight", "walk", "crouch", "run"][bi],
                    "item": sd["item"],
                    "expression": "shock" if show_threat else "scared",
                    "move_to_x": 0.34 + (bi * 0.06),
                }
            ]
            if show_threat:
                actors.append(
                    {
                        "id": "threat_1",
                        "type": sd["threat"],
                        "x": 0.78,
                        "y": 0.78,
                        "scale": 1.28,
                        "facing": "left",
                        "pose": sd["threat_pose"],
                        "expression": "blank",
                    }
                )
            scenes.append(
                {
                    "id": f"sc_{idx + 1:02d}",
                    "duration": per_scene,
                    "hud": f"EP {slot.get('episode_number', 1)} • {ch_title.upper()}",
                    "chapter": ch_title if bi == 0 else "",
                    "background": bgs[(ci + bi) % len(bgs)],
                    "lighting": lights[(ci + bi) % len(lights)],
                    "weather": sd["weather"] if bi % 2 == 0 else "fog",
                    "camera": ["zoom_in", "pan_right", "shake_soft", "zoom_out"][bi],
                    "narration": narr,
                    "caption_style": "warning" if show_threat else "kinetic",
                    "sfx": [sfx_pool[(ci + bi) % len(sfx_pool)]],
                    "actors": actors,
                    "props": [],
                }
            )
    return scenes


def _estimate_narration_stats(scenes: List[dict]) -> tuple[int, float, float]:
    words = sum(len(str(sc.get("narration", "")).split()) for sc in scenes)
    spoken_sec = words / WORDS_PER_SEC
    total_dur = sum(float(sc.get("duration", 0.0)) for sc in scenes)
    return words, spoken_sec, total_dur


def _normalize_scenes(scenes: List[dict], slot: dict, default_y: float) -> List[dict]:
    sd = SERIES_DEFAULTS[slot["series"]]
    is_short = slot["format"] == "short"
    normalized: List[dict] = []

    for idx, raw in enumerate(scenes):
        if not isinstance(raw, dict):
            continue
        narration = str(raw.get("narration", "")).strip()
        if not narration:
            continue
        est_sec = max(3.5 if is_short else 8.0, len(narration.split()) / WORDS_PER_SEC + 1.2)
        dur = float(raw.get("duration") or est_sec)
        dur = round(max(dur, est_sec), 1)

        bg = str(raw.get("background", sd["backgrounds"][0]))
        if bg not in VALID_BACKGROUNDS:
            bg = sd["backgrounds"][idx % len(sd["backgrounds"])]
        lighting = str(raw.get("lighting", sd["lightings"][0]))
        if lighting not in VALID_LIGHTINGS:
            lighting = sd["lightings"][idx % len(sd["lightings"])]
        weather = str(raw.get("weather", "none"))
        if weather not in VALID_WEATHERS:
            weather = sd["weather"]
        camera = str(raw.get("camera", "zoom_in"))
        if camera not in VALID_CAMERAS:
            camera = "zoom_in"
        cstyle = str(raw.get("caption_style", "kinetic"))
        if cstyle not in VALID_CAPTION_STYLES:
            cstyle = "kinetic"

        sfx_raw = raw.get("sfx") or []
        sfx = [str(s) for s in sfx_raw if str(s) in VALID_SFX][:3]
        if not sfx:
            sfx = [sd["sfx_pool"][idx % len(sd["sfx_pool"])]]

        actors_out: List[dict] = []
        for a_idx, a in enumerate(raw.get("actors") or []):
            if not isinstance(a, dict):
                continue
            atype = str(a.get("type", "human"))
            if atype not in VALID_ACTOR_TYPES:
                atype = "human" if a_idx == 0 else sd["threat"]
            pose = str(a.get("pose", "flashlight" if atype == "human" else sd["threat_pose"]))
            if pose not in VALID_POSES:
                pose = "flashlight" if atype == "human" else sd["threat_pose"]
            item = str(a.get("item", "none"))
            if item not in VALID_ITEMS:
                item = sd["item"] if atype == "human" else "none"
            expr = str(a.get("expression", "scared" if atype == "human" else "blank"))
            if expr not in VALID_EXPRESSIONS:
                expr = "scared" if atype == "human" else "blank"
            x = max(0.08, min(0.92, float(a.get("x", 0.28 if a_idx == 0 else 0.76))))
            y = max(0.55, min(0.90, float(a.get("y", default_y))))
            actor_obj = {
                "id": str(a.get("id", "hero" if a_idx == 0 else f"threat_{a_idx}")),
                "type": atype,
                "x": round(x, 2),
                "y": round(y, 2),
                "scale": round(max(0.6, min(1.8, float(a.get("scale", 1.15 if a_idx == 0 else 1.25)))), 2),
                "facing": "left" if str(a.get("facing", "right")) == "left" else "right",
                "pose": pose,
                "item": item,
                "expression": expr,
            }
            if "move_to_x" in a and a["move_to_x"] is not None:
                actor_obj["move_to_x"] = round(max(0.08, min(0.92, float(a["move_to_x"]))), 2)
            actors_out.append(actor_obj)

        if not actors_out:
            actors_out.append(
                {
                    "id": "hero",
                    "type": "human",
                    "x": 0.30,
                    "y": default_y,
                    "scale": 1.15,
                    "facing": "right",
                    "pose": "flashlight",
                    "item": sd["item"],
                    "expression": "scared",
                    "move_to_x": 0.42,
                }
            )

        props_out = [p for p in (raw.get("props") or []) if isinstance(p, dict) and p.get("type")]
        normalized.append(
            {
                "id": f"sc_{idx + 1:02d}",
                "duration": dur,
                "hud": str(raw.get("hud") or slot["thumb_headline"]).upper()[:42],
                "chapter": str(raw.get("chapter") or ""),
                "background": bg,
                "lighting": lighting,
                "weather": weather,
                "camera": camera,
                "narration": narration,
                "caption_style": cstyle,
                "sfx": sfx,
                "actors": actors_out,
                "props": props_out,
            }
        )
    return normalized


def _get_gemini_api_key() -> Optional[str]:
    return os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")


def _try_gemini_scenes(slot: dict, config: dict, require_ai: bool = False) -> Optional[List[dict]]:
    api_key = _get_gemini_api_key()
    if not api_key:
        if require_ai:
            raise RuntimeError(
                "GEMINI_API_KEY is not set. Add GEMINI_API_KEY=your_key to f:\\Stickautomation\\.env "
                "or run `$env:GEMINI_API_KEY=\"YOUR_KEY\"` in PowerShell before using --use-ai."
            )
        return None
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        is_short = slot["format"] == "short"
        target_sec = int(slot.get("target_duration_sec", 45 if is_short else 360))
        if not is_short:
            target_sec = max(int(MIN_EPISODE_SEC) + 90, target_sec)
        n_scenes = 6 if is_short else 24
        min_words = 85 if is_short else max(600, int(target_sec * 1.9))
        chapter_block = ""
        if not is_short and slot.get("chapter_outline"):
            chapter_block = "Chapter Outline (follow in order, set `chapter` field on first scene of each chapter):\n" + "\n".join(
                f"  - {c}" for c in slot["chapter_outline"]
            ) + "\n"

        prompt = (
            f"You are writing a high-retention first-person Stickman Horror & Survival YouTube "
            f"{'Short (35-55s total)' if is_short else f'Long Episode (~{target_sec // 60} min total, MUST exceed 3.5 minutes / 210s of spoken narration)'}.\n"
            f"Series: {slot['series_name']}\nTitle: {slot['title']}\nOpening Hook: {slot['hook']}\nStory Arc: {slot['arc']}\n"
            f"{chapter_block}"
            f"Write a JSON array of exactly {n_scenes} distinct, suspenseful, NON-REPETITIVE scenes.\n"
            f"Total spoken narration across all scenes MUST be at least {min_words} words "
            f"({'~15-20 words/scene' if is_short else '~30-45 words/scene'}) so TTS lasts comfortably longer than "
            f"{'35 seconds' if is_short else '3.5 minutes (5-7 minutes ideal)'}.\n"
            "Start Scene 1 with the exact opening hook tone. End the final scene with a chilling cliffhanger + subtle subscribe/next-episode CTA.\n"
            "Each scene object MUST have keys:\n"
            "  id (sc_01..), duration (float seconds matching narration length), hud (short uppercase survival stamp),\n"
            "  chapter (chapter title on first scene of each chapter, else empty string),\n"
            "  background (one of: street,apartment,corridor,stairwell,mansion,attic,basement,beach,jungle,cliff,shelter,blackout),\n"
            "  lighting (one of: flashlight,flicker,moonlight,candle,storm,emergency,sunrise,pitch_black),\n"
            "  weather (one of: none,rain,ash,fog,spores,embers),\n"
            "  camera (one of: static,zoom_in,zoom_out,pan_left,pan_right,shake_soft,shake_hard),\n"
            "  narration (vivid, concrete, sensory first-person narration — NEVER repeat generic filler lines),\n"
            "  caption_style (one of: kinetic,typewriter,warning,whisper),\n"
            "  sfx (array of 1-2 from: heartbeat,thunder,footsteps,door_creak,zombie_groan,radio_static,scream_sting,riser,knock,glass_break,water_drip,wind_gust,match_strike,bang,siren),\n"
            "  actors (array of 1-2 objects with id, type [human|zombie|ghost|shadow], x [0.1-0.9], y ["
            f"{0.69 if is_short else 0.78}], scale, facing [left|right], pose [idle|walk|run|crouch|panic|flashlight|point|barricade|climb|fight|shamble|float|fall|knock], "
            "item [none|flashlight|axe|bat|candle|radio|bottle|backpack|spear|key], expression [calm|scared|shock|angry|blank|dead], optional move_to_x),\n"
            "  props (array of objects with type, x, optional y, optional label).\n"
            "Return ONLY a valid raw JSON array."
        )
        cfg = types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.85,
        )
        resp = client.models.generate_content(
            model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            contents=prompt,
            config=cfg,
        )
        raw = (resp.text or "").strip()
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE)
        parsed = json.loads(raw)
        if not isinstance(parsed, list) or len(parsed) < (4 if is_short else 12):
            raise ValueError(f"Unexpected scene count from Gemini: {len(parsed) if isinstance(parsed, list) else type(parsed)}")

        scenes = _normalize_scenes(parsed, slot, default_y=0.69 if is_short else 0.78)
        words, spoken_sec, total_dur = _estimate_narration_stats(scenes)
        if not is_short and spoken_sec < MIN_EPISODE_SEC:
            print(
                f"  [WARN] Gemini script for {slot['id']} is ~{spoken_sec:.0f}s spoken ({words} words), "
                f"below {MIN_EPISODE_SEC:.0f}s target — requesting continuation or keeping padded duration."
            )
            scale = max(1.0, MIN_EPISODE_SEC / max(total_dur, 1.0))
            if scale > 1.0:
                for sc in scenes:
                    sc["duration"] = round(sc["duration"] * scale, 1)
                words, spoken_sec, total_dur = _estimate_narration_stats(scenes)
        print(f"  [Gemini] {slot['id']}: {len(scenes)} scenes | {words} words | ~{spoken_sec:.0f}s spoken | {total_dur:.0f}s timeline")
        return scenes
    except Exception as exc:
        if require_ai:
            raise RuntimeError(f"Gemini generation failed for {slot['id']}: {exc}") from exc
        print(f"  Gemini fallback to offline template ({exc})")
    return None


def generate_for_slot(
    slot: dict,
    config: dict,
    use_ai: bool = False,
    overwrite: bool = False,
    allow_fallback: bool = False,
) -> Path:
    out_path = ROOT / slot["storyboard_path"]
    if out_path.exists() and not overwrite:
        return out_path

    scenes = _try_gemini_scenes(slot, config, require_ai=(use_ai and not allow_fallback)) if use_ai else None
    script_source = "gemini" if scenes else "offline_template"
    if not scenes:
        scenes = _build_offline_scenes(slot, config)

    scfg = config["series"][slot["series"]]
    description_lines = [
        slot["hook"],
        "",
        slot["arc"],
        "",
        f"Series: {slot['series_name']}",
        f"Subscribe to {config['channel']['name']} ({config['channel']['handle']}) for daily Stickman Horror & Survival stories!",
    ]
    if slot.get("chapter_outline"):
        description_lines.extend(["", "Chapters:"] + slot["chapter_outline"])
    description_lines.extend(["", " ".join(f"#{t.replace(' ', '')}" for t in slot.get("tags", []))])

    storyboard = {
        "id": slot["id"],
        "series": slot["series"],
        "format": slot["format"],
        "title": slot["title"],
        "hook": slot["hook"],
        "description": "\n".join(description_lines),
        "tags": slot.get("tags", []),
        "thumbnail": {
            "headline": slot.get("thumb_headline", "SURVIVE"),
            "subline": slot.get("thumb_subline", scfg["short_label"]),
            "scene_preset": SERIES_DEFAULTS[slot["series"]]["backgrounds"][0],
            "actor_pose": "flashlight",
            "threat": SERIES_DEFAULTS[slot["series"]]["threat"],
            "accent": scfg["accent"],
        },
        "voice": scfg["voice"],
        "script_source": script_source,
        "scenes": scenes,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(storyboard, indent=2, ensure_ascii=False), encoding="utf-8")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate storyboard JSONs from schedule slots.")
    parser.add_argument("--slot", type=str, help="Generate a single slot ID (e.g. S01, E01).")
    parser.add_argument("--format", choices=["all", "short", "episode"], default="all", help="Filter slots by format for batch runs.")
    parser.add_argument("--limit", type=int, default=0, help="Max slots to generate in a batch run (0 = no limit).")
    parser.add_argument("--all-missing", action="store_true", help="Generate storyboards for all planned slots missing a file.")
    parser.add_argument("--use-ai", action="store_true", help="Use Gemini API (requires GEMINI_API_KEY in env or .env).")
    parser.add_argument("--allow-fallback", action="store_true", help="Allow offline template fallback if Gemini fails.")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing storyboard JSON.")
    args = parser.parse_args()

    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    sched = json.loads(SCHEDULE_PATH.read_text(encoding="utf-8"))
    items = sched["items"]

    if args.slot:
        match = next((x for x in items if x["id"].upper() == args.slot.upper()), None)
        if not match:
            raise SystemExit(f"Slot {args.slot} not found in schedule.")
        path = generate_for_slot(
            match,
            config,
            use_ai=args.use_ai,
            overwrite=args.overwrite,
            allow_fallback=args.allow_fallback,
        )
        print(f"Generated storyboard: {path}")
        return

    if args.all_missing or args.format != "all":
        count = 0
        for item in items:
            if args.format != "all" and item["format"] != args.format:
                continue
            target = ROOT / item["storyboard_path"]
            if not target.exists() or args.overwrite:
                generate_for_slot(
                    item,
                    config,
                    use_ai=args.use_ai,
                    overwrite=args.overwrite,
                    allow_fallback=args.allow_fallback,
                )
                count += 1
                if args.limit > 0 and count >= args.limit:
                    break
        print(f"Generated {count} storyboard JSON files.")
        return

    parser.print_help()


if __name__ == "__main__":
    main()
