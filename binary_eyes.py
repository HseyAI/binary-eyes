"""binary-eyes: play a photo as live 1s and 0s right in your terminal.

  python binary_eyes.py examples/eyes.jpg [--green]

Digits pop in line by line, the face emerges from the code, then it zooms in and out slowly forever.
Press Ctrl+C to stop. Make the terminal full-screen (and shrink the font) for a sharper face.

Author: Yeshwanth Suresh (github.com/HseyAI) - MIT License
"""
import argparse, math, os, shutil, sys, time
import cv2
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("src")
ap.add_argument("--green", action="store_true", help="green digits instead of white")
ap.add_argument("--fps", type=int, default=24)
args = ap.parse_args()

photo = cv2.imread(args.src)
assert photo is not None, f"cannot open {args.src}"
COLS, ROWS = shutil.get_terminal_size((160, 45))
ROWS -= 1                           # keep the last line free so the terminal doesn't scroll
DARK, FLIP, LEVELS = 0.12, 0.06, 16
SWEEP, JITTER = 2.0, 0.35           # rows pop in top -> bottom; each digit up to JITTER late
REVEAL_AT, REVEAL_SPREAD, REVEAL_FADE = 2.0, 1.6, 0.4
ZOOM_AT, ZOOM, PERIOD = 4.0, 1.25, 10.0   # then zoom 1 -> ZOOM -> 1 every PERIOD seconds
FLASH = 0.15

rng = np.random.default_rng()
bits = rng.integers(0, 2, (ROWS, COLS))
appear_t = np.linspace(0, SWEEP, ROWS)[:, None] + rng.random((ROWS, COLS)) * JITTER
reveal_t = REVEAL_AT + rng.random((ROWS, COLS)) * REVEAL_SPREAD
code_b = 0.35 + rng.random((ROWS, COLS)) * 0.4
clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(6, 6))
tint = (0.25, 1.0, 0.25) if args.green else (1.0, 1.0, 1.0)
# one colour escape per brightness level; the top level is the white "fresh digit" flash
COLOR = ["\x1b[38;2;{};{};{}m".format(*(int(255 * c * (k + 1) / LEVELS) for c in tint))
         for k in range(LEVELS)] + ["\x1b[38;2;255;255;255m"]


def ease(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def face(z):
    """Zoomed photo -> per-cell brightness, letterboxed; a terminal cell is ~2x taller than wide."""
    h, w = photo.shape[:2]
    ww, wh = int(w / z), int(h / z)
    img = photo[(h - wh) // 2:(h - wh) // 2 + wh, (w - ww) // 2:(w - ww) // 2 + ww]
    aspect = COLS / (ROWS * 2)
    cw, ch = max(ww, int(wh * aspect)), max(wh, int(ww / aspect))
    canvas = np.zeros((ch, cw, 3), np.uint8)
    canvas[(ch - wh) // 2:(ch - wh) // 2 + wh, (cw - ww) // 2:(cw - ww) // 2 + ww] = img
    gray = cv2.cvtColor(cv2.resize(canvas, (COLS, ROWS), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    return cv2.normalize(clahe.apply(gray), None, 0, 1, cv2.NORM_MINMAX, cv2.CV_32F)


def frame(t):
    z = 1.0 if t < ZOOM_AT else 1 + (ZOOM - 1) * (0.5 - 0.5 * math.cos(2 * math.pi * (t - ZOOM_AT) / PERIOD))
    shown = t >= appear_t
    mix = ease((t - reveal_t) / REVEAL_FADE)
    b = np.clip(np.where(shown, code_b * (1 - mix) + face(z) * mix, 0), 0, 1)   # normalize can dip a hair below 0
    bits[rng.random((ROWS, COLS)) < FLIP] ^= 1
    level = np.minimum((b ** 0.7 * LEVELS).astype(int), LEVELS - 1)
    level[shown & (t - appear_t < FLASH)] = LEVELS                # fresh digit = white flash
    lit = b > DARK
    lines = []
    for y in range(ROWS):
        parts, last = [], -1
        for x in range(COLS):
            if not lit[y, x]:
                parts.append(" ")
                continue
            if level[y, x] != last:
                last = level[y, x]
                parts.append(COLOR[last])
            parts.append("1" if bits[y, x] else "0")
        lines.append("".join(parts))
    return "\x1b[H" + "\n".join(lines)


os.system("")                       # turns on colour/cursor codes in the classic Windows console
out = sys.stdout
out.write("\x1b[?1049h\x1b[?25l\x1b[2J")   # alternate screen, hide cursor
try:
    start = time.perf_counter()
    while True:
        t = time.perf_counter() - start
        out.write(frame(t)); out.flush()
        time.sleep(max(0, 1 / args.fps - (time.perf_counter() - start - t)))
except KeyboardInterrupt:
    pass
finally:
    out.write("\x1b[0m\x1b[?25h\x1b[?1049l"); out.flush()   # restore the terminal
