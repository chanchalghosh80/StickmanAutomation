"""Optional YouTube Data API v3 uploader for Stickman Horror & Survival videos.

Setup:
  1. Enable YouTube Data API v3 in Google Cloud Console.
  2. Download OAuth Desktop credentials to f:\\Stickautomation\\client_secret.json.
  3. First run opens browser login and saves token.json locally:
       python scripts/upload_youtube.py --auth-only

Usage:
  python scripts/upload_youtube.py --slot S01 --dry-run
  python scripts/upload_youtube.py --slot S01 --schedule
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"
SCHEDULE_PATH = ROOT / "schedule" / "calendar_2months.json"
CLIENT_SECRET = ROOT / "client_secret.json"
CLIENT_SECRET_PLURAL = ROOT / "client_secrets.json"
TOKEN_FILE = ROOT / "token.json"
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]


def _resolve_client_secret() -> Optional[Path]:
    if CLIENT_SECRET.exists():
        return CLIENT_SECRET
    if CLIENT_SECRET_PLURAL.exists():
        return CLIENT_SECRET_PLURAL
    return None


def _iso_publish_at(date_str: str, time_str: str, tz_name: str) -> Optional[str]:
    """Convert local date/time in tz_name to YouTube RFC 3339 UTC timestamp.

    Returns None if the target time is already in the past (or within 5 minutes),
    since YouTube Data API v3 rejects past publishAt timestamps.
    """
    try:
        from zoneinfo import ZoneInfo

        tz = ZoneInfo(tz_name)
        local_dt = dt.datetime.fromisoformat(f"{date_str}T{time_str}:00").replace(tzinfo=tz)
        utc_dt = local_dt.astimezone(dt.timezone.utc)
    except Exception:
        offset = dt.timedelta(hours=5, minutes=30) if tz_name == "Asia/Kolkata" else dt.timedelta(0)
        local_dt = dt.datetime.fromisoformat(f"{date_str}T{time_str}:00")
        utc_dt = (local_dt - offset).replace(tzinfo=dt.timezone.utc)

    now_utc = dt.datetime.now(dt.timezone.utc)
    if utc_dt <= now_utc + dt.timedelta(minutes=5):
        return None
    return utc_dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def has_youtube_credentials() -> bool:
    """True when local OAuth files or GitHub Actions secret env vars are configured."""
    return (
        TOKEN_FILE.exists()
        or _resolve_client_secret() is not None
        or bool(os.getenv("YOUTUBE_TOKEN_JSON", "").strip())
        or bool(os.getenv("YOUTUBE_CLIENT_SECRET_JSON", "").strip())
    )


def _get_service():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    creds: Optional[Credentials] = None
    env_token = os.getenv("YOUTUBE_TOKEN_JSON", "").strip()
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    elif env_token:
        creds = Credentials.from_authorized_user_info(json.loads(env_token), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if os.getenv("CI") or os.getenv("GITHUB_ACTIONS"):
                raise RuntimeError(
                    "Headless CI cannot open a browser for OAuth. Run `python scripts/upload_youtube.py --auth-only` "
                    "locally once, then save the contents of token.json as the YOUTUBE_TOKEN_JSON GitHub Secret."
                )
            env_secret = os.getenv("YOUTUBE_CLIENT_SECRET_JSON", "").strip()
            secret_file = _resolve_client_secret()
            if secret_file is not None:
                flow = InstalledAppFlow.from_client_secrets_file(str(secret_file), SCOPES)
            elif env_secret:
                flow = InstalledAppFlow.from_client_config(json.loads(env_secret), SCOPES)
            else:
                raise FileNotFoundError(
                    f"Missing {CLIENT_SECRET} (or {CLIENT_SECRET_PLURAL}). Download OAuth Desktop credentials from Google Cloud Console."
                )
            creds = flow.run_local_server(port=0)
        if not (os.getenv("CI") or os.getenv("GITHUB_ACTIONS")):
            TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds)


def _get_or_create_playlist(yt, series_key: str, config: dict) -> Optional[str]:
    scfg = config.get("series", {}).get(series_key, {})
    explicit_id = str(scfg.get("playlist_id", "")).strip()
    if explicit_id:
        return explicit_id

    playlist_name = str(scfg.get("playlist_name") or scfg.get("name") or "").strip()
    if not playlist_name:
        return None

    page_token = None
    while True:
        resp = yt.playlists().list(
            part="snippet",
            mine=True,
            maxResults=50,
            pageToken=page_token,
        ).execute()
        for item in resp.get("items", []):
            if item.get("snippet", {}).get("title", "").strip().lower() == playlist_name.lower():
                return item["id"]
        page_token = resp.get("nextPageToken")
        if not page_token:
            break

    created = yt.playlists().insert(
        part="snippet,status",
        body={
            "snippet": {
                "title": playlist_name,
                "description": f"{config.get('channel', {}).get('name', 'Stickman Survival Files')} — {playlist_name}",
                "defaultLanguage": config.get("channel", {}).get("default_language", "en"),
            },
            "status": {"privacyStatus": "public"},
        },
    ).execute()
    print(f"Created playlist '{playlist_name}' -> {created['id']}")
    return created["id"]


def _add_video_to_playlist(yt, video_id: str, playlist_id: str) -> None:
    yt.playlistItems().insert(
        part="snippet",
        body={
            "snippet": {
                "playlistId": playlist_id,
                "resourceId": {"kind": "youtube#video", "videoId": video_id},
            }
        },
    ).execute()


def build_payload(slot: dict, config: dict, schedule_publish: bool = False) -> tuple[dict, Path, Path]:
    video_path = ROOT / slot["output_video"]
    meta_path = video_path.with_suffix(".meta.json")
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    thumb_rel = meta.get("thumbnail_path") or slot.get("thumbnail_path") or f"output/thumbnails/{Path(slot['storyboard_path']).stem}.png"
    thumb_path = ROOT / thumb_rel
    ch_cfg = config["channel"]

    status_body = {
        "privacyStatus": ch_cfg.get("privacy_status", "private"),
        "selfDeclaredMadeForKids": bool(ch_cfg.get("self_declared_made_for_kids", False)),
        "containsSyntheticMedia": bool(ch_cfg.get("contains_synthetic_media", True)),
    }
    if schedule_publish:
        tz_name = ch_cfg.get("default_upload_timezone", "Asia/Kolkata")
        publish_at = _iso_publish_at(slot["date"], slot["upload_time"], tz_name)
        if publish_at:
            status_body["privacyStatus"] = "private"
            status_body["publishAt"] = publish_at
        else:
            print(
                f"  [WARN] Scheduled time {slot['date']} {slot['upload_time']} ({tz_name}) is in the past "
                f"or <5m away; uploading with privacyStatus='{status_body['privacyStatus']}' without publishAt."
            )

    default_lang = ch_cfg.get("default_language", "en")
    audio_lang = ch_cfg.get("default_audio_language", default_lang)

    body = {
        "snippet": {
            "title": meta.get("title", slot["title"])[:100],
            "description": meta.get("description", slot["hook"]),
            "tags": meta.get("tags", slot.get("tags", [])),
            "categoryId": ch_cfg.get("category_id", "24"),
            "defaultLanguage": default_lang,
            "defaultAudioLanguage": audio_lang,
        },
        "status": status_body,
    }
    return body, video_path, thumb_path


def upload_slot(
    slot_id: str,
    dry_run: bool = True,
    schedule_publish: bool = False,
    allow_missing_video: bool = False,
) -> Optional[str]:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    sched = json.loads(SCHEDULE_PATH.read_text(encoding="utf-8"))
    slot = next((x for x in sched["items"] if x["id"].upper() == slot_id.upper()), None)
    if not slot:
        raise SystemExit(f"Slot {slot_id} not found.")

    body, video_path, thumb_path = build_payload(slot, config, schedule_publish=schedule_publish)
    if not video_path.exists() and not (dry_run and allow_missing_video):
        raise SystemExit(f"Video not rendered yet: {video_path}")

    if dry_run:
        size_label = f"{video_path.stat().st_size / (1024*1024):.2f} MB" if video_path.exists() else "NOT RENDERED YET"
        scfg = config.get("series", {}).get(slot["series"], {})
        pl_label = scfg.get("playlist_id") or scfg.get("playlist_name") or scfg.get("name", "NONE")
        print("=== DRY RUN: YouTube Upload Payload ===")
        print(f"Slot       : {slot['id']} ({slot['format']} | {slot['date']} {slot['upload_time']})")
        print(f"Video File : {video_path} ({size_label})")
        print(f"Thumbnail  : {thumb_path if thumb_path.exists() else 'MISSING'}")
        print(f"Playlist   : {pl_label}")
        print(json.dumps(body, indent=2))
        return None

    from googleapiclient.http import MediaFileUpload

    yt = _get_service()
    media = MediaFileUpload(str(video_path), chunksize=-1, resumable=True)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = req.execute()
    vid_id = resp["id"]
    print(f"Uploaded video ID: {vid_id} -> https://youtu.be/{vid_id}")

    # Persist status immediately so a thumbnail permission error never loses the uploaded ID.
    has_publish_at = "publishAt" in body["status"]
    slot["status"] = "scheduled" if has_publish_at else "uploaded"
    slot["youtube_id"] = vid_id
    slot["youtube_url"] = f"https://youtu.be/{vid_id}"
    slot["uploaded_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
    SCHEDULE_PATH.write_text(json.dumps(sched, indent=2, ensure_ascii=False), encoding="utf-8")

    if thumb_path.exists() and slot["format"] == "episode":
        try:
            yt.thumbnails().set(videoId=vid_id, media_body=MediaFileUpload(str(thumb_path))).execute()
            print("Uploaded custom thumbnail.")
        except Exception as exc:
            print(f"  [WARN] Video uploaded ({vid_id}), but thumbnail upload failed: {exc}")

    # Assign video to its series playlist (requires youtube.force-ssl scope in token.json)
    try:
        pl_id = _get_or_create_playlist(yt, slot["series"], config)
        if pl_id:
            _add_video_to_playlist(yt, vid_id, pl_id)
            slot["playlist_id"] = pl_id
            SCHEDULE_PATH.write_text(json.dumps(sched, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"Added video {vid_id} to playlist {pl_id}.")
    except Exception as exc:
        print(
            f"  [WARN] Video uploaded ({vid_id}), but playlist assignment failed: {exc}\n"
            "         Re-run `python scripts/upload_youtube.py --auth-only` once (and update YOUTUBE_TOKEN_JSON secret) "
            "to grant playlist permission (youtube.force-ssl)."
        )

    return vid_id


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload rendered Stickman Horror videos to YouTube.")
    parser.add_argument("--slot", help="Schedule slot ID (e.g. S01, E01).")
    parser.add_argument("--auth-only", action="store_true", help="Run OAuth browser login and save token.json.")
    parser.add_argument("--dry-run", action="store_true", help="Print payload without uploading.")
    parser.add_argument("--schedule", action="store_true", help="Schedule publishAt using calendar date/time.")
    args = parser.parse_args()

    if args.auth_only:
        _get_service()
        print(f"YouTube OAuth complete. Token saved to {TOKEN_FILE}")
        return

    if not args.slot:
        parser.error("--slot is required unless --auth-only is specified.")

    upload_slot(args.slot, dry_run=args.dry_run, schedule_publish=args.schedule)


if __name__ == "__main__":
    main()
