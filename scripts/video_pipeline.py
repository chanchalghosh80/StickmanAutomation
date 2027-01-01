"""End-to-end Stickman Horror & Survival video rendering pipeline.

Usage:
  python scripts/video_pipeline.py storyboards/shorts/S01_zombie.json
  python scripts/video_pipeline.py storyboards/shorts/S01_zombie.json --preview
  python scripts/video_pipeline.py storyboards/shorts/S01_zombie.json --offline-tts
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from audio_engine import SR, build_mixed_audio, synthesize_narration
from stickman_renderer import StickmanHorrorRenderer


def _load_config() -> dict:
    return json.loads((ROOT / "config.json").read_text(encoding="utf-8"))


def _update_schedule_status(slot_id: str, status: str, output_video: str, thumb_path: str) -> None:
    sched_path = ROOT / "schedule" / "calendar_2months.json"
    if not sched_path.exists():
        return
    data = json.loads(sched_path.read_text(encoding="utf-8"))
    changed = False
    for item in data.get("items", []):
        if item.get("id") == slot_id:
            item["status"] = status
            item["output_video"] = output_video
            item["thumbnail_path"] = thumb_path
            changed = True
            break
    if changed:
        sched_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def render_storyboard(
    storyboard_path: Path,
    preview: bool = False,
    offline_tts: bool = False,
    max_duration_sec: Optional[float] = None,
) -> Dict[str, str]:
    t0 = time.time()
    config = _load_config()
    sb = json.loads(storyboard_path.read_text(encoding="utf-8"))

    slot_id = sb["id"]
    fmt = sb.get("format", "short")
    series_key = sb.get("series", "zombie")
    scfg = config["series"].get(series_key, next(iter(config["series"].values())))
    rcfg = config["render"][fmt]

    scale = float(config["render"].get("preview_scale", 0.5)) if preview else 1.0
    w = int(rcfg["width"] * scale) // 2 * 2
    h = int(rcfg["height"] * scale) // 2 * 2
    fps = 12 if preview else int(rcfg["fps"])

    out_dir = ROOT / config["paths"]["output_dir"] / ("shorts" if fmt == "short" else "episodes")
    thumb_dir = ROOT / config["paths"]["output_dir"] / "thumbnails"
    out_dir.mkdir(parents=True, exist_ok=True)
    thumb_dir.mkdir(parents=True, exist_ok=True)

    stem = storyboard_path.stem + ("_preview" if preview else "")
    video_out = out_dir / f"{stem}.mp4"
    thumb_out = thumb_dir / f"{storyboard_path.stem}.png"
    meta_out = out_dir / f"{stem}.meta.json"

    scenes: List[dict] = list(sb.get("scenes", []))
    if not scenes:
        raise ValueError(f"No scenes found in {storyboard_path}")

    print(f"\n[{slot_id}] Rendering '{sb['title']}' ({fmt} {w}x{h} @ {fps}fps)")

    # 1. Synthesize narration per scene and lock final durations
    voice = sb.get("voice") or scfg.get("voice") or config["tts"]["default_voice"]
    rate = scfg.get("voice_rate", "-4%")
    pitch = scfg.get("voice_pitch", "-4Hz")
    edge_timeout = int(config["tts"].get("edge_timeout_sec", 18))

    temp_root = Path(tempfile.mkdtemp(prefix=f"stick_{slot_id}_"))
    try:
        voice_clips = []
        scene_timings = []
        providers_seen = set()
        total_so_far = 0.0

        for idx, sc in enumerate(scenes):
            base_dur = float(sc.get("duration", 4.5))
            vclip, provider = synthesize_narration(
                sc.get("narration", ""),
                temp_root,
                f"sc_{idx:02d}",
                voice=voice,
                rate=rate,
                pitch=pitch,
                edge_timeout_sec=edge_timeout,
                prefer_offline=offline_tts,
            )
            providers_seen.add(provider)
            voice_sec = (vclip.size / SR) + 0.35 if vclip.size > 0 else 0.0
            final_dur = max(base_dur, voice_sec)

            if max_duration_sec is not None and total_so_far + final_dur > max_duration_sec:
                if total_so_far >= max_duration_sec:
                    break
                final_dur = max(1.5, max_duration_sec - total_so_far)

            total_so_far += final_dur
            voice_clips.append(vclip)
            scene_timings.append(
                {
                    "scene": sc,
                    "duration": final_dur,
                    "sfx": sc.get("sfx", []),
                }
            )

        print(f"  Audio TTS: {', '.join(sorted(providers_seen))} | {len(scene_timings)} scenes | {total_so_far:.1f}s total")

        # 2. Mix narration + ducked ambient horror bed + SFX cues
        mixed_wav = temp_root / "master.wav"
        build_mixed_audio(
            scene_timings,
            voice_clips,
            mood=scfg.get("mood", "tense_apocalypse"),
            out_wav=mixed_wav,
            bgm_db=float(config["render"].get("bgm_volume_db", -18.0)),
            sfx_db=float(config["render"].get("sfx_volume_db", -8.0)),
            voice_db=float(config["render"].get("voice_volume_db", 0.0)),
        )

        # 3. Render frames directly into FFmpeg stdin (no intermediate PNG pile!)
        renderer = StickmanHorrorRenderer(config)
        ffmpeg_log_path = temp_root / "ffmpeg.log"
        ffmpeg_cmd = [
            "ffmpeg", "-y",
            "-loglevel", "warning",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-s", f"{w}x{h}",
            "-pix_fmt", "rgb24",
            "-r", str(fps),
            "-i", "-",
            "-i", str(mixed_wav),
            "-c:v", "libx264",
            "-preset", str(rcfg.get("preset", "veryfast")),
            "-crf", str(rcfg.get("crf", 22)),
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            "-movflags", "+faststart",
            str(video_out),
        ]

        ffmpeg_log_file = ffmpeg_log_path.open("wb")
        proc = subprocess.Popen(
            ffmpeg_cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=ffmpeg_log_file,
        )

        assert proc.stdin is not None
        frame_count = 0
        for s_idx, item in enumerate(scene_timings):
            sc = item["scene"]
            dur = float(item["duration"])
            n_frames = max(1, int(round(dur * fps)))
            for f_idx in range(n_frames):
                t_local = f_idx / float(fps)
                img = renderer.render_frame(
                    scene=sc,
                    series_key=series_key,
                    w=w,
                    h=h,
                    t=t_local,
                    duration=dur,
                    global_seed=(hash(slot_id) & 0xFFFF) + s_idx * 17,
                )
                proc.stdin.write(img.tobytes())
                frame_count += 1
            print(f"  Rendered scene {s_idx + 1}/{len(scene_timings)} ({dur:.1f}s, {n_frames}f)", flush=True)

        proc.stdin.close()
        ret = proc.wait()
        ffmpeg_log_file.close()
        if ret != 0:
            stderr_out = ffmpeg_log_path.read_text(encoding="utf-8", errors="ignore")
            raise RuntimeError(f"FFmpeg failed (code {ret}):\n{stderr_out[-1200:]}")

        # 4. Generate YouTube Thumbnail
        renderer.render_thumbnail(sb, thumb_out)

        # 5. Save upload-ready YouTube metadata JSON
        meta = {
            "id": slot_id,
            "series": series_key,
            "format": fmt,
            "title": sb["title"],
            "description": sb.get("description", ""),
            "tags": sb.get("tags", []),
            "category_id": config["channel"]["category_id"],
            "privacy_status": config["channel"]["privacy_status"],
            "video_path": str(video_out.relative_to(ROOT)).replace("\\", "/"),
            "thumbnail_path": str(thumb_out.relative_to(ROOT)).replace("\\", "/"),
            "duration_sec": round(total_so_far, 2),
            "resolution": f"{w}x{h}",
            "fps": fps,
            "tts_providers": sorted(providers_seen),
        }
        meta_out.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

        if not preview:
            _update_schedule_status(
                slot_id,
                "rendered",
                meta["video_path"],
                meta["thumbnail_path"],
            )

        elapsed = time.time() - t0
        size_mb = video_out.stat().st_size / (1024 * 1024)
        print(f"  DONE in {elapsed:.1f}s -> {video_out} ({size_mb:.2f} MB, {frame_count} frames)")
        print(f"  THUMB -> {thumb_out}")
        print(f"  META  -> {meta_out}")
        return {
            "video": str(video_out),
            "thumbnail": str(thumb_out),
            "metadata": str(meta_out),
            "duration_sec": f"{total_so_far:.2f}",
        }
    finally:
        shutil.rmtree(temp_root, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Render Stickman Horror storyboard JSON to MP4.")
    parser.add_argument("storyboard", type=Path, help="Path to storyboard JSON file.")
    parser.add_argument("--preview", action="store_true", help="Fast half-res 12fps preview render.")
    parser.add_argument("--offline-tts", action="store_true", help="Skip edge-tts and use offline Windows SAPI.")
    parser.add_argument("--max-sec", type=float, default=None, help="Optional max duration cap for quick smoke tests.")
    args = parser.parse_args()

    render_storyboard(
        storyboard_path=args.storyboard.resolve(),
        preview=args.preview,
        offline_tts=args.offline_tts,
        max_duration_sec=args.max_sec,
    )


if __name__ == "__main__":
    main()
