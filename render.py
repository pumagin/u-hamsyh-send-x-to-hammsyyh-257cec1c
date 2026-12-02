#!/usr/bin/env python3
"""Render sendx.mp4: a 10s, 1920x1080, 30fps animated video recommending
people follow @hammsyyh_ for AI agents, Web3 and crypto insights.

Frames are drawn fresh with PIL (real motion every frame: sliding text,
growing underline, staggered chips, drifting particles, progress bar),
then encoded with ffmpeg (libx264, yuv420p). Deterministic: same output
for the same run.
"""
import math
import os
import random
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080
FPS = 30
DURATION = 10
N_FRAMES = FPS * DURATION
FRAMES_DIR = "/tmp/sendx-frames"
OUT_MP4 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sendx.mp4")

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

BG_TOP = (10, 16, 34)
BG_BOTTOM = (24, 38, 74)
GOLD = (255, 201, 60)
CYAN = (86, 214, 255)
WHITE = (245, 247, 255)
MUTED = (168, 182, 214)
CHIP_BG = (28, 48, 88)


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def ease_out_cubic(x):
    return 1.0 - (1.0 - clamp(x)) ** 3


def ease_in_out(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def make_background():
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / (H - 1)
        r = int(BG_TOP[0] + (BG_BOTTOM[0] - BG_TOP[0]) * t)
        g = int(BG_TOP[1] + (BG_BOTTOM[1] - BG_TOP[1]) * t)
        b = int(BG_TOP[2] + (BG_BOTTOM[2] - BG_TOP[2]) * t)
        d.line([(0, y), (W, y)], fill=(r, g, b))
    return img


def make_particles():
    rng = random.Random(20261201)
    pts = []
    for _ in range(70):
        pts.append(
            (
                rng.uniform(0, W),
                rng.uniform(0, H),
                rng.uniform(1.5, 4.5),  # radius
                rng.uniform(0.05, 0.16),  # alpha
                rng.uniform(4, 18),  # drift px/s
            )
        )
    return pts


def font(path, size):
    return ImageFont.truetype(path, size)


def text_size(draw, text, fnt):
    box = draw.textbbox((0, 0), text, font=fnt)
    return box[2] - box[0], box[3] - box[1]


def draw_centered(layer, y, text, fnt, fill, alpha=255):
    d = ImageDraw.Draw(layer)
    w, h = text_size(d, text, fnt)
    d.text(((W - w) / 2, y), text, font=fnt, fill=fill + (alpha,))
    return w, h


def draw_chip(layer, cx, cy, label, fnt, alpha):
    d = ImageDraw.Draw(layer)
    tw, th = text_size(d, label, fnt)
    pad_x, pad_y = 34, 20
    x0, y0 = cx - tw / 2 - pad_x, cy - th / 2 - pad_y
    x1, y1 = cx + tw / 2 + pad_x, cy + th / 2 + pad_y
    d.rounded_rectangle([x0, y0, x1, y1], radius=34,
                        fill=CHIP_BG + (alpha,),
                        outline=CYAN + (alpha,), width=3)
    d.text((cx - tw / 2, cy - th / 2), label, font=fnt,
           fill=WHITE + (alpha,))


def render_frame(f, bg, particles):
    t = f / FPS
    base = bg.copy().convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    # Drifting particles.
    for (x, y, r, a, speed) in particles:
        px = (x + speed * t) % W
        py = y + 14 * math.sin(t * 0.7 + x * 0.01)
        d.ellipse([px - r, py - r, px + r, py + r],
                  fill=(140, 190, 255, int(255 * a)))

    # Phase A: 0 - 3s, big handle reveal.
    a_in = ease_out_cubic(t / 0.8)
    a_out = 1.0 - ease_in_out((t - 2.6) / 0.4) if t > 2.6 else 1.0
    a_alpha = int(255 * clamp(a_in) * clamp(a_out))
    if a_alpha > 0:
        slide = int(60 * (1 - ease_out_cubic(t / 0.8)))
        draw_centered(layer, 300 + slide, "F O L L O W",
                      font(FONT_BOLD, 64), CYAN, a_alpha)
        draw_centered(layer, 430 + slide, "@hammsyyh_",
                      font(FONT_BOLD, 170), GOLD, a_alpha)
        # Growing underline under the handle.
        uw = int(760 * ease_out_cubic((t - 0.4) / 0.8))
        d.rectangle([(W - uw) / 2, 660 + slide, (W + uw) / 2, 672 + slide],
                    fill=CYAN + (a_alpha,))
        draw_centered(layer, 720 + slide,
                      "AI agents  ·  Web3  ·  Crypto insights",
                      font(FONT_REG, 54), MUTED, a_alpha)

    # Phase B: 3 - 6.5s, topic chips. Fades out as the end card fades in.
    b_fade = 1.0 - ease_in_out((t - 6.5) / 0.6) if t >= 6.5 else 1.0
    if t >= 3.0 and b_fade > 0:
        b_alpha = int(255 * clamp(ease_out_cubic((t - 3.0) / 0.5)) * b_fade)
        draw_centered(layer, 180, "@hammsyyh_", font(FONT_BOLD, 96),
                      GOLD, b_alpha)
        chips = ["✓  AI agents", "✓  Web3", "✓  Crypto insights"]
        chip_y = 430
        for i, label in enumerate(chips):
            start = 3.2 + i * 0.7
            p = ease_out_cubic((t - start) / 0.5)
            if p > 0:
                off = int(50 * (1 - p))
                draw_chip(layer, W // 2, chip_y + off, label,
                          font(FONT_BOLD, 58), int(255 * p * b_fade))
            chip_y += 130
        if t >= 5.2:
            s_alpha = int(255 * clamp(ease_out_cubic((t - 5.2) / 0.5)) * b_fade)
            draw_centered(layer, 830, "insights that cut through the noise",
                          font(FONT_REG, 52), MUTED, s_alpha)

    # Phase C: 6.5 - 10s, end card.
    if t >= 6.5:
        c = ease_in_out((t - 6.5) / 0.6)
        card = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        cd = ImageDraw.Draw(card)
        draw_centered(card, 330, "Signal, not noise.",
                      font(FONT_BOLD, 120), WHITE, 255)
        draw_centered(card, 520, "Follow @hammsyyh_",
                      font(FONT_BOLD, 88), GOLD, 255)
        draw_centered(card, 680, "#AI   #AIAgents   #Web3   #Crypto",
                      font(FONT_REG, 52), CYAN, 255)
        base = Image.blend(base, Image.alpha_composite(base, card),
                           c) if c < 1 else Image.alpha_composite(base, card)

    # Progress bar (whole video).
    prog = t / DURATION
    d.rectangle([0, H - 14, int(W * prog), H], fill=GOLD + (255,))

    return Image.alpha_composite(base, layer).convert("RGB")


def main():
    os.makedirs(FRAMES_DIR, exist_ok=True)
    bg = make_background()
    particles = make_particles()
    for f in range(N_FRAMES):
        frame = render_frame(f, bg, particles)
        frame.save(os.path.join(FRAMES_DIR, f"frame_{f:04d}.png"))
        if f % 60 == 0:
            print(f"frame {f}/{N_FRAMES}", flush=True)
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-framerate", str(FPS), "-i",
        os.path.join(FRAMES_DIR, "frame_%04d.png"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
        "-movflags", "+faststart", OUT_MP4,
    ]
    subprocess.run(cmd, check=True)
    print("wrote", OUT_MP4)


if __name__ == "__main__":
    main()
