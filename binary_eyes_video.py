"""binary-eyes: turn a photo or a video into a 1s-and-0s clip, saved as an MP4 (needs ffmpeg).

  python binary_eyes_video.py examples/eyes.jpg out.mp4 --cols 120 [--bw] [--size 1080x1350]
  python binary_eyes_video.py clip.mp4 out.mp4

Photo mode makes a 12 s clip: digits pop in line by line, the face emerges from the code,
then a slow zoom in and a slight zoom back out. Default size is 1080x1920 (Reels/Shorts).

Author: Yeshwanth Suresh (github.com/HseyAI) - MIT License
"""
import argparse, os, subprocess, tempfile
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("dst")
ap.add_argument("--cols", type=int, default=90, help="digits across; higher = sharper face")
ap.add_argument("--bw", action="store_true", help="white digits instead of green")
ap.add_argument("--size", default="1080x1920", help="output WxH, e.g. 1080x1350 for LinkedIn")
args = ap.parse_args()

OUT_W, OUT_H = (int(v) for v in args.size.lower().split("x"))
FPS = 30
CELL = OUT_W // args.cols
COLS, ROWS = args.cols, OUT_H // CELL
DARK = 0.12                         # below this brightness the cell stays black
FLIP = 0.06                         # share of digits that change each frame (the shimmer)
# photo timeline (seconds)
SWEEP, JITTER = 2.5, 0.35           # rows pop in top -> bottom over SWEEP; each digit up to JITTER late
REVEAL_AT, REVEAL_SPREAD, REVEAL_FADE = 2.5, 1.6, 0.4   # face emerges cell by cell in random order
ZOOM_AT, PHOTO_SECONDS = 4.5, 12
ZOOM, ZOOM_BACK = 1.25, 0.35        # peak zoom (both eyes must still fit); then give back 35% of it
FLASH = 0.15                        # a digit glows white for this long when it pops in
BASE = np.array([255, 255, 255] if args.bw else [60, 255, 0], np.float32)   # BGR
PEAK = np.array([255, 255, 255] if args.bw else [220, 255, 220], np.float32)

def mono_font(size):
    for name in ("consolab.ttf", "DejaVuSansMono-Bold.ttf", "Menlo.ttc", "Courier New Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


font = mono_font(int(CELL * 1.05))
masks = []
for ch in "01":                     # draw each digit once; frames are then pure array indexing
    im = Image.new("L", (CELL, CELL), 0)
    ImageDraw.Draw(im).text((CELL / 2, CELL / 2), ch, fill=255, font=font, anchor="mm")
    masks.append(np.asarray(im, np.float32) / 255)
masks = np.stack(masks)
clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(6, 6))
rng = np.random.default_rng(7)
bits = rng.integers(0, 2, (ROWS, COLS))
appear_t = np.linspace(0, SWEEP, ROWS)[:, None] + rng.random((ROWS, COLS)) * JITTER
reveal_t = REVEAL_AT + rng.random((ROWS, COLS)) * REVEAL_SPREAD
code_b = 0.35 + rng.random((ROWS, COLS)) * 0.4      # brightness of the plain code before the face shows


def ease(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def brightness(frame):
    """BGR frame -> per-cell brightness 0..1, letterboxed into the output's shape."""
    h, w = frame.shape[:2]
    aspect = COLS / ROWS
    cw, ch = max(w, int(h * aspect)), max(h, int(w / aspect))
    canvas = np.zeros((ch, cw, 3), np.uint8)
    canvas[(ch - h) // 2:(ch - h) // 2 + h, (cw - w) // 2:(cw - w) // 2 + w] = frame
    gray = cv2.cvtColor(cv2.resize(canvas, (COLS, ROWS), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    b = cv2.normalize(clahe.apply(gray), None, 0, 1, cv2.NORM_MINMAX, cv2.CV_32F)
    return np.clip(b, 0, 1)                                       # normalize can dip a hair below 0


def to_digits(b, flash=None):
    """Per-cell brightness (and optional per-cell white flash 0..1) -> one image of digits."""
    bits[rng.random((ROWS, COLS)) < FLIP] ^= 1
    glyph = masks[bits] * (b > DARK)[..., None, None]
    img = glyph.transpose(0, 2, 1, 3).reshape(ROWS * CELL, COLS * CELL)
    up = lambda a: np.repeat(np.repeat(a, CELL, 0), CELL, 1)
    lum = up(b ** 0.7)                                            # lift mid-tones so skin isn't muddy grey
    glow = lum ** 4 if flash is None else np.maximum(lum ** 4, up(flash))
    color = BASE + (PEAK - BASE) * glow[..., None]                # brightest spots (and fresh digits) glow
    return (img[..., None] * np.maximum(lum, glow)[..., None] * color).clip(0, 255).astype(np.uint8)


def zoom_at(t):
    if t < ZOOM_AT:
        return 1.0
    p = (t - ZOOM_AT) / (PHOTO_SECONDS - ZOOM_AT)
    peak = ZOOM - 1
    return 1 + peak * (ease(p / 0.7) if p < 0.7 else 1 - ZOOM_BACK * ease((p - 0.7) / 0.3))


def zoom(img, z):
    h, w = img.shape[:2]
    ww, wh = int(w / z), int(h / z)
    x0, y0 = (w - ww) // 2, (h - wh) // 2
    return cv2.resize(img[y0:y0 + wh, x0:x0 + ww], (w, h), interpolation=cv2.INTER_CUBIC)


def photo_clip(photo):
    for i in range(FPS * PHOTO_SECONDS):
        t = i / FPS
        face = brightness(zoom(photo, zoom_at(t)))
        shown = (t >= appear_t)
        mix = ease((t - reveal_t) / REVEAL_FADE)                  # 0 = plain code, 1 = face
        b = np.where(shown, code_b * (1 - mix) + face * mix, 0).astype(np.float32)
        flash = np.where(shown, 1 - np.clip((t - appear_t) / FLASH, 0, 1), 0).astype(np.float32)
        yield to_digits(b, flash)


def video_clip(path):
    cap = cv2.VideoCapture(path)
    assert cap.isOpened(), f"cannot open {path}"
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        yield to_digits(brightness(frame))
    cap.release()


photo = cv2.imread(args.src)
fps = FPS if photo is not None else (cv2.VideoCapture(args.src).get(cv2.CAP_PROP_FPS) or FPS)
tmp = os.path.join(tempfile.gettempdir(), "matrix_tmp.avi")
out = cv2.VideoWriter(tmp, cv2.VideoWriter_fourcc(*"MJPG"), fps, (COLS * CELL, ROWS * CELL))
n = 0
for img in (photo_clip(photo) if photo is not None else video_clip(args.src)):
    out.write(img); n += 1
out.release()
assert n > 0, "no frames read"

subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-i", args.src, "-map", "0:v", "-map", "1:a?",
                "-vf", f"scale={OUT_W}:{OUT_H}", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-shortest", args.dst], check=True)
os.remove(tmp)
print(f"done: {n} frames -> {args.dst}  ({COLS}x{ROWS} digits)")
