# binary-eyes

Turn any photo into live **1s and 0s**, right in your terminal.

<p align="center"><img src="assets/demo.gif" width="90%" alt="A photo of eyes turning into 1s and 0s"></p>

The digits pop in line by line, the face appears out of the code, then the picture slowly zooms in and out.
Every character on screen is a `0` or a `1`. The face shows through because of how bright each digit is
and where digits are left out: dark parts (pupils, lashes, brows) become gaps.

## Run it

```bash
pip install -r requirements.txt
python binary_eyes.py examples/eyes.jpg            # white digits
python binary_eyes.py examples/eyes.jpg --green    # Matrix green
```

Press `Ctrl+C` to stop. Make the terminal full-screen and shrink the font (`Ctrl` + `-`) for a sharper face.
Use any photo you like: a close crop with even lighting and dark lashes or brows works best.

## Save it as a video

`binary_eyes_video.py` writes the same animation to an MP4 (needs [ffmpeg](https://ffmpeg.org/download.html) on your PATH).

```bash
python binary_eyes_video.py examples/eyes.jpg out.mp4 --cols 120 --bw                    # 1080x1920 Reels/Shorts
python binary_eyes_video.py examples/eyes.jpg out.mp4 --cols 200 --bw --size 1920x1080   # 16:9
python binary_eyes_video.py my_clip.mp4 out.mp4                                          # videos work too
```

| Option | What it does |
|---|---|
| `--cols` | digits across. More = sharper face, fewer = chunkier code |
| `--bw` | white digits (default is green) |
| `--size WxH` | output size, e.g. `1080x1350` for a 4:5 feed post |

The timings (line sweep, reveal, zoom) are plain numbers at the top of each script.

## How it works

1. Shrink the photo to a grid, one cell per digit, and read each cell's brightness (with a local contrast boost so eyes stand out from skin).
2. Cells that are too dark stay blank. The rest get a `0` or `1`, drawn as bright as the photo is there.
3. A few percent of the digits flip every frame, so the code shimmers.
4. The intro is just timing: each cell has a moment it pops in (row by row) and a moment it switches from random code to the photo.

Under 150 lines of Python each, using OpenCV, NumPy and Pillow.

## Credits

Sample photo [`examples/eyes.jpg`](examples/eyes.jpg): "Beautiful eyes" by Bess-Hamiti on [Pixabay](https://pixabay.com/en/model-fashion-girl-sexy-posing-1245558/), released under CC0 (cropped).

## License

MIT © 2026 Yeshwanth Suresh ([HseyAI](https://github.com/HseyAI))
