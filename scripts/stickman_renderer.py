"""Procedural cinematic Stickman Horror & Survival frame and thumbnail renderer.

Uses Pillow + NumPy only. Produces atmospheric, high-contrast horror visuals:
- 12 procedural backgrounds with parallax/perspective depth
- Articulated stickman skeletal rigs (human, zombie, ghost, shadow)
- 14 poses, 6 facial expressions, 9 held items
- Volumetric flashlight cones, flickering bulbs, candle halos, lightning flashes
- Drifting fog, rain, embers, ash, and glowing spores
- Camera moves (zoom, pan, shake), survival HUD badge, chapter cards, kinetic captions
- YouTube-ready thumbnail generator
"""

from __future__ import annotations

import math
import os
import random
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_DIRS = [
    Path("C:/Windows/Fonts"),
    Path("/usr/share/fonts/truetype/dejavu"),
    Path("/usr/share/fonts/truetype/liberation"),
    Path("/usr/share/fonts/truetype/freefont"),
]


def _hex_to_rgb(color: str) -> Tuple[int, int, int]:
    c = color.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


@lru_cache(maxsize=64)
def _load_font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    candidates = {
        "display": ["impact.ttf", "bahnschrift.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"],
        "bold": ["bahnschrift.ttf", "segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"],
        "mono": ["consolab.ttf", "courbd.ttf", "arialbd.ttf", "DejaVuSansMono-Bold.ttf", "LiberationMono-Bold.ttf"],
        "serif": ["georgiab.ttf", "georgia.ttf", "arialbd.ttf", "DejaVuSerif-Bold.ttf", "LiberationSerif-Bold.ttf"],
    }.get(kind, ["arialbd.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"])

    for fdir in FONT_DIRS:
        if not fdir.exists():
            continue
        for name in candidates:
            fp = fdir / name
            if fp.exists():
                try:
                    return ImageFont.truetype(str(fp), max(10, int(size)))
                except OSError:
                    pass
    return ImageFont.load_default()


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _make_gradient(w: int, h: int, top: Tuple[int, int, int], bottom: Tuple[int, int, int]) -> Image.Image:
    t = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    for c in range(3):
        arr[:, :, c] = np.clip(top[c] * (1.0 - t) + bottom[c] * t, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB")


@lru_cache(maxsize=16)
def _vignette_mask(w: int, h: int, strength: float = 0.72) -> Image.Image:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - w * 0.5) / (w * 0.52)
    ny = (yy - h * 0.48) / (h * 0.54)
    dist = np.sqrt(nx * nx + ny * ny)
    alpha = np.clip((dist - 0.52) / 0.85, 0.0, 1.0) ** 1.7 * (strength * 255.0)
    return Image.fromarray(alpha.astype(np.uint8), mode="L")


ROOT = Path(__file__).resolve().parent.parent


@lru_cache(maxsize=16)
def _load_circular_logo(logo_path_str: str, size: int) -> Optional[Image.Image]:
    fp = Path(logo_path_str)
    if not fp.exists():
        return None
    try:
        src = Image.open(fp).convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
        out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        out.paste(src, (0, 0), mask)
        return out
    except Exception:
        return None


class StickmanHorrorRenderer:
    """Renders individual video frames and thumbnails from storyboard JSON dicts."""

    def __init__(self, config: dict):
        self.config = config
        self.series_cfg = config["series"]
        self.channel_cfg = config.get("channel", {})
        rel_logo = self.channel_cfg.get("logo_path", "assets/branding/logo.jpg")
        logo_p = Path(rel_logo)
        self.logo_path = logo_p if logo_p.is_absolute() else (ROOT / logo_p)

    # ------------------------------------------------------------------
    # Background synthesis
    # ------------------------------------------------------------------
    def _draw_background(
        self,
        draw: ImageDraw.ImageDraw,
        img: Image.Image,
        bg: str,
        w: int,
        h: int,
        ground_y: int,
        accent: Tuple[int, int, int],
        t: float,
        seed: int,
    ) -> None:
        rng = random.Random(seed)
        horizon = int(ground_y * 0.94)

        # Distant moon for exterior scenes
        if bg in {"street", "mansion", "beach", "jungle", "cliff", "shelter"}:
            mx = int(w * 0.74)
            my = int(h * (0.20 if h > w else 0.24))
            mr = int(min(w, h) * 0.075)
            halo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            hd = ImageDraw.Draw(halo)
            for k in range(4, 0, -1):
                rad = mr + k * int(mr * 0.65)
                alpha = int(18 / k)
                hd.ellipse((mx - rad, my - rad, mx + rad, my + rad), fill=(215, 228, 240, alpha))
            hd.ellipse((mx - mr, my - mr, mx + mr, my + mr), fill=(230, 236, 232, 215))
            img.paste(Image.alpha_composite(img.convert("RGBA"), halo).convert("RGB"))
            draw = ImageDraw.Draw(img)

        if bg == "street":
            # City skyline silhouettes
            bx = -int(w * 0.03)
            while bx < w + 40:
                bw = rng.randint(int(w * 0.09), int(w * 0.19))
                bh = rng.randint(int(h * 0.24), int(h * 0.56))
                top_y = ground_y - bh
                draw.rectangle((bx, top_y, bx + bw, ground_y), fill=(12, 16, 15))
                # Sparse dimly lit windows
                win_w = max(4, bw // 7)
                win_h = max(6, int(win_w * 1.4))
                for wy in range(top_y + 18, ground_y - 30, win_h * 2 + 8):
                    for wx in range(bx + 10, bx + bw - win_w - 6, win_w * 2):
                        if rng.random() < 0.16:
                            col = (210, 185, 110) if rng.random() < 0.65 else (accent[0] // 2, accent[1] // 2, accent[2] // 2)
                            draw.rectangle((wx, wy, wx + win_w, wy + win_h), fill=col)
                bx += bw - 6
            # Road & perspective dashes
            draw.rectangle((0, ground_y - 8, w, h), fill=(14, 17, 16))
            draw.line((0, ground_y, w, ground_y), fill=(48, 56, 52), width=3)
            for i in range(8):
                dx = int((i * w * 0.18 + t * 0) % (w + 120)) - 60
                draw.rectangle((dx, ground_y + int(h * 0.055), dx + int(w * 0.08), ground_y + int(h * 0.068)), fill=(70, 74, 58))
            # Streetlight silhouette
            lx = int(w * 0.22)
            draw.rectangle((lx, ground_y - int(h * 0.44), lx + 7, ground_y), fill=(22, 26, 25))
            draw.line((lx + 3, ground_y - int(h * 0.44), lx + int(w * 0.09), ground_y - int(h * 0.41)), fill=(22, 26, 25), width=6)

        elif bg in {"corridor", "stairwell"}:
            # One-point perspective horror hallway (boosted contrast for mobile visibility)
            vp_x, vp_y = w // 2, int(h * (0.44 if h > w else 0.46))
            bw, bh = int(w * 0.28), int(h * 0.27)
            back = (vp_x - bw // 2, vp_y - bh // 2, vp_x + bw // 2, vp_y + bh // 2)
            draw.polygon([(0, 0), (w, 0), (back[2], back[1]), (back[0], back[1])], fill=(26, 28, 38))
            draw.polygon([(0, h), (w, h), (back[2], back[3]), (back[0], back[3])], fill=(34, 34, 44))
            draw.polygon([(0, 0), (back[0], back[1]), (back[0], back[3]), (0, h)], fill=(30, 31, 42))
            draw.polygon([(w, 0), (back[2], back[1]), (back[2], back[3]), (w, h)], fill=(28, 29, 40))
            draw.rectangle(back, fill=(9, 10, 15), outline=(68, 72, 90), width=3)
            # Perspective floor tiles & door frames
            for frac in (0.18, 0.36, 0.58, 0.80):
                lx1 = int(_lerp(0, back[0], frac))
                lx2 = int(_lerp(0, back[0], min(0.95, frac + 0.12)))
                ly_top1 = int(_lerp(h * 0.20, back[1] + 10, frac))
                ly_bot1 = int(_lerp(h * 0.90, back[3], frac))
                ly_top2 = int(_lerp(h * 0.20, back[1] + 10, min(0.95, frac + 0.12)))
                ly_bot2 = int(_lerp(h * 0.90, back[3], min(0.95, frac + 0.12)))
                draw.polygon([(lx1, ly_top1), (lx2, ly_top2), (lx2, ly_bot2), (lx1, ly_bot1)], fill=(15, 16, 23), outline=(64, 68, 84))
                rx1 = w - lx1
                rx2 = w - lx2
                draw.polygon([(rx1, ly_top1), (rx2, ly_top2), (rx2, ly_bot2), (rx1, ly_bot1)], fill=(15, 16, 23), outline=(64, 68, 84))
            if bg == "stairwell":
                # Diagonal staircase bars
                for i in range(7):
                    sy = int(ground_y - i * (h * 0.055))
                    sx = int(w * 0.10 + i * (w * 0.06))
                    draw.rectangle((sx, sy, w - sx, sy + 8), fill=(36, 38, 48))
                # Glowing red EXIT sign at vanishing point
                ex_w, ex_h = int(w * 0.09), int(h * 0.032)
                draw.rectangle((vp_x - ex_w // 2, back[1] - ex_h - 8, vp_x + ex_w // 2, back[1] - 8), fill=(195, 32, 32))
                f_ex = _load_font("mono", max(12, ex_h - 6))
                draw.text((vp_x, back[1] - ex_h // 2 - 8), "EXIT", fill=(255, 225, 225), font=f_ex, anchor="mm")
            # Floor line
            draw.line((0, ground_y, w, ground_y), fill=(38, 40, 48), width=2)

        elif bg in {"apartment", "basement", "attic"}:
            # Back wall paneling
            wall_col = {"apartment": (24, 24, 32), "basement": (19, 20, 24), "attic": (24, 18, 22)}[bg]
            draw.rectangle((0, 0, w, ground_y), fill=wall_col)
            draw.rectangle((0, ground_y, w, h), fill=(12, 12, 16))
            draw.line((0, ground_y, w, ground_y), fill=(52, 48, 56), width=4)
            # Cracks / bricks / beams
            if bg == "basement":
                brick_h = max(14, h // 32)
                brick_w = brick_h * 2 + 8
                for row_i, by in enumerate(range(0, ground_y, brick_h)):
                    off = (brick_w // 2) if row_i % 2 else 0
                    draw.line((0, by, w, by), fill=(13, 14, 18), width=2)
                    for bx in range(-off, w, brick_w):
                        draw.line((bx, by, bx, by + brick_h), fill=(13, 14, 18), width=2)
                # Overhead pipe
                draw.rectangle((0, int(h * 0.14), w, int(h * 0.165)), fill=(44, 48, 54))
            elif bg == "attic":
                # Sloped ceiling rafters
                draw.polygon([(0, 0), (w // 2, 0), (0, int(h * 0.42))], fill=(12, 9, 12))
                draw.polygon([(w, 0), (w // 2, 0), (w, int(h * 0.42))], fill=(12, 9, 12))
                for i in range(6):
                    rx = int(w * (0.1 + i * 0.16))
                    draw.line((rx, 0, w // 2, int(h * 0.06)), fill=(38, 28, 30), width=6)
                # Cobweb hint in corner
                for r in range(25, 130, 26):
                    draw.arc((-r, -r, r, r), 0, 90, fill=(75, 68, 72), width=1)
            else:
                # Tall apartment window with blinds
                wx1, wy1 = int(w * 0.56), int(h * 0.22)
                wx2, wy2 = int(w * 0.84), int(h * 0.58)
                draw.rectangle((wx1 - 8, wy1 - 8, wx2 + 8, wy2 + 8), fill=(14, 14, 20))
                draw.rectangle((wx1, wy1, wx2, wy2), fill=(26, 36, 52))
                draw.line(((wx1 + wx2) // 2, wy1, (wx1 + wx2) // 2, wy2), fill=(14, 14, 20), width=6)
                draw.line((wx1, (wy1 + wy2) // 2, wx2, (wy1 + wy2) // 2), fill=(14, 14, 20), width=6)
                for by in range(wy1 + 14, wy2, 22):
                    draw.line((wx1, by, wx2, by), fill=(18, 22, 30), width=2)
                # Ceiling vent
                vx1, vx2 = int(w * 0.14), int(w * 0.34)
                vy1, vy2 = int(h * 0.14), int(h * 0.20)
                draw.rectangle((vx1, vy1, vx2, vy2), fill=(10, 10, 14), outline=(54, 56, 68), width=3)
                for sl in range(vy1 + 7, vy2 - 4, 8):
                    draw.line((vx1 + 6, sl, vx2 - 6, sl), fill=(36, 38, 48), width=2)

        elif bg == "mansion":
            # Gothic manor silhouette / arched wall
            draw.rectangle((0, ground_y - int(h * 0.42), w, ground_y), fill=(18, 10, 16))
            # Pointed towers
            for tx in (0.18, 0.50, 0.82):
                cx = int(w * tx)
                tw = int(w * 0.14)
                th = int(h * (0.58 if tx == 0.50 else 0.48))
                draw.rectangle((cx - tw // 2, ground_y - th, cx + tw // 2, ground_y), fill=(15, 8, 14))
                draw.polygon(
                    [(cx - tw // 2 - 14, ground_y - th), (cx + tw // 2 + 14, ground_y - th), (cx, ground_y - th - int(h * 0.14))],
                    fill=(12, 6, 12),
                )
                # Glowing gothic window
                ww, wh = max(12, tw // 4), max(22, int(th * 0.18))
                wy = ground_y - int(th * 0.65)
                col = (220, 72, 68) if (tx == 0.50 and int(t * 2) % 3 != 0) else (62, 24, 30)
                draw.rectangle((cx - ww // 2, wy, cx + ww // 2, wy + wh), fill=col)
            # Wrought iron fence
            fy = ground_y - int(h * 0.08)
            draw.line((0, fy, w, fy), fill=(10, 6, 10), width=4)
            for fx in range(0, w, max(16, w // 28)):
                draw.line((fx, fy - 16, fx, ground_y + 4), fill=(10, 6, 10), width=3)
            draw.rectangle((0, ground_y, w, h), fill=(11, 7, 10))

        elif bg in {"beach", "cliff"}:
            # Distant ocean band with shimmering moon reflections
            sea_top = horizon - int(h * 0.11)
            draw.rectangle((0, sea_top, w, ground_y - 14), fill=(12, 32, 46))
            for i in range(12):
                ry = int(_lerp(sea_top + 6, ground_y - 24, i / 12.0))
                rw = int(w * (0.03 + 0.06 * (i / 12.0)))
                rx = int(w * 0.74 + math.sin(t * 2.1 + i * 0.9) * 10)
                draw.line((rx - rw, ry, rx + rw, ry), fill=(120, 175, 200), width=2)
            # Curved shoreline / dark sand or cliff ledge
            if bg == "cliff":
                draw.polygon([(0, ground_y - 18), (int(w * 0.62), ground_y - 8), (int(w * 0.70), ground_y + 40), (w, h), (0, h)], fill=(14, 21, 26))
            else:
                draw.rectangle((0, ground_y - 14, w, h), fill=(16, 22, 26))
                # Gentle surf foam line
                pts = [(x, ground_y - 14 + math.sin(x * 0.025 + t * 2.2) * 5) for x in range(0, w + 24, 24)]
                draw.line(pts, fill=(135, 190, 210), width=3)

        elif bg in {"jungle", "shelter"}:
            # Layered dark palm / jungle canopy silhouettes
            for layer, col in enumerate(((10, 24, 26), (7, 17, 20))):
                n_trees = 7 + layer * 2
                for i in range(n_trees):
                    tx = int((i + 0.3 + rng.uniform(-0.2, 0.2)) * w / n_trees)
                    lean = rng.randint(-40, 40)
                    top_y = int(ground_y - h * rng.uniform(0.38, 0.66))
                    draw.line((tx, ground_y, tx + lean, top_y), fill=col, width=max(10, w // (58 - layer * 10)))
                    # Palm fronds
                    for ang in (-160, -130, -90, -50, -20, 15):
                        rad = math.radians(ang + math.sin(t * 1.1 + i) * 3.0)
                        flen = int(min(w, h) * rng.uniform(0.14, 0.22))
                        ex = tx + lean + int(math.cos(rad) * flen)
                        ey = top_y + int(math.sin(rad) * flen * 0.65)
                        draw.line((tx + lean, top_y, ex, ey), fill=col, width=6)
            draw.rectangle((0, ground_y, w, h), fill=(8, 15, 16))
            if bg == "shelter":
                # Lean-to tarp silhouette
                sx = int(w * 0.16)
                draw.polygon([(sx, ground_y), (sx + int(w * 0.32), ground_y), (sx + int(w * 0.12), ground_y - int(h * 0.20))], fill=(26, 34, 38), outline=(56, 70, 74))

        elif bg == "blackout":
            draw.rectangle((0, 0, w, h), fill=(4, 4, 6))
            draw.line((0, ground_y, w, ground_y), fill=(20, 20, 24), width=2)

    # ------------------------------------------------------------------
    # Props
    # ------------------------------------------------------------------
    def _draw_props(
        self,
        draw: ImageDraw.ImageDraw,
        img: Image.Image,
        props: List[dict],
        w: int,
        h: int,
        ground_y: int,
        accent: Tuple[int, int, int],
        t: float,
    ) -> None:
        unit = min(w, h)
        for p in props:
            ptype = p.get("type", "")
            px = int(p.get("x", 0.5) * w)
            py = int(p.get("y", ground_y / h) * h)
            sc = float(p.get("scale", 1.0))
            label = p.get("label", "")

            if ptype == "door":
                dw, dh = int(unit * 0.15 * sc), int(unit * 0.32 * sc)
                draw.rectangle((px - dw // 2, py - dh, px + dw // 2, py), fill=(18, 14, 14), outline=(72, 64, 62), width=4)
                draw.ellipse((px + dw // 4, py - dh // 2, px + dw // 4 + 9, py - dh // 2 + 9), fill=(185, 165, 110))
                if label:
                    draw.text((px, py - dh - 18), label, fill=accent, font=_load_font("mono", max(14, int(unit * 0.026))), anchor="mm")

            elif ptype == "barricade":
                bw = int(unit * 0.24 * sc)
                for off, ang in ((-0.26, -7), (-0.18, 5), (-0.10, -3)):
                    by = py + int(unit * off * sc)
                    draw.rectangle((px - bw // 2, by - 9, px + bw // 2, by + 9), fill=(68, 48, 32), outline=(28, 18, 10), width=2)
                    # Nail dots
                    draw.ellipse((px - bw // 2 + 8, by - 3, px - bw // 2 + 14, by + 3), fill=(150, 150, 160))
                    draw.ellipse((px + bw // 2 - 14, by - 3, px + bw // 2 - 8, by + 3), fill=(150, 150, 160))

            elif ptype == "hanging_bulb":
                by = int(py if "y" in p else h * 0.18)
                sway = math.sin(t * 2.3) * 14
                bx = px + int(sway)
                draw.line((px, 0, bx, by), fill=(90, 90, 98), width=2)
                flicker_on = math.sin(t * 19.0) * math.cos(t * 7.3) > -0.65
                bulb_col = (255, 240, 175) if flicker_on else (55, 52, 42)
                draw.ellipse((bx - 8, by - 4, bx + 8, by + 12), fill=bulb_col)

            elif ptype == "clock":
                cw, ch = int(unit * 0.12 * sc), int(unit * 0.36 * sc)
                draw.rectangle((px - cw // 2, py - ch, px + cw // 2, py), fill=(36, 22, 18), outline=(18, 10, 8), width=3)
                cr = int(cw * 0.36)
                cy = py - int(ch * 0.76)
                draw.ellipse((px - cr, cy - cr, px + cr, cy + cr), fill=(225, 215, 190), outline=(45, 32, 24), width=3)
                draw.line((px, cy, px, cy - cr + 6), fill=(18, 12, 12), width=3)
                draw.line((px, cy, px + int(cr * 0.55), cy + 4), fill=(18, 12, 12), width=3)
                if label:
                    draw.text((px, py - ch - 18), label, fill=accent, font=_load_font("mono", max(14, int(unit * 0.025))), anchor="mm")

            elif ptype == "campfire":
                r = int(unit * 0.055 * sc)
                draw.rectangle((px - r, py - 8, px + r, py + 4), fill=(58, 38, 24))
                # Flickering flames overlay
                ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                od = ImageDraw.Draw(ov)
                flick = math.sin(t * 14.0) * 6
                od.ellipse((px - r * 3, py - r * 3, px + r * 3, py + r * 2), fill=(255, 130, 35, 42))
                od.polygon([(px - r * 0.7, py - 4), (px + r * 0.7, py - 4), (px + flick * 0.4, py - r * 1.9 + flick)], fill=(255, 145, 25, 220))
                od.polygon([(px - r * 0.4, py - 4), (px + r * 0.4, py - 4), (px - flick * 0.3, py - r * 1.2)], fill=(255, 232, 125, 235))
                img.paste(Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB"))
                draw = ImageDraw.Draw(img)

            elif ptype == "radio_tower":
                th = int(unit * 0.42 * sc)
                bw = int(unit * 0.12 * sc)
                draw.line((px - bw // 2, py, px, py - th), fill=(36, 48, 54), width=4)
                draw.line((px + bw // 2, py, px, py - th), fill=(36, 48, 54), width=4)
                for frac in (0.25, 0.5, 0.75):
                    yy = int(py - th * frac)
                    hw = int(bw * 0.5 * (1.0 - frac))
                    draw.line((px - hw, yy, px + hw, yy), fill=(36, 48, 54), width=2)
                # Blinking beacon
                on = math.sin(t * 4.5) > 0.0
                if on:
                    draw.ellipse((px - 16, py - th - 16, px + 16, py - th + 16), fill=accent)
                    draw.arc((px - 36, py - th - 36, px + 36, py - th + 36), 210, 330, fill=accent, width=3)
                    draw.arc((px - 58, py - th - 58, px + 58, py - th + 58), 215, 325, fill=accent, width=2)

            elif ptype == "car":
                cw, ch = int(unit * 0.28 * sc), int(unit * 0.11 * sc)
                draw.rectangle((px - cw // 2, py - ch, px + cw // 2, py - 14), fill=(24, 28, 28), outline=(52, 58, 56), width=2)
                draw.polygon(
                    [(px - int(cw * 0.32), py - ch), (px + int(cw * 0.24), py - ch), (px + int(cw * 0.14), py - int(ch * 1.65)), (px - int(cw * 0.20), py - int(ch * 1.65))],
                    fill=(20, 24, 26),
                )
                for wx in (-cw // 3, cw // 3):
                    draw.ellipse((px + wx - 16, py - 30, px + wx + 16, py + 2), fill=(8, 8, 10), outline=(45, 45, 48), width=3)

            elif ptype == "blood_pool":
                rw, rh = int(unit * 0.12 * sc), int(unit * 0.022 * sc)
                draw.ellipse((px - rw, py - rh, px + rw, py + rh), fill=(115, 16, 22))

            elif ptype == "crate":
                s = int(unit * 0.095 * sc)
                draw.rectangle((px - s // 2, py - s, px + s // 2, py), fill=(52, 42, 30), outline=(22, 18, 12), width=3)
                draw.line((px - s // 2, py - s, px + s // 2, py), fill=(30, 24, 16), width=2)

            elif ptype == "signpost":
                sh = int(unit * 0.22 * sc)
                draw.rectangle((px - 4, py - sh, px + 4, py), fill=(56, 46, 36))
                sw = int(unit * 0.18 * sc)
                draw.rectangle((px - sw // 2, py - sh, px + sw // 2, py - sh + 34), fill=(68, 56, 40), outline=(28, 22, 16), width=2)
                if label:
                    draw.text((px, py - sh + 17), label, fill=(235, 228, 210), font=_load_font("mono", max(12, int(unit * 0.022))), anchor="mm")

            elif ptype == "tv_static":
                tw, th = int(unit * 0.18 * sc), int(unit * 0.13 * sc)
                draw.rectangle((px - tw // 2, py - th, px + tw // 2, py), fill=(18, 20, 22), outline=(58, 62, 68), width=4)
                rng = random.Random(int(t * 24) + px)
                for _ in range(36):
                    sx = rng.randint(px - tw // 2 + 8, px + tw // 2 - 12)
                    sy = rng.randint(py - th + 8, py - 10)
                    v = rng.randint(120, 255)
                    draw.rectangle((sx, sy, sx + rng.randint(4, 16), sy + 3), fill=(v, v, v))

    # ------------------------------------------------------------------
    # Stickman Actor Rendering
    # ------------------------------------------------------------------
    def _draw_actor(
        self,
        img: Image.Image,
        actor: dict,
        w: int,
        h: int,
        ground_y: int,
        t: float,
        scene_progress: float,
        accent: Tuple[int, int, int],
    ) -> Optional[Tuple[Tuple[float, float], float]]:
        """Draw one articulated stickman actor. Returns optional flashlight origin+angle."""
        atype = actor.get("type", "human")
        x_start = float(actor.get("x", 0.5))
        x_end = float(actor.get("move_to_x", x_start))
        is_moving = abs(x_end - x_start) > 0.02
        ax = _lerp(x_start, x_end, _clamp(scene_progress, 0.0, 1.0)) * w
        ay = float(actor.get("y", ground_y / h)) * h
        sc = float(actor.get("scale", 1.0))
        facing = 1 if actor.get("facing", "right") == "right" else -1
        pose = actor.get("pose", "idle")
        if pose == "idle" and is_moving:
            pose = "walk"
        item = actor.get("item", "none")
        expr = actor.get("expression", "scared" if atype == "human" else "blank")

        unit = min(w, h) * 0.255 * sc
        stroke = max(4, int(unit * 0.068))
        head_r = unit * 0.165

        # Subtle living motion (desync per actor using x_start as a stable phase seed)
        phase_seed = x_start * 9.3 + (1.7 if atype != "human" else 0.0)
        tp = t + phase_seed
        shiver = math.sin(tp * 29.0) * (2.4 if expr in {"scared", "shock"} else 0.0)
        breathe = math.sin(tp * 2.9) * (unit * 0.018)

        if atype == "human":
            body_col = (242, 244, 246)
            outline_col = (12, 12, 16)
            eye_col = (18, 22, 26)
        elif atype == "zombie":
            body_col = (132, 168, 96)
            outline_col = (16, 22, 14)
            eye_col = (232, 255, 86)
        elif atype == "ghost":
            body_col = (210, 225, 245)
            outline_col = (80, 100, 130)
            eye_col = (255, 68, 68)
        else:  # shadow
            body_col = (8, 8, 12)
            outline_col = (0, 0, 0)
            eye_col = (255, 42, 42)

        # Limb dimensions
        leg_len = unit * 0.50
        torso_len = unit * 0.44
        arm_len = unit * 0.37

        # Pose-driven articulated motion:
        # hip bounce/sway, torso lean, head tilt/nod/eye-glance,
        # independent leg/knee angles, and independent arm/elbow angles.
        hip_x_sway = 0.0
        hip_bounce = 0.0
        head_tilt = 0.0      # radians relative to torso
        head_nod = 0.0       # vertical offset ratio of head_r
        eye_glance = 0.0     # -1..+1 horizontal look shift
        l_knee_bend = 0.14 * facing
        r_knee_bend = -0.10 * facing
        l_elbow_bend = 0.38 * facing
        r_elbow_bend = 0.32 * facing

        if pose == "run":
            ph = tp * 11.2
            s = math.sin(ph)
            c = math.cos(ph)
            lean = (0.34 + abs(s) * 0.08) * facing
            hip_bounce = -abs(s) * (unit * 0.055)
            hip_x_sway = math.sin(ph * 0.5) * (unit * 0.016)
            l_leg_ang = s * 0.92 * facing
            r_leg_ang = -s * 0.92 * facing
            # Back-swinging leg bends knee sharply for authentic sprint lift
            l_knee_bend = -(0.18 + max(0.0, -c) * 0.95) * facing
            r_knee_bend = -(0.18 + max(0.0, c) * 0.95) * facing
            l_arm_ang = -s * 0.98 * facing
            r_arm_ang = s * 0.98 * facing
            l_elbow_bend = (0.95 + max(0.0, -s) * 0.40) * facing
            r_elbow_bend = (0.95 + max(0.0, s) * 0.40) * facing
            head_tilt = (-0.18 + s * 0.12) * facing
            head_nod = -abs(c) * 0.10
            eye_glance = 0.45 * facing
        elif pose == "walk":
            ph = tp * 6.0
            s = math.sin(ph)
            c = math.cos(ph)
            lean = (0.14 + abs(s) * 0.04) * facing
            hip_bounce = -abs(s) * (unit * 0.028)
            hip_x_sway = c * (unit * 0.010)
            l_leg_ang = s * 0.56 * facing
            r_leg_ang = -s * 0.56 * facing
            l_knee_bend = -(0.06 + max(0.0, -c) * 0.58) * facing
            r_knee_bend = -(0.06 + max(0.0, c) * 0.58) * facing
            l_arm_ang = -s * 0.56 * facing
            r_arm_ang = s * 0.56 * facing
            l_elbow_bend = (0.34 + max(0.0, -s) * 0.42) * facing
            r_elbow_bend = (0.34 + max(0.0, s) * 0.42) * facing
            head_tilt = math.sin(ph * 0.5) * 0.12 * facing
            head_nod = -abs(s) * 0.06
            eye_glance = math.sin(tp * 1.4) * 0.35
        elif pose == "shamble":
            ph = tp * 4.4
            s = math.sin(ph)
            c = math.cos(ph)
            limp = max(0.0, s) * 0.18
            twitch = 0.22 if math.sin(tp * 9.5) > 0.88 else 0.0
            lean = (0.20 + limp) * facing
            hip_bounce = -abs(s) * (unit * 0.032) + limp * (unit * 0.04)
            hip_x_sway = s * (unit * 0.028) * facing
            l_leg_ang = (s * 0.52 + 0.10) * facing
            r_leg_ang = (-s * 0.36 - 0.12) * facing
            l_knee_bend = -(0.24 + max(0.0, -c) * 0.52) * facing
            r_knee_bend = -(0.12 + max(0.0, c) * 0.30) * facing
            l_arm_ang = (1.55 + math.sin(ph) * 0.26) * facing
            r_arm_ang = (1.28 + math.cos(ph * 1.3) * 0.28) * facing
            l_elbow_bend = (0.18 + math.sin(tp * 5.2) * 0.26) * facing
            r_elbow_bend = (0.30 + math.cos(tp * 6.0) * 0.28) * facing
            head_tilt = (0.32 + math.sin(ph * 0.7) * 0.18 + twitch) * facing
            head_nod = 0.12 + abs(s) * 0.08
            eye_glance = math.sin(tp * 2.1) * 0.25
        elif pose == "crouch":
            sw = math.sin(tp * 2.5)
            scan = math.sin(tp * 1.6)
            lean = (0.44 + sw * 0.06) * facing
            hip_bounce = sw * (unit * 0.018)
            l_leg_ang = (0.62 + sw * 0.08) * facing
            r_leg_ang = (-0.34 - sw * 0.06) * facing
            l_knee_bend = -(0.72 + sw * 0.08) * facing
            r_knee_bend = -(0.48 - sw * 0.08) * facing
            l_arm_ang = (0.62 + math.sin(tp * 2.0) * 0.18) * facing
            r_arm_ang = (1.02 + scan * 0.20) * facing
            l_elbow_bend = (0.58 + math.sin(tp * 2.7) * 0.18) * facing
            r_elbow_bend = (0.46 + math.cos(tp * 2.3) * 0.16) * facing
            head_tilt = (-0.12 + scan * 0.26) * facing
            head_nod = math.sin(tp * 1.9) * 0.08
            eye_glance = scan * 0.72
        elif pose == "panic":
            ph = tp * 14.0
            whip = math.sin(tp * 6.5)
            lean = (-0.08 + math.sin(tp * 8.0) * 0.12) * facing
            hip_bounce = -abs(math.sin(ph * 0.75)) * (unit * 0.042)
            hip_x_sway = math.sin(tp * 9.0) * (unit * 0.025)
            l_leg_ang = 0.28 + math.sin(ph) * 0.26
            r_leg_ang = -0.28 - math.sin(ph) * 0.26
            l_knee_bend = -(0.18 + abs(math.cos(ph)) * 0.34) * facing
            r_knee_bend = -(0.18 + abs(math.sin(ph)) * 0.34) * facing
            # Wide alternating V-flail so both hands stay clearly outside the head silhouette
            l_arm_ang = -1.95 - math.sin(ph * 0.95) * 0.42
            r_arm_ang = 1.95 + math.sin(ph * 0.95 + 1.2) * 0.42
            l_elbow_bend = -0.58 - math.cos(ph * 1.3) * 0.35
            r_elbow_bend = 0.58 + math.cos(ph * 1.3 + 0.9) * 0.35
            head_tilt = whip * 0.32
            head_nod = math.sin(tp * 11.0) * 0.10
            eye_glance = whip * 0.85
        elif pose == "flashlight":
            scan = math.sin(tp * 1.85)
            shift = math.sin(tp * 1.1)
            lean = (0.10 + shift * 0.05) * facing
            hip_bounce = math.sin(tp * 2.2) * (unit * 0.014)
            hip_x_sway = shift * (unit * 0.018)
            l_leg_ang = (0.24 + shift * 0.09) * facing
            r_leg_ang = (-0.22 - shift * 0.07) * facing
            l_knee_bend = -(0.12 + max(0.0, shift) * 0.22) * facing
            r_knee_bend = -(0.12 + max(0.0, -shift) * 0.20) * facing
            # Off-hand raised tensely, flexing with breath
            l_arm_ang = (-0.58 + math.sin(tp * 2.4) * 0.22) * facing
            l_elbow_bend = (0.68 + math.sin(tp * 3.1) * 0.22) * facing
            # Flashlight arm sweeps widely up & down to search the dark
            r_arm_ang = (1.38 + scan * 0.34) * facing
            r_elbow_bend = (0.28 + math.cos(tp * 1.85) * 0.22) * facing
            # Head & eyes track the flashlight sweep
            head_tilt = scan * 0.24 * facing
            head_nod = -scan * 0.10
            eye_glance = (0.35 + scan * 0.55) * facing
        elif pose == "knock":
            ph = tp * 13.0
            strike = math.sin(ph)
            lean = (0.16 + max(0.0, strike) * 0.10) * facing
            hip_bounce = math.sin(ph) * (unit * 0.012)
            l_leg_ang = 0.24 * facing
            r_leg_ang = -0.22 * facing
            l_knee_bend = -0.14 * facing
            r_knee_bend = -0.12 * facing
            l_arm_ang = (0.85 + math.sin(tp * 2.5) * 0.12) * facing
            r_arm_ang = (1.42 + strike * 0.32) * facing
            l_elbow_bend = 0.45 * facing
            r_elbow_bend = (0.72 - strike * 0.48) * facing
            head_tilt = (0.10 + strike * 0.06) * facing
            head_nod = strike * 0.06
            eye_glance = 0.55 * facing
        elif pose in {"point", "barricade"}:
            push = math.sin(tp * (3.8 if pose == "barricade" else 2.2))
            lean = (0.22 + push * 0.08) * facing
            hip_bounce = abs(push) * (unit * 0.015)
            l_leg_ang = (0.28 + push * 0.08) * facing
            r_leg_ang = (-0.28 - push * 0.08) * facing
            l_knee_bend = -(0.22 + max(0.0, push) * 0.18) * facing
            r_knee_bend = -(0.14 + max(0.0, -push) * 0.14) * facing
            l_arm_ang = (0.95 + push * 0.24) * facing
            r_arm_ang = (1.55 + push * (0.28 if pose == "barricade" else 0.18)) * facing
            l_elbow_bend = (0.48 - push * 0.24) * facing
            r_elbow_bend = (0.34 - push * 0.22) * facing
            head_tilt = math.sin(tp * 1.9) * 0.18 * facing
            head_nod = push * 0.06
            eye_glance = (0.50 + math.sin(tp * 1.4) * 0.25) * facing
        elif pose == "fight":
            ph = tp * 6.8
            swing = math.sin(ph)
            lean = (0.18 + swing * 0.20) * facing
            hip_bounce = -abs(swing) * (unit * 0.030)
            hip_x_sway = swing * (unit * 0.024) * facing
            l_leg_ang = (0.42 + swing * 0.18) * facing
            r_leg_ang = (-0.36 - swing * 0.16) * facing
            l_knee_bend = -(0.28 + max(0.0, swing) * 0.26) * facing
            r_knee_bend = -(0.22 + max(0.0, -swing) * 0.24) * facing
            l_arm_ang = (-0.78 - swing * 0.36) * facing
            r_arm_ang = (1.28 + swing * 0.72) * facing
            l_elbow_bend = 0.75 * facing
            r_elbow_bend = (0.52 - swing * 0.36) * facing
            head_tilt = (-0.10 + swing * 0.18) * facing
            head_nod = -abs(swing) * 0.08
            eye_glance = 0.60 * facing
        elif pose == "float":
            ph = tp * 2.6
            lean = math.sin(ph * 0.7) * 0.16 * facing
            hip_bounce = math.sin(ph) * (unit * 0.055)
            hip_x_sway = math.cos(ph * 0.6) * (unit * 0.035)
            l_leg_ang = 0.12 + math.sin(ph - 0.5) * 0.22
            r_leg_ang = -0.10 - math.sin(ph + 0.3) * 0.22
            l_knee_bend = (-0.18 + math.cos(ph - 0.5) * 0.28) * facing
            r_knee_bend = (-0.18 + math.cos(ph + 0.3) * 0.28) * facing
            l_arm_ang = (1.22 + math.sin(ph - 0.4) * 0.36) * facing
            r_arm_ang = (1.52 + math.cos(ph + 0.2) * 0.36) * facing
            l_elbow_bend = (0.28 + math.sin(ph * 1.3) * 0.30) * facing
            r_elbow_bend = (0.28 + math.cos(ph * 1.3) * 0.30) * facing
            head_tilt = math.sin(ph * 0.9) * 0.28
            head_nod = math.cos(ph) * 0.08
            eye_glance = math.sin(ph * 0.8) * 0.40
        elif pose == "climb":
            ph = tp * 5.2
            s = math.sin(ph)
            lean = (0.26 + math.cos(ph) * 0.06) * facing
            hip_bounce = -abs(s) * (unit * 0.030)
            l_leg_ang = (s * 0.64 + 0.34) * facing
            r_leg_ang = (-s * 0.64 + 0.26) * facing
            l_knee_bend = -(0.55 + max(0.0, s) * 0.45) * facing
            r_knee_bend = -(0.55 + max(0.0, -s) * 0.45) * facing
            l_arm_ang = (2.15 + s * 0.42) * facing
            r_arm_ang = (2.45 - s * 0.42) * facing
            l_elbow_bend = (0.45 + max(0.0, -s) * 0.50) * facing
            r_elbow_bend = (0.45 + max(0.0, s) * 0.50) * facing
            head_tilt = (-0.28 + s * 0.12) * facing
            head_nod = -0.14
            eye_glance = 0.25 * facing
        elif pose == "fall":
            ph = tp * 7.5
            lean = (-1.05 + math.sin(ph * 0.6) * 0.18) * facing
            hip_bounce = math.sin(ph) * (unit * 0.020)
            l_leg_ang = 0.45 + math.sin(ph) * 0.42
            r_leg_ang = -0.30 + math.cos(ph * 1.1) * 0.38
            l_knee_bend = (-0.50 + math.cos(ph) * 0.35) * facing
            r_knee_bend = (-0.42 - math.sin(ph) * 0.30) * facing
            l_arm_ang = (-1.85 + math.sin(ph * 1.2) * 0.55)
            r_arm_ang = (1.95 + math.cos(ph * 1.1) * 0.55)
            l_elbow_bend = -0.55
            r_elbow_bend = 0.55
            head_tilt = (0.35 + math.sin(ph) * 0.25) * facing
            head_nod = 0.08
            eye_glance = math.sin(ph) * 0.50
        else:  # idle — alive breathing, gentle arm/elbow sway, knee shift, nervous look-around
            sw = math.sin(tp * 2.1)
            look = math.sin(tp * 1.35)
            lean = sw * 0.045 * facing
            hip_bounce = math.sin(tp * 2.9) * (unit * 0.010)
            hip_x_sway = math.sin(tp * 1.2) * (unit * 0.012)
            l_leg_ang = 0.18 + math.sin(tp * 1.2) * 0.05
            r_leg_ang = -0.18 + math.sin(tp * 1.2) * 0.05
            l_knee_bend = -(0.06 + abs(math.sin(tp * 1.2)) * 0.10) * facing
            r_knee_bend = -(0.06 + abs(math.cos(tp * 1.2)) * 0.10) * facing
            l_arm_ang = -0.24 + math.sin(tp * 2.1) * 0.16
            r_arm_ang = 0.24 + math.sin(tp * 2.3 + 0.9) * 0.20
            l_elbow_bend = (0.28 + math.sin(tp * 2.1 + 0.6) * 0.22) * facing
            r_elbow_bend = (0.28 + math.cos(tp * 2.3) * 0.24) * facing
            head_tilt = look * (0.24 if expr in {"scared", "shock"} else 0.14)
            head_nod = math.sin(tp * 2.9) * 0.05
            eye_glance = look * (0.78 if expr in {"scared", "shock"} else 0.45)

        hip_y = ay - leg_len + breathe + hip_bounce
        if pose == "crouch":
            hip_y = ay - leg_len * 0.62 + breathe + hip_bounce
        elif pose == "float":
            hip_y = ay - leg_len * 1.15 + hip_bounce
        elif pose == "fall":
            hip_y = ay - leg_len * 0.35 + hip_bounce

        hip = (ax + shiver + hip_x_sway, hip_y)
        shoulder = (
            hip[0] + math.sin(lean) * torso_len,
            hip[1] - math.cos(lean) * torso_len,
        )
        # Neck allows head to tilt/nod independently of the torso
        neck_len = unit * 0.075
        head_ang = lean + head_tilt
        head_c = (
            shoulder[0] + math.sin(head_ang) * (head_r + neck_len),
            shoulder[1] - math.cos(head_ang) * (head_r + neck_len) + head_nod * head_r,
        )

        def leg_end(ang: float, knee_bend: float) -> Tuple[Tuple[float, float], Tuple[float, float]]:
            knee = (
                hip[0] + math.sin(ang) * (leg_len * 0.54),
                hip[1] + math.cos(ang) * (leg_len * 0.54),
            )
            foot_y_raw = knee[1] + math.cos(ang + knee_bend) * (leg_len * 0.50)
            foot = (
                knee[0] + math.sin(ang + knee_bend) * (leg_len * 0.50),
                min(ay + 4, foot_y_raw) if pose != "float" else foot_y_raw,
            )
            return knee, foot

        def arm_end(ang: float, elbow_bend: float) -> Tuple[Tuple[float, float], Tuple[float, float]]:
            elbow = (
                shoulder[0] + math.sin(ang) * (arm_len * 0.52),
                shoulder[1] + math.cos(ang) * (arm_len * 0.52),
            )
            hand = (
                elbow[0] + math.sin(ang + elbow_bend) * (arm_len * 0.50),
                elbow[1] + math.cos(ang + elbow_bend) * (arm_len * 0.50),
            )
            return elbow, hand

        lk, lf = leg_end(l_leg_ang, l_knee_bend)
        rk, rf = leg_end(r_leg_ang, r_knee_bend)
        le, lh = arm_end(l_arm_ang, l_elbow_bend)
        re, rh = arm_end(r_arm_ang, r_elbow_bend)

        # Draw on RGBA layer so ghosts can be translucent and actors pop with outlines
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        alpha = 155 if atype == "ghost" else 255
        bc = (*body_col, alpha)
        oc = (*outline_col, alpha)

        # Contact shadow on ground (shifts slightly with hip sway/bounce)
        if pose != "float":
            sr = unit * (0.28 - _clamp(abs(hip_bounce) / max(1.0, unit) * 0.8, 0.0, 0.08))
            ld.ellipse((hip[0] - sr, ay - unit * 0.04, hip[0] + sr, ay + unit * 0.05), fill=(0, 0, 0, 110))

        # Subtle angled feet for readable step direction
        toe_len = max(8, unit * 0.09)
        l_toe = (lf[0] + facing * toe_len, lf[1] - (toe_len * 0.15 if pose == "run" else 0.0))
        r_toe = (rf[0] + facing * toe_len, rf[1] - (toe_len * 0.15 if pose == "run" else 0.0))

        # Limbs: rounded caps via joint circles + outline first, then core stroke
        joints = [hip, shoulder, lk, lf, rk, rf, le, lh, re, rh]
        segments = [
            (hip, lk), (lk, lf), (lf, l_toe),
            (hip, rk), (rk, rf), (rf, r_toe),
            (hip, shoulder), (shoulder, head_c),
            (shoulder, le), (le, lh),
            (shoulder, re), (re, rh),
        ]
        jr_out = (stroke + 5) * 0.5
        jr_in = stroke * 0.5
        for a, b in segments:
            ld.line((a, b), fill=oc, width=stroke + 5, joint="curve")
        for jx, jy in joints:
            ld.ellipse((jx - jr_out, jy - jr_out, jx + jr_out, jy + jr_out), fill=oc)
        for a, b in segments:
            ld.line((a, b), fill=bc, width=stroke, joint="curve")
        for jx, jy in joints:
            ld.ellipse((jx - jr_in, jy - jr_in, jx + jr_in, jy + jr_in), fill=bc)

        # Backpack on hero if equipped
        if item == "backpack":
            bx1 = shoulder[0] - facing * (unit * 0.18)
            bx2 = shoulder[0] - facing * (unit * 0.02)
            ld.rounded_rectangle(
                (min(bx1, bx2), shoulder[1] + 2, max(bx1, bx2), hip[1] - 2),
                radius=6,
                fill=(78, 66, 48, 255),
                outline=(22, 18, 12, 255),
                width=3,
            )

        # Head
        ld.ellipse(
            (head_c[0] - head_r - 3, head_c[1] - head_r - 3, head_c[0] + head_r + 3, head_c[1] + head_r + 3),
            fill=oc,
        )
        ld.ellipse(
            (head_c[0] - head_r, head_c[1] - head_r, head_c[0] + head_r, head_c[1] + head_r),
            fill=bc,
        )

        # Eyes & expression (shift dynamically with head turn & glance)
        ex_off = eye_glance * head_r * 0.30 + math.sin(head_tilt) * head_r * 0.18
        ey = head_c[1] - head_r * 0.14 + head_nod * head_r * 0.35
        er = max(2.2, head_r * (0.14 if expr == "shock" else 0.12))
        for dx in (-head_r * 0.30, head_r * 0.30):
            ecx = head_c[0] + ex_off * 0.55 + dx
            if expr == "dead":
                ld.line((ecx - er, ey - er, ecx + er, ey + er), fill=(20, 20, 20, alpha), width=3)
                ld.line((ecx - er, ey + er, ecx + er, ey - er), fill=(20, 20, 20, alpha), width=3)
            else:
                ld.ellipse((ecx - er, ey - er, ecx + er, ey + er), fill=(*eye_col, 255))

        if expr in {"scared", "shock"} and atype == "human":
            # Crisp startled mouth
            mr_y = head_c[1] + head_r * 0.34
            mw = er * (1.05 if expr == "shock" else 0.85)
            mh = er * (1.20 if expr == "shock" else 0.80)
            ld.ellipse(
                (head_c[0] + ex_off * 0.5 - mw, mr_y - mh, head_c[0] + ex_off * 0.5 + mw, mr_y + mh),
                fill=(18, 18, 22, 255),
            )
            # Sweat drop
            sx = head_c[0] - facing * head_r * 0.78
            sy = head_c[1] - head_r * 0.38 + (t * 20 % 10)
            ld.ellipse((sx - 3, sy - 5, sx + 3, sy + 5), fill=(120, 205, 255, 230))
        elif expr == "angry":
            ld.line((head_c[0] - head_r * 0.4, ey - er * 1.7, head_c[0] + head_r * 0.1, ey - er * 0.8), fill=oc, width=3)
            ld.line((head_c[0] + head_r * 0.4, ey - er * 1.7, head_c[0] - head_r * 0.1, ey - er * 0.8), fill=oc, width=3)

        # Held items
        flashlight_info: Optional[Tuple[Tuple[float, float], float]] = None
        if item == "flashlight":
            ang = math.atan2(rh[1] - re[1], rh[0] - re[0])
            tip = (rh[0] + math.cos(ang) * 20, rh[1] + math.sin(ang) * 20)
            ld.line((rh, tip), fill=(210, 210, 220, 255), width=max(5, stroke))
            ld.ellipse((tip[0] - 5, tip[1] - 5, tip[0] + 5, tip[1] + 5), fill=(255, 250, 200, 255))
            flashlight_info = (tip, ang)
        elif item == "candle":
            ld.rectangle((rh[0] - 4, rh[1] - 22, rh[0] + 4, rh[1] + 4), fill=(235, 225, 195, 255))
            flick = math.sin(t * 15.0) * 3
            halo_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            hd = ImageDraw.Draw(halo_layer)
            hd.ellipse((rh[0] - 68, rh[1] - 92, rh[0] + 68, rh[1] + 44), fill=(255, 165, 50, 95))
            halo_layer = halo_layer.filter(ImageFilter.GaussianBlur(radius=22))
            img.paste(Image.alpha_composite(img.convert("RGBA"), halo_layer).convert("RGB"))
            ld.polygon([(rh[0] - 5, rh[1] - 22), (rh[0] + 5, rh[1] - 22), (rh[0] + flick, rh[1] - 42)], fill=(255, 210, 80, 250))
        elif item in {"axe", "bat", "spear"}:
            length = unit * (0.58 if item == "spear" else 0.42)
            tip = (rh[0] + facing * length * 0.65, rh[1] - length * 0.68)
            col = (140, 100, 65, 255) if item != "bat" else (115, 84, 52, 255)
            ld.line((rh, tip), fill=col, width=max(4, stroke - 1))
            if item == "axe":
                ld.polygon([tip, (tip[0] + facing * 20, tip[1] + 4), (tip[0] + facing * 12, tip[1] + 24)], fill=(190, 200, 210, 255))
            elif item == "spear":
                ld.polygon([tip, (tip[0] + facing * 14, tip[1] - 14), (tip[0] - facing * 4, tip[1] - 8)], fill=(205, 215, 225, 255))
        elif item == "radio":
            ld.rectangle((rh[0] - 8, rh[1] - 18, rh[0] + 8, rh[1] + 4), fill=(48, 54, 58, 255), outline=(160, 170, 175, 255), width=2)
            ld.line((rh[0] + 4, rh[1] - 18, rh[0] + 4, rh[1] - 36), fill=(180, 185, 190, 255), width=2)
            if math.sin(t * 6.0) > 0:
                ld.ellipse((rh[0] - 1, rh[1] - 13, rh[0] + 5, rh[1] - 7), fill=(*accent, 255))
        elif item == "bottle":
            ld.rectangle((rh[0] - 6, rh[1] - 18, rh[0] + 6, rh[1] + 4), fill=(95, 190, 235, 210))
        elif item == "key":
            ld.ellipse((rh[0] - 6, rh[1] - 12, rh[0] + 6, rh[1]), outline=(240, 200, 75, 255), width=3)
            ld.line((rh[0], rh[1], rh[0] + facing * 18, rh[1]), fill=(240, 200, 75, 255), width=3)

        # Slight ethereal blur glow for ghosts
        if atype == "ghost":
            glow = layer.filter(ImageFilter.GaussianBlur(radius=8))
            img.paste(Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB"))

        img.paste(Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB"))
        return flashlight_info

    # ------------------------------------------------------------------
    # Lighting, Weather, HUD & Subtitles
    # ------------------------------------------------------------------
    def _apply_lighting(
        self,
        img: Image.Image,
        lighting: str,
        flashlight_beams: List[Tuple[Tuple[float, float], float]],
        t: float,
        accent: Tuple[int, int, int],
    ) -> Image.Image:
        w, h = img.size
        rgba = img.convert("RGBA")

        if lighting == "flashlight" and flashlight_beams:
            # Darken scene slightly and carve warm volumetric beam
            dark = Image.new("RGBA", (w, h), (0, 0, 0, 120))
            beam = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            bd = ImageDraw.Draw(beam)
            for (ox, oy), ang in flashlight_beams:
                spread = 0.28
                length = max(w, h) * 0.72
                p1 = (ox, oy)
                p2 = (ox + math.cos(ang - spread) * length, oy + math.sin(ang - spread) * length)
                p3 = (ox + math.cos(ang + spread) * length, oy + math.sin(ang + spread) * length)
                bd.polygon([p1, p2, p3], fill=(255, 245, 205, 78))
            beam = beam.filter(ImageFilter.GaussianBlur(radius=18))
            rgba = Image.alpha_composite(rgba, dark)
            rgba = Image.alpha_composite(rgba, beam)

        elif lighting == "emergency":
            pulse = (math.sin(t * 4.2) * 0.5 + 0.5) * 65
            ov = Image.new("RGBA", (w, h), (220, 28, 28, int(pulse)))
            rgba = Image.alpha_composite(rgba, ov)

        elif lighting == "flicker":
            if math.sin(t * 21.0) * math.cos(t * 8.5) < -0.58:
                ov = Image.new("RGBA", (w, h), (0, 0, 0, 155))
                rgba = Image.alpha_composite(rgba, ov)

        elif lighting == "storm":
            # Occasional bright lightning flash
            if (int(t * 10) % 47) in (0, 2):
                ov = Image.new("RGBA", (w, h), (220, 232, 255, 115))
                rgba = Image.alpha_composite(rgba, ov)

        elif lighting == "pitch_black":
            ov = Image.new("RGBA", (w, h), (0, 0, 0, 165))
            rgba = Image.alpha_composite(rgba, ov)

        elif lighting == "sunrise":
            ov = Image.new("RGBA", (w, h), (255, 145, 72, 42))
            rgba = Image.alpha_composite(rgba, ov)

        elif lighting == "candle":
            ov = Image.new("RGBA", (w, h), (255, 150, 48, 24 + int(math.sin(t * 12.0) * 10)))
            rgba = Image.alpha_composite(rgba, ov)

        return rgba.convert("RGB")

    def _draw_weather(
        self,
        img: Image.Image,
        weather: str,
        t: float,
        accent: Tuple[int, int, int],
        seed: int,
    ) -> Image.Image:
        if weather in ("none", "", None):
            return img
        w, h = img.size
        ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        rng = random.Random(seed + 77)

        if weather == "rain":
            n = 75 if w < h else 105
            for _ in range(n):
                bx = rng.uniform(0, w + 120)
                by = rng.uniform(0, h)
                speed = rng.uniform(520, 880)
                rx = (bx - t * speed * 0.22) % (w + 120) - 60
                ry = (by + t * speed) % h
                od.line((rx, ry, rx - 8, ry + 32), fill=(185, 210, 230, 95), width=2)

        elif weather in {"ash", "embers", "spores"}:
            n = 36
            for i in range(n):
                bx = rng.uniform(0, w)
                by = rng.uniform(0, h)
                drift = math.sin(t * 1.4 + i) * 28
                vy = -38 if weather == "embers" else (24 if weather == "ash" else -16)
                px = (bx + drift) % w
                py = (by + t * vy) % h
                rad = rng.randint(2, 5 if weather == "spores" else 4)
                if weather == "embers":
                    col = (255, rng.randint(110, 190), 35, 190)
                elif weather == "spores":
                    col = (*accent, 155)
                else:
                    col = (180, 180, 185, 125)
                od.ellipse((px - rad, py - rad, px + rad, py + rad), fill=col)

        elif weather == "fog":
            for i in range(3):
                fy = int(h * (0.56 + i * 0.13))
                fx = int(((t * (18 + i * 9)) % (w * 1.4)) - w * 0.4)
                od.ellipse((fx, fy - 70, fx + int(w * 0.95), fy + 85), fill=(190, 200, 210, 26))
            ov = ov.filter(ImageFilter.GaussianBlur(radius=14))

        return Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")

    def _draw_hud_and_captions(
        self,
        img: Image.Image,
        scene: dict,
        progress: float,
        t: float,
        accent: Tuple[int, int, int],
        series_label: str,
        is_short: bool,
    ) -> Image.Image:
        w, h = img.size
        rgba = img.convert("RGBA")
        ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        unit = min(w, h)
        pad = int(unit * 0.048)

        # Top-left HUD badge
        hud_text = scene.get("hud", "").strip()
        if hud_text:
            f_hud = _load_font("mono", int(unit * (0.032 if is_short else 0.028)))
            tb = d.textbbox((0, 0), hud_text, font=f_hud)
            tw, th = tb[2] - tb[0], tb[3] - tb[1]
            top_y = int(h * (0.065 if is_short else 0.05))
            box = (pad, top_y, pad + tw + 46, top_y + th + 24)
            d.rounded_rectangle(box, radius=10, fill=(8, 10, 14, 190), outline=(*accent, 210), width=2)
            dot_alpha = 255 if int(t * 2.5) % 2 == 0 else 90
            d.ellipse((pad + 14, top_y + th // 2 + 6, pad + 26, top_y + th // 2 + 18), fill=(*accent, dot_alpha))
            d.text((pad + 34, top_y + 11), hud_text, fill=(242, 244, 248, 255), font=f_hud)

        # Top-right channel logo + name watermark pill (with series label neatly below)
        top_y = int(h * (0.065 if is_short else 0.05))
        series_y = top_y
        if self.channel_cfg.get("show_watermark", True) and not scene.get("hide_watermark"):
            ch_name = str(self.channel_cfg.get("name", "")).strip()
            logo_sz = max(24, int(unit * (0.044 if is_short else 0.040)))
            logo_img = _load_circular_logo(str(self.logo_path), logo_sz)
            f_wm = _load_font("bold", int(unit * (0.025 if is_short else 0.022)))
            name_disp = ch_name.upper()
            nb = d.textbbox((0, 0), name_disp, font=f_wm) if name_disp else (0, 0, 0, 0)
            nw, nh = nb[2] - nb[0], nb[3] - nb[1]
            inner_gap = 10 if (logo_img is not None and name_disp) else 0
            pill_h = max(logo_sz + 10, nh + 20)
            pill_w = (logo_sz if logo_img is not None else 0) + inner_gap + nw + 22
            px2 = w - pad
            px1 = px2 - pill_w
            py1 = top_y
            py2 = py1 + pill_h
            d.rounded_rectangle(
                (px1, py1, px2, py2),
                radius=pill_h // 2,
                fill=(8, 10, 14, 195),
                outline=(239, 68, 68, 190),
                width=2,
            )
            cur_x = px1 + 8
            if logo_img is not None:
                ly = py1 + (pill_h - logo_sz) // 2
                ov.paste(logo_img, (cur_x, ly), logo_img)
                cur_x += logo_sz + inner_gap
            if name_disp:
                d.text((cur_x, py1 + pill_h // 2), name_disp, fill=(248, 250, 252, 245), font=f_wm, anchor="lm")
            series_y = py2 + max(8, int(unit * 0.012))

        # Subtle series pill top-right
        if series_label:
            f_ser = _load_font("bold", int(unit * (0.024 if is_short else 0.020)))
            sb = d.textbbox((0, 0), series_label, font=f_ser)
            sw, sh = sb[2] - sb[0], sb[3] - sb[1]
            d.rounded_rectangle((w - pad - sw - 26, series_y, w - pad, series_y + sh + 18), radius=10, fill=(0, 0, 0, 150))
            d.text((w - pad - sw // 2 - 13, series_y + 9 + sh // 2), series_label, fill=(*accent, 235), font=f_ser, anchor="mm")

        # Optional Chapter card fade (first 2.2 seconds / progress < 0.35)
        chapter = scene.get("chapter", "").strip()
        if chapter and progress < 0.38:
            c_alpha = int(255 * _clamp(1.0 - max(0.0, progress - 0.22) / 0.16, 0.0, 1.0))
            f_ch = _load_font("display", int(unit * (0.065 if is_short else 0.062)))
            cy = int(h * 0.28)
            d.text((w // 2, cy), chapter.upper(), fill=(255, 255, 255, c_alpha), font=f_ch, anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0, c_alpha))
            d.line((w // 2 - 110, cy + int(unit * 0.05), w // 2 + 110, cy + int(unit * 0.05)), fill=(*accent, c_alpha), width=4)

        # Kinetic narration subtitles
        narration = scene.get("narration", "").strip()
        if narration:
            words = narration.split()
            style = scene.get("caption_style", "kinetic")
            if is_short:
                # Show punchy 4-word rolling chunks for high-retention Shorts
                chunk_size = 4
                idx = min(len(words) - 1, int(progress * len(words)))
                chunk_start = (idx // chunk_size) * chunk_size
                chunk_words = words[chunk_start : chunk_start + chunk_size]
                active_local = idx - chunk_start
                f_cap = _load_font("display", int(unit * 0.078))
                cap_y = int(h * 0.78)
                self._draw_highlighted_line(d, chunk_words, active_local, w // 2, cap_y, f_cap, accent, style, max_w=int(w * 0.88))
            else:
                # Clean bottom subtitle bar with highlighted active word for Episodes
                f_cap = _load_font("bold", int(unit * 0.044))
                chunk_size = 10
                idx = min(len(words) - 1, int(progress * len(words)))
                chunk_start = (idx // chunk_size) * chunk_size
                chunk_words = words[chunk_start : chunk_start + chunk_size]
                active_local = idx - chunk_start
                cap_y = int(h * 0.885)
                d.rounded_rectangle((int(w * 0.08), cap_y - 38, int(w * 0.92), cap_y + 38), radius=14, fill=(6, 8, 12, 185))
                self._draw_highlighted_line(d, chunk_words, active_local, w // 2, cap_y, f_cap, accent, style, max_w=int(w * 0.80))

        return Image.alpha_composite(rgba, ov).convert("RGB")

    def _draw_highlighted_line(
        self,
        d: ImageDraw.ImageDraw,
        words: List[str],
        active_idx: int,
        cx: int,
        cy: int,
        font: ImageFont.FreeTypeFont,
        accent: Tuple[int, int, int],
        style: str,
        max_w: int,
    ) -> None:
        if not words:
            return
        display_words = [wd.upper() if style in {"kinetic", "warning"} else wd for wd in words]
        full = " ".join(display_words)
        total_w = d.textlength(full, font=font)

        # Wrap into 2 lines if needed
        if total_w > max_w and len(display_words) > 2:
            mid = len(display_words) // 2
            lines = [(display_words[:mid], 0), (display_words[mid:], mid)]
            line_h = int(font.size * 1.18)
            start_y = cy - line_h // 2
        else:
            lines = [(display_words, 0)]
            line_h = int(font.size * 1.18)
            start_y = cy

        highlight_col = (255, 72, 72, 255) if style == "warning" else (*accent, 255)
        for li, (lw, offset) in enumerate(lines):
            line_str = " ".join(lw)
            lw_px = d.textlength(line_str, font=font)
            cur_x = cx - lw_px * 0.5
            ly = start_y + li * line_h
            for wi, word in enumerate(lw):
                is_active = (offset + wi) == active_idx
                col = highlight_col if is_active else (248, 250, 252, 255)
                d.text(
                    (cur_x, ly),
                    word,
                    fill=col,
                    font=font,
                    anchor="lm",
                    stroke_width=max(3, font.size // 12),
                    stroke_fill=(0, 0, 0, 235),
                )
                cur_x += d.textlength(word + " ", font=font)

    # ------------------------------------------------------------------
    # Main Frame Entry Point
    # ------------------------------------------------------------------
    def render_frame(
        self,
        scene: dict,
        series_key: str,
        w: int,
        h: int,
        t: float,
        duration: float,
        global_seed: int = 1,
    ) -> Image.Image:
        scfg = self.series_cfg.get(series_key, next(iter(self.series_cfg.values())))
        accent = _hex_to_rgb(scfg["accent"])
        top = _hex_to_rgb(scfg["bg_top"])
        bottom = _hex_to_rgb(scfg["bg_bottom"])
        is_short = h > w
        progress = _clamp(t / max(0.01, duration), 0.0, 1.0)

        img = _make_gradient(w, h, top, bottom)
        draw = ImageDraw.Draw(img)
        ground_y = int(h * (0.69 if is_short else 0.78))

        bg = scene.get("background", "street")
        self._draw_background(draw, img, bg, w, h, ground_y, accent, t, global_seed)
        draw = ImageDraw.Draw(img)

        self._draw_props(draw, img, scene.get("props", []), w, h, ground_y, accent, t)

        beams: List[Tuple[Tuple[float, float], float]] = []
        for actor in scene.get("actors", []):
            info = self._draw_actor(img, actor, w, h, ground_y, t, progress, accent)
            if info is not None:
                beams.append(info)

        img = self._apply_lighting(img, scene.get("lighting", "moonlight"), beams, t, accent)
        img = self._draw_weather(img, scene.get("weather", "none"), t, accent, global_seed)

        # Camera movement (zoom / pan / shake)
        cam = scene.get("camera", "static")
        if cam != "static":
            img = self._apply_camera(img, cam, progress, t)

        # Vignette
        if self.config.get("render", {}).get("enable_vignette", True):
            vig = _vignette_mask(w, h, 0.74)
            black = Image.new("RGB", (w, h), (0, 0, 0))
            img = Image.composite(black, img, vig)

        # Subtle film grain (fast low-overhead noise)
        if self.config.get("render", {}).get("enable_film_grain", True):
            arr = np.asarray(img, dtype=np.int16)
            rng_np = np.random.default_rng(int(t * 24) + global_seed)
            noise = rng_np.integers(-6, 7, size=(h // 2, w // 2, 1), dtype=np.int16)
            noise_full = np.repeat(np.repeat(noise, 2, axis=0), 2, axis=1)[:h, :w, :]
            img = Image.fromarray(np.clip(arr + noise_full, 0, 255).astype(np.uint8), mode="RGB")

        img = self._draw_hud_and_captions(img, scene, progress, t, accent, scfg["short_label"], is_short)
        return img

    def _apply_camera(self, img: Image.Image, cam: str, progress: float, t: float) -> Image.Image:
        w, h = img.size
        scale = 1.0
        ox, oy = 0.0, 0.0

        if cam == "zoom_in":
            scale = _lerp(1.0, 1.14, progress)
        elif cam == "zoom_out":
            scale = _lerp(1.14, 1.0, progress)
        elif cam == "pan_left":
            scale = 1.10
            ox = _lerp(0.04, -0.04, progress) * w
        elif cam == "pan_right":
            scale = 1.10
            ox = _lerp(-0.04, 0.04, progress) * w
        elif cam == "shake_soft":
            scale = 1.04
            ox = math.sin(t * 23.0) * 5.0
            oy = math.cos(t * 19.0) * 4.0
        elif cam == "shake_hard":
            scale = 1.07
            ox = math.sin(t * 47.0) * 14.0
            oy = math.cos(t * 41.0) * 11.0

        cw, ch = int(w / scale), int(h / scale)
        x1 = int(_clamp((w - cw) * 0.5 + ox, 0, w - cw))
        y1 = int(_clamp((h - ch) * 0.5 + oy, 0, h - ch))
        return img.crop((x1, y1, x1 + cw, y1 + ch)).resize((w, h), Image.Resampling.BILINEAR)

    # ------------------------------------------------------------------
    # Thumbnail Generator
    # ------------------------------------------------------------------
    def render_thumbnail(self, storyboard: dict, out_path: Path) -> Path:
        is_short = storyboard.get("format") == "short"
        w, h = (1080, 1920) if is_short else (1280, 720)
        series_key = storyboard.get("series", "zombie")
        scfg = self.series_cfg.get(series_key, next(iter(self.series_cfg.values())))
        tmeta = storyboard.get("thumbnail", {})
        accent = _hex_to_rgb(tmeta.get("accent", scfg["accent"]))

        threat_type = tmeta.get("threat", "zombie" if series_key == "zombie" else ("ghost" if series_key == "haunted" else "shadow"))
        dummy_scene = {
            "background": tmeta.get("scene_preset", "street" if series_key == "zombie" else ("corridor" if series_key == "trapped" else ("mansion" if series_key == "haunted" else "beach"))),
            "lighting": "emergency" if series_key == "trapped" else ("storm" if series_key == "haunted" else "flashlight"),
            "weather": "rain" if series_key in {"haunted", "island"} else "fog",
            "camera": "static",
            "hud": "",
            "narration": "",
            "hide_watermark": True,
            "actors": [
                {
                    "type": "human",
                    "x": 0.25 if not is_short else 0.28,
                    "y": 0.90 if not is_short else 0.80,
                    "scale": 1.12 if not is_short else 1.30,
                    "facing": "right",
                    "pose": tmeta.get("actor_pose", "flashlight"),
                    "item": "flashlight",
                    "expression": "shock",
                },
                {
                    "type": threat_type,
                    "x": 0.77 if not is_short else 0.75,
                    "y": 0.90 if not is_short else 0.80,
                    "scale": 1.22 if not is_short else 1.46,
                    "facing": "left",
                    "pose": "shamble" if threat_type == "zombie" else "float",
                    "expression": "blank",
                },
            ],
            "props": [],
        }

        img = self.render_frame(dummy_scene, series_key, w, h, t=1.2, duration=5.0, global_seed=42)
        rgba = img.convert("RGBA")
        ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        # Bold accent frame border
        b = 14 if not is_short else 18
        d.rectangle((b // 2, b // 2, w - b // 2, h - b // 2), outline=(*accent, 235), width=b)

        headline = str(tmeta.get("headline", "SURVIVE")).upper()
        subline = str(tmeta.get("subline", scfg["short_label"])).upper()
        f_hl = _load_font("display", int((122 if not is_short else 156)))
        f_sub = _load_font("display", int((46 if not is_short else 64)))

        cy = int(h * (0.145 if not is_short else 0.165))
        d.text((w // 2, cy), headline, fill=(255, 255, 255, 255), font=f_hl, anchor="mm", stroke_width=9, stroke_fill=(0, 0, 0, 255))
        pill_top = cy + int(h * (0.100 if not is_short else 0.068))
        pill_bot = pill_top + int(h * (0.088 if not is_short else 0.060))
        sub_w = d.textlength(subline, font=f_sub)
        half_pw = min(int(w * 0.42), max(int(w * 0.24), int(sub_w * 0.5 + 48)))
        d.rounded_rectangle(
            (w // 2 - half_pw, pill_top, w // 2 + half_pw, pill_bot),
            radius=14,
            fill=(*accent, 240),
        )
        d.text((w // 2, (pill_top + pill_bot) // 2), subline, fill=(10, 12, 14, 255), font=f_sub, anchor="mm")

        final = Image.alpha_composite(rgba, ov).convert("RGB")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        final.save(out_path, format="PNG")
        return out_path
