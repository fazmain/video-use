"""Subtitles, burnt into the picture from a plain .srt, so that anyone can change a word: only the segments whose words changed are rendered again.

film.json: "words": {"file": "edit/subtitles.srt", "size": 48, "y": 0.88, "font": "/path/to/Font.otf", "fade": 0.18,
                     "dark": [[21.9, 26.3]]}     all but the file are optional
size is the height of the letters' line in 1080 terms, y the middle of the block. Break lines in the .srt where they read best: two at most.
Between the times in "dark" the letters are dark: for snow, paper and white screens.
Leave "words" out of film.json for a film without subtitles.
"""
import functools
import hashlib
import json
import re
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONTS = ["/usr/share/fonts/opentype/inter/Inter-Medium.otf", "/System/Library/Fonts/HelveticaNeue.ttc", "C:/Windows/Fonts/segoeui.ttf",
         "/usr/share/fonts/truetype/noto/NotoSans-Medium.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]


def read(path):
    """[(from, to, text)] in seconds"""
    out = []
    for block in re.split(r"\n\s*\n", Path(path).read_text(encoding="utf-8-sig").replace("\r", "").strip()):
        rows = block.split("\n")
        at = next((i for i, r in enumerate(rows) if "-->" in r), None)
        if at is not None:
            a, b = (sum(float(x) * k for x, k in zip(t.strip().split()[0].replace(",", ".").split(":"), (3600, 60, 1))) for t in rows[at].split("-->"))
            out.append((a, b, "\n".join(r.strip() for r in rows[at + 1:] if r.strip())))
    return out


class Words:
    def __init__(self, film, root, h, w):
        self.how = film.get("words") or {}
        self.lines = read(Path(root) / self.how["file"]) if self.how else []
        self.fps, self.h, self.w = film["fps"], h, w

    def mark(self, x, y):
        """changes when anything between these frames does"""
        mine = [s for s in self.lines if s[0] * self.fps < y and s[1] * self.fps > x]
        return hashlib.md5((json.dumps([mine, self.how], sort_keys=True) + Path(__file__).read_text()).encode()).hexdigest()[:12] if mine else ""

    @functools.lru_cache(8)
    def plate(self, text):
        """(letters, shadow) over the whole frame, 0-1"""
        s = self.h / 1080
        size = self.how.get("size", 48) * s
        name = self.how.get("font") or next((f for f in FONTS if Path(f).is_file()), None)
        font = ImageFont.truetype(name, size) if name else ImageFont.load_default(size)
        im = Image.new("L", (self.w, self.h))
        d = ImageDraw.Draw(im)
        box = d.multiline_textbbox((0, 0), text, font=font, spacing=size * .3, align="center")
        if box[2] - box[0] > self.w * .9:
            raise ValueError(f"this subtitle is too wide for the picture: {text!r}")
        d.multiline_text((self.w / 2, self.h * self.how.get("y", .88)), text, 255, font=font, anchor="mm", spacing=size * .3, align="center")
        a = np.asarray(im, np.float32) / 255
        dark = np.maximum(cv2.GaussianBlur(a, (0, 0), 16 * s) * 2.4, cv2.GaussianBlur(a, (0, 0), 2.5 * s) * 1.1)     # readable on snow and on night
        return a[..., None], np.clip(dark, 0, .74)[..., None]

    def draw(self, f, i):
        t = (i + .5) / self.fps
        for a, b, text in self.lines:
            if a <= t < b and text:
                fade = self.how.get("fade", .18)
                k = min(1., (t - a) / fade, (b - t) / fade) if fade else 1.
                ink, dark = self.plate(text)
                night = any(p <= (a + b) / 2 < q for p, q in self.how.get("dark", []))
                f = f + (np.array([225, 240, 248], np.float32) - f) * dark * k * .55 if night else f * (1 - dark * k)
                f = f + (np.array([26, 34, 44] if night else [238, 243, 245], np.float32) - f) * ink * k * .96
        return f
