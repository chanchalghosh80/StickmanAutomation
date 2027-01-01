"""One-command batch runner for Stickman Survival Files YouTube automation.

Examples:
  python run_batch.py --slot S01                  # Render one scheduled Short
  python run_batch.py --pilot --preview           # Fast preview of all 4 pilot Shorts
  python run_batch.py --next 5 --format short     # Render next 5 planned Shorts
  python run_batch.py --generate-all              # Populate storyboards for all 60 slots
  python run_batch.py --dashboard                 # Rebuild dashboard/index.html
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))

from generate_story import generate_for_slot
from video_pipeline import render_storyboard

CONFIG_PATH = ROOT / "config.json"
SCHEDULE_PATH = ROOT / "schedule" / "calendar_2months.json"


def _load_schedule() -> dict:
    return json.loads(SCHEDULE_PATH.read_text(encoding="utf-8"))


def _load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def _rebuild_dashboard() -> None:
    subprocess.run([sys.executable, str(ROOT / "scripts" / "build_dashboard.py")], check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Batch orchestrator for Stickman Horror YouTube Automation.")
    parser.add_argument("--slot", type=str, help="Render a specific slot ID (e.g. S01, E01).")
    parser.add_argument("--pilot", action="store_true", help="Render the 4 pilot Shorts (1 per series).")
    parser.add_argument("--next", type=int, default=0, help="Render the next N planned items.")
    parser.add_argument("--format", choices=["all", "short", "episode"], default="all")
    parser.add_argument("--preview", action="store_true", help="Render half-res 12fps previews.")
    parser.add_argument("--offline-tts", action="store_true", help="Use offline Windows SAPI TTS.")
    parser.add_argument("--generate-all", action="store_true", help="Generate missing storyboards for all 60 slots.")
    parser.add_argument("--dashboard", action="store_true", help="Rebuild interactive HTML studio dashboard.")
    args = parser.parse_args()

    config = _load_config()
    sched = _load_schedule()
    items = sched["items"]

    if args.generate_all:
        count = 0
        for item in items:
            sp = ROOT / item["storyboard_path"]
            if not sp.exists():
                generate_for_slot(item, config)
                count += 1
        print(f"Generated {count} missing storyboard files.")
        _rebuild_dashboard()
        return

    targets = []
    if args.slot:
        match = next((x for x in items if x["id"].upper() == args.slot.upper()), None)
        if not match:
            raise SystemExit(f"Slot {args.slot} not found.")
        targets = [match]
    elif args.pilot:
        targets = [x for x in items if x["id"] in {"S01", "S02", "S03", "S04"}]
    elif args.next > 0:
        for item in items:
            if item["status"] != "planned":
                continue
            if args.format != "all" and item["format"] != args.format:
                continue
            targets.append(item)
            if len(targets) >= args.next:
                break

    for item in targets:
        sp = ROOT / item["storyboard_path"]
        if not sp.exists():
            generate_for_slot(item, config)
        render_storyboard(sp, preview=args.preview, offline_tts=args.offline_tts)

    if targets or args.dashboard:
        _rebuild_dashboard()

    if not targets and not args.dashboard and not args.generate_all:
        parser.print_help()


if __name__ == "__main__":
    main()
