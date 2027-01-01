"""End-to-end auto-generator and YouTube auto-uploader for STICKMAN AFTER DARK.

For each target scheduled slot (e.g. today's Short + alternate-day Episode):
  1. Generate a bespoke script with Gemini (if not already Gemini-generated).
  2. Render the MP4 video, thumbnail PNG, and .meta.json (unless already rendered).
  3. Upload & schedule on YouTube via YouTube Data API v3 (or dry-run if client_secret.json is missing).
  4. Rebuild dashboard/index.html.

Examples:
  python scripts/auto_publish.py --today
  python scripts/auto_publish.py --today --preview
  python scripts/auto_publish.py --slot E01
  python scripts/auto_publish.py --days-ahead 2 --skip-render --upload-dry-run
  python scripts/auto_publish.py --date 2027-01-01 --upload-dry-run
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path
from typing import List

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from generate_story import generate_for_slot
from upload_youtube import CLIENT_SECRET, upload_slot
from video_pipeline import render_storyboard

CONFIG_PATH = ROOT / "config.json"
SCHEDULE_PATH = ROOT / "schedule" / "calendar_2months.json"


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _local_today(tz_name: str) -> dt.date:
    try:
        from zoneinfo import ZoneInfo

        return dt.datetime.now(ZoneInfo(tz_name)).date()
    except Exception:
        return dt.date.today()


def _select_slots(
    items: List[dict],
    slot_id: str | None,
    date_str: str | None,
    today: bool,
    days_ahead: int,
    tz_name: str,
    include_uploaded: bool = False,
) -> List[dict]:
    if slot_id:
        match = next((x for x in items if x["id"].upper() == slot_id.upper()), None)
        if not match:
            raise SystemExit(f"Slot {slot_id} not found in schedule.")
        return [match]

    if date_str:
        target_dates = {date_str}
    elif today or days_ahead > 0:
        start = _local_today(tz_name)
        span = max(1, days_ahead + 1) if days_ahead > 0 else 1
        target_dates = {(start + dt.timedelta(days=i)).isoformat() for i in range(span)}
    else:
        return []

    selected = []
    for item in items:
        if item["date"] not in target_dates:
            continue
        if not include_uploaded and item.get("status") in {"uploaded", "scheduled"}:
            continue
        selected.append(item)
    return selected


HANDCRAFTED_SLOTS = {"S01", "S02", "S03", "S04"}


def _needs_gemini_script(slot_id: str, storyboard_path: Path, force_script: bool) -> bool:
    if force_script:
        return True
    if not storyboard_path.exists():
        return True
    if slot_id.upper() in HANDCRAFTED_SLOTS:
        return False
    try:
        sb = _load_json(storyboard_path)
        return sb.get("script_source") not in {"gemini", "handcrafted"}
    except Exception:
        return True


def _rebuild_dashboard() -> None:
    subprocess.run([sys.executable, str(ROOT / "scripts" / "build_dashboard.py")], check=True)


def run_auto_publish(
    slots: List[dict],
    config: dict,
    *,
    use_ai: bool = True,
    allow_fallback: bool = True,
    force_script: bool = False,
    skip_render: bool = False,
    rerender: bool = False,
    preview: bool = False,
    offline_tts: bool = False,
    skip_upload: bool = False,
    upload_dry_run: bool = False,
    schedule_publish: bool = True,
) -> dict:
    summary = {"processed": [], "uploaded": [], "dry_run": [], "errors": []}

    for slot in slots:
        sid = slot["id"]
        sp = ROOT / slot["storyboard_path"]
        vp = ROOT / slot["output_video"]
        print(f"\n=== [{sid}] {slot['date']} {slot['upload_time']} | {slot['format'].upper()} | {slot['title']} ===")
        try:
            # 1. Script generation (Gemini)
            if _needs_gemini_script(sid, sp, force_script):
                if use_ai:
                    print(f"  [1/3] Generating Gemini script for {sid}...")
                    generate_for_slot(
                        slot,
                        config,
                        use_ai=True,
                        overwrite=True,
                        allow_fallback=allow_fallback,
                    )
                else:
                    print(f"  [1/3] Generating offline storyboard for {sid}...")
                    generate_for_slot(slot, config, use_ai=False, overwrite=force_script)
            else:
                print(f"  [1/3] Gemini script already ready: {sp.name}")

            # 2. Video rendering
            if skip_render:
                print("  [2/3] Skipping render (--skip-render).")
            elif vp.exists() and not rerender and not preview:
                print(f"  [2/3] Video already rendered: {vp.name}")
            else:
                print(f"  [2/3] Rendering video ({'preview' if preview else 'full'})...")
                render_storyboard(sp, preview=preview, offline_tts=offline_tts)

            # 3. YouTube upload / scheduling
            if skip_upload:
                print("  [3/3] Skipping YouTube upload (--skip-upload).")
            elif preview:
                print("  [3/3] Skipping upload because --preview draft was requested.")
            else:
                effective_dry_run = upload_dry_run
                if not effective_dry_run and not CLIENT_SECRET.exists():
                    print(
                        f"  [WARN] {CLIENT_SECRET} not found — running YouTube upload in DRY-RUN mode. "
                        "Save OAuth Desktop credentials as client_secret.json to enable live auto-upload."
                    )
                    effective_dry_run = True

                print(f"  [3/3] YouTube {'DRY-RUN' if effective_dry_run else 'LIVE UPLOAD'}...")
                vid_id = upload_slot(
                    sid,
                    dry_run=effective_dry_run,
                    schedule_publish=schedule_publish,
                    allow_missing_video=(effective_dry_run and skip_render),
                )
                if effective_dry_run:
                    summary["dry_run"].append(sid)
                elif vid_id:
                    summary["uploaded"].append({"id": sid, "youtube_id": vid_id})

            summary["processed"].append(sid)
        except Exception as exc:
            print(f"  [ERROR] {sid} failed: {exc}")
            summary["errors"].append({"id": sid, "error": str(exc)})

    if summary["processed"] and not skip_render:
        _rebuild_dashboard()

    print("\n=== AUTO-PUBLISH SUMMARY ===")
    print(json.dumps(summary, indent=2))
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Auto-generate scripts, render videos, and auto-upload to YouTube.")
    parser.add_argument("--slot", type=str, help="Process one specific slot ID (e.g. E01, S01).")
    parser.add_argument("--date", type=str, help="Process all slots for YYYY-MM-DD.")
    parser.add_argument("--today", action="store_true", help="Process all slots scheduled for today.")
    parser.add_argument("--days-ahead", type=int, default=0, help="Include N upcoming days starting today.")
    parser.add_argument("--include-uploaded", action="store_true", help="Include already uploaded/scheduled slots.")
    parser.add_argument("--no-ai", action="store_true", help="Skip Gemini and use offline storyboard templates.")
    parser.add_argument("--strict-ai", action="store_true", help="Fail instead of falling back if Gemini errors.")
    parser.add_argument("--force-script", action="store_true", help="Regenerate script even if already marked Gemini.")
    parser.add_argument("--skip-render", action="store_true", help="Skip FFmpeg rendering step.")
    parser.add_argument("--rerender", action="store_true", help="Re-render even if MP4 already exists.")
    parser.add_argument("--preview", action="store_true", help="Render fast half-res preview (skips YouTube upload).")
    parser.add_argument("--offline-tts", action="store_true", help="Force Windows SAPI offline TTS.")
    parser.add_argument("--skip-upload", action="store_true", help="Generate/render only; skip YouTube upload.")
    parser.add_argument("--upload-dry-run", action="store_true", help="Print YouTube API payload without uploading.")
    parser.add_argument("--no-schedule", action="store_true", help="Upload without setting publishAt timestamp.")
    args = parser.parse_args()

    config = _load_json(CONFIG_PATH)
    sched = _load_json(SCHEDULE_PATH)
    tz_name = config["channel"].get("default_upload_timezone", "Asia/Kolkata")

    slots = _select_slots(
        sched["items"],
        slot_id=args.slot,
        date_str=args.date,
        today=args.today,
        days_ahead=args.days_ahead,
        tz_name=tz_name,
        include_uploaded=args.include_uploaded,
    )
    if not slots:
        print("No matching slots found. Pass --today, --date YYYY-MM-DD, --days-ahead N, or --slot ID.")
        return

    summary = run_auto_publish(
        slots,
        config,
        use_ai=not args.no_ai,
        allow_fallback=not args.strict_ai,
        force_script=args.force_script,
        skip_render=args.skip_render,
        rerender=args.rerender,
        preview=args.preview,
        offline_tts=args.offline_tts,
        skip_upload=args.skip_upload,
        upload_dry_run=args.upload_dry_run,
        schedule_publish=not args.no_schedule,
    )
    if summary["errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
