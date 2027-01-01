"""Procedural Horror Audio Engine & TTS Narration Synthesizer.

Features:
- Generates moody horror ambience beds uniquely tuned per series (NumPy WAV)
- Synthesizes 15 procedural horror SFX cues (heartbeat, thunder, creak, groan, radio static, etc.)
- Narration TTS with resilient fallback chain: edge-tts -> Windows SAPI (offline) -> silent timed pad
- Mixes voice + ducked ambient bed + timed SFX cues into a mastered WAV ready for FFmpeg muxing
"""

from __future__ import annotations

import asyncio
import math
import subprocess
import wave
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np

SR = 44100


def _write_wav(path: Path, samples: np.ndarray, sr: int = SR) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(samples, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _db_to_gain(db: float) -> float:
    return 10.0 ** (db / 20.0)


def _moving_avg(x: np.ndarray, win: int) -> np.ndarray:
    if win <= 1:
        return x
    kernel = np.ones(win, dtype=np.float32) / float(win)
    return np.convolve(x, kernel, mode="same")


# ------------------------------------------------------------------
# Procedural SFX Library
# ------------------------------------------------------------------
def generate_sfx(name: str, sr: int = SR, seed: int = 1) -> np.ndarray:
    rng = np.random.default_rng(seed)

    if name == "heartbeat":
        dur = 1.15
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        lub = np.sin(2 * np.pi * 54 * t) * np.exp(-((t - 0.14) ** 2) / 0.0022)
        dub = 0.72 * np.sin(2 * np.pi * 46 * t) * np.exp(-((t - 0.36) ** 2) / 0.0028)
        return (lub + dub) * 0.9

    if name == "thunder":
        dur = 2.6
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        noise = rng.normal(0, 1, t.shape).astype(np.float32)
        rumble = _moving_avg(noise, 110) * 3.8
        crack = np.exp(-t * 14.0) * _moving_avg(noise, 6) * 0.9
        env = np.exp(-t * 1.15) * (1.0 + 0.35 * np.sin(2 * np.pi * 3.2 * t))
        return np.clip((rumble * env + crack) * 0.65, -1, 1)

    if name == "footsteps":
        dur = 1.8
        sig = np.zeros(int(sr * dur), dtype=np.float32)
        for st in (0.15, 0.62, 1.08, 1.52):
            i0 = int(st * sr)
            n = int(0.11 * sr)
            t = np.linspace(0, 0.11, n, endpoint=False)
            thud = (np.sin(2 * np.pi * 95 * t) * 0.6 + _moving_avg(rng.normal(0, 1, n), 18) * 1.2) * np.exp(-t * 28.0)
            sig[i0 : i0 + n] += thud * 0.65
        return sig

    if name == "door_creak":
        dur = 1.5
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        f = 220 + 95 * np.sin(2 * np.pi * 1.8 * t) + 18 * np.sin(2 * np.pi * 23 * t)
        phase = np.cumsum(2 * np.pi * f / sr)
        raw = np.sin(phase) * 0.5 + 0.3 * np.sin(2.03 * phase)
        env = np.sin(np.pi * t / dur) ** 0.7
        return raw * env * 0.48

    if name == "zombie_groan":
        dur = 1.7
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        f = 92 - 22 * (t / dur) + 6 * np.sin(2 * np.pi * 5.2 * t)
        phase = np.cumsum(2 * np.pi * f / sr)
        tone = np.tanh(2.4 * (np.sin(phase) + 0.6 * np.sin(1.98 * phase)))
        breath = _moving_avg(rng.normal(0, 1, t.shape).astype(np.float32), 26) * 1.8
        env = np.sin(np.pi * t / dur) ** 0.6
        return (tone * 0.42 + breath * 0.38) * env

    if name == "radio_static":
        dur = 1.4
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        noise = rng.normal(0, 1, t.shape).astype(np.float32)
        crackle = (rng.random(t.shape) > 0.996).astype(np.float32) * rng.uniform(-1, 1, t.shape) * 2.5
        beep = 0.25 * np.sin(2 * np.pi * 1020 * t) * ((t > 0.15) & (t < 0.28)).astype(np.float32)
        env = np.minimum(1.0, t / 0.08) * np.minimum(1.0, (dur - t) / 0.12)
        return (noise * 0.28 + crackle + beep) * env

    if name in {"scream_sting", "jumpscare"}:
        dur = 1.2
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        brass = (
            np.sin(2 * np.pi * 110 * t)
            + 0.8 * np.sin(2 * np.pi * 155 * t)
            + 0.7 * np.sin(2 * np.pi * 622 * t)
            + 0.6 * np.sin(2 * np.pi * 659 * t)
        )
        noise = _moving_avg(rng.normal(0, 1, t.shape).astype(np.float32), 4)
        env = np.exp(-t * 2.4) * np.minimum(1.0, t / 0.015)
        return np.tanh((brass * 0.32 + noise * 0.45) * 1.5) * env * 0.85

    if name == "riser":
        dur = 2.4
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        f = 75.0 * (4.8 ** (t / dur))
        phase = np.cumsum(2 * np.pi * f / sr)
        tone = np.sin(phase) * 0.55 + 0.35 * _moving_avg(rng.normal(0, 1, t.shape).astype(np.float32), 14)
        env = (t / dur) ** 1.8 * np.minimum(1.0, (dur - t) / 0.08)
        return tone * env * 0.65

    if name == "knock":
        dur = 1.1
        sig = np.zeros(int(sr * dur), dtype=np.float32)
        for st in (0.10, 0.38, 0.66):
            i0 = int(st * sr)
            n = int(0.08 * sr)
            t = np.linspace(0, 0.08, n, endpoint=False)
            hit = np.sin(2 * np.pi * 165 * t) * np.exp(-t * 48.0) + _moving_avg(rng.normal(0, 1, n), 12) * np.exp(-t * 55.0)
            sig[i0 : i0 + n] += hit * 0.78
        return sig

    if name == "glass_break":
        dur = 1.1
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        noise = rng.normal(0, 1, t.shape).astype(np.float32)
        hp = noise - _moving_avg(noise, 10)
        shimmer = sum(np.sin(2 * np.pi * fr * t) * np.exp(-t * rng.uniform(5, 11)) for fr in (2400, 3150, 4210, 5120)) * 0.12
        return (hp * np.exp(-t * 4.2) * 0.65 + shimmer) * 0.85

    if name == "water_drip":
        dur = 1.6
        sig = np.zeros(int(sr * dur), dtype=np.float32)
        for st in (0.2, 0.95):
            i0 = int(st * sr)
            n = int(0.14 * sr)
            t = np.linspace(0, 0.14, n, endpoint=False)
            f = 780 + 1350 * (t / 0.14)
            ph = np.cumsum(2 * np.pi * f / sr)
            sig[i0 : i0 + n] += np.sin(ph) * np.exp(-t * 32.0) * 0.55
        return sig

    if name == "wind_gust":
        dur = 2.8
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        noise = rng.normal(0, 1, t.shape).astype(np.float32)
        wind = _moving_avg(noise, 65) * 4.5
        env = np.sin(np.pi * t / dur) ** 1.3
        return np.clip(wind * env * 0.6, -1, 1)

    if name == "match_strike":
        dur = 0.7
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        noise = rng.normal(0, 1, t.shape).astype(np.float32)
        flare = _moving_avg(noise, 5) * np.exp(-t * 7.5) * 0.85
        return flare

    if name == "bang":
        dur = 1.2
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        boom = np.sin(2 * np.pi * 62 * t) * np.exp(-t * 6.0)
        crack = _moving_avg(rng.normal(0, 1, t.shape).astype(np.float32), 6) * np.exp(-t * 16.0)
        return np.clip((boom * 0.85 + crack * 0.75), -1, 1)

    if name == "siren":
        dur = 2.5
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        f = 540 + 180 * np.sin(2 * np.pi * 0.9 * t)
        ph = np.cumsum(2 * np.pi * f / sr)
        env = np.sin(np.pi * t / dur) ** 0.5
        return np.sin(ph) * env * 0.34

    return np.zeros(int(sr * 0.5), dtype=np.float32)


def generate_ambient_bed(total_dur: float, mood: str, sr: int = SR) -> np.ndarray:
    n = int(total_dur * sr)
    t = np.linspace(0, total_dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(101)

    base_freqs = {
        "tense_apocalypse": (43.65, 65.41, 46.25),
        "claustrophobic": (49.00, 73.42, 51.91),
        "gothic_horror": (38.89, 58.27, 41.20),
        "eerie_mystery": (46.25, 69.30, 55.00),
    }.get(mood, (43.65, 65.41, 46.25))

    f1, f2, f3 = base_freqs
    drone = (
        0.44 * np.sin(2 * np.pi * f1 * t)
        + 0.28 * np.sin(2 * np.pi * f2 * t + 0.3 * np.sin(2 * np.pi * 0.09 * t))
        + 0.20 * np.sin(2 * np.pi * f3 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.05 * t))
    )
    lfo = 0.72 + 0.28 * np.sin(2 * np.pi * 0.14 * t)
    wind = _moving_avg(rng.normal(0, 1, n).astype(np.float32), 140) * 2.2
    bed = (drone * lfo * 0.62 + wind * 0.28).astype(np.float32)
    # Fade in/out cleanly
    fade = min(n // 4, int(1.2 * sr))
    if fade > 0:
        bed[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
        bed[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    return np.clip(bed, -1, 1)


# ------------------------------------------------------------------
# TTS Narration with Graceful Fallbacks
# ------------------------------------------------------------------
def _decode_audio_to_mono(src: Path, sr: int = SR) -> np.ndarray:
    cmd = [
        "ffmpeg", "-y", "-i", str(src),
        "-f", "f32le", "-acodec", "pcm_f32le",
        "-ac", "1", "-ar", str(sr), "-",
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False)
    if res.returncode != 0 or not res.stdout:
        return np.zeros(0, dtype=np.float32)
    return np.frombuffer(res.stdout, dtype=np.float32).copy()


async def _edge_tts_to_file(text: str, out_mp3: Path, voice: str, rate: str, pitch: str) -> None:
    import edge_tts

    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
    await comm.save(str(out_mp3))


def _sapi_tts_to_wav(text: str, out_wav: Path) -> bool:
    import sys

    if sys.platform != "win32":
        return False
    safe_text = text.replace("'", "''").replace('"', " ")
    ps_script = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$s.Rate = -1; "
        f"$s.SetOutputToWaveFile('{str(out_wav)}'); "
        f"$s.Speak('{safe_text}'); "
        "$s.Dispose();"
    )
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_script],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
        timeout=25,
    )
    return res.returncode == 0 and out_wav.exists() and out_wav.stat().st_size > 100


def synthesize_narration(
    text: str,
    temp_dir: Path,
    stem: str,
    voice: str,
    rate: str = "-4%",
    pitch: str = "-4Hz",
    edge_timeout_sec: int = 18,
    prefer_offline: bool = False,
) -> Tuple[np.ndarray, str]:
    """Returns (audio_float32_mono, provider_used)."""
    if not text.strip():
        return np.zeros(0, dtype=np.float32), "none"

    temp_dir.mkdir(parents=True, exist_ok=True)
    if not prefer_offline:
        mp3_path = temp_dir / f"{stem}_edge.mp3"
        try:
            asyncio.run(
                asyncio.wait_for(
                    _edge_tts_to_file(text, mp3_path, voice, rate, pitch),
                    timeout=edge_timeout_sec,
                )
            )
            if mp3_path.exists() and mp3_path.stat().st_size > 200:
                audio = _decode_audio_to_mono(mp3_path, SR)
                if audio.size > 0:
                    return audio, "edge-tts"
        except Exception:
            pass

    # Offline fallback: Windows SAPI
    wav_path = temp_dir / f"{stem}_sapi.wav"
    try:
        if _sapi_tts_to_wav(text, wav_path):
            audio = _decode_audio_to_mono(wav_path, SR)
            if audio.size > 0:
                return audio, "sapi"
    except Exception:
        pass

    return np.zeros(0, dtype=np.float32), "silent"


def build_mixed_audio(
    scene_timings: List[dict],
    voice_clips: List[np.ndarray],
    mood: str,
    out_wav: Path,
    bgm_db: float = -18.0,
    sfx_db: float = -8.0,
    voice_db: float = 0.0,
) -> Path:
    """Mixes narration, ducked horror ambient bed, and scene SFX cues into out_wav."""
    total_dur = sum(float(st["duration"]) for st in scene_timings)
    n_total = max(1, int(math.ceil(total_dur * SR)))

    voice_track = np.zeros(n_total, dtype=np.float32)
    sfx_track = np.zeros(n_total, dtype=np.float32)
    voice_gain = _db_to_gain(voice_db)
    sfx_gain = _db_to_gain(sfx_db)
    bgm_gain = _db_to_gain(bgm_db)

    cursor = 0.0
    for idx, (st, vclip) in enumerate(zip(scene_timings, voice_clips)):
        start_sample = int(cursor * SR)
        # Place voice slightly after scene start (0.12s breathing room)
        if vclip.size > 0:
            v_start = min(n_total, start_sample + int(0.12 * SR))
            v_end = min(n_total, v_start + vclip.size)
            voice_track[v_start:v_end] += vclip[: v_end - v_start] * voice_gain

        # Place SFX cues evenly inside the scene
        sfx_list = st.get("sfx", [])
        if sfx_list:
            scene_dur = float(st["duration"])
            for s_i, sname in enumerate(sfx_list):
                cue = generate_sfx(sname, SR, seed=idx * 31 + s_i + 7)
                if cue.size == 0:
                    continue
                offset_sec = (s_i * 0.45 * scene_dur / max(1, len(sfx_list)))
                s_start = min(n_total, start_sample + int(offset_sec * SR))
                s_end = min(n_total, s_start + cue.size)
                sfx_track[s_start:s_end] += cue[: s_end - s_start] * sfx_gain

        cursor += float(st["duration"])

    bgm_track = generate_ambient_bed(total_dur + 0.1, mood, SR)[:n_total] * bgm_gain

    # Sidechain-like ducking: lower ambient slightly when voice is active
    env_voice = _moving_avg(np.abs(voice_track), int(0.18 * SR))
    duck = np.clip(1.0 - env_voice * 2.2, 0.42, 1.0)
    mix = voice_track + sfx_track + bgm_track * duck

    # Gentle peak normalization so audio hits YouTube sweet spot (~ -1 dBTP)
    peak = float(np.max(np.abs(mix))) if mix.size else 0.0
    if peak > 0.01:
        mix = mix * (0.90 / max(peak, 0.90))

    _write_wav(out_wav, mix, SR)
    return out_wav
