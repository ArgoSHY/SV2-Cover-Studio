"""Frame composition in 1920 × 1080 design coordinates."""
from __future__ import annotations

from bisect import bisect_right
from functools import lru_cache
from math import sin
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFilter, ImageFont, ImageOps

from .vinyl import Vinyl


def palette(bg, bounds, scale):
    """Choose one stable pair of inks per region, after masking the photo."""
    patch = bg.crop(tuple(round(n * scale) for n in bounds))
    light = patch.convert("L").resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))
    if light > 144:
        return (17, 29, 47), (133, 49, 18)
    return (255, 253, 248), (255, 196, 136)


def smooth(value):
    t = min(1., max(0., value))
    return t * t * (3 - 2 * t)


def picture(path):
    with Image.open(path) as opened:
        image = ImageOps.exif_transpose(opened).convert("RGBA")
        paper = Image.new("RGB", image.size, "#10161f")
        paper.paste(image, mask=image.getchannel("A"))
        return paper


def backdrop(image, size, blur, color, opacity):
    fitted = ImageOps.fit(image, size, Image.Resampling.LANCZOS)
    if blur:
        fitted = fitted.filter(ImageFilter.GaussianBlur(blur * size[1] / 1080))
    return Image.blend(fitted, Image.new("RGB", size, ImageColor.getrgb(color)), opacity)


def system_font():
    windows = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    for file in (windows / "NotoSansSC-VF.ttf", windows / "msyh.ttc",
                 Path("/System/Library/Fonts/PingFang.ttc"),
                 Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
                 Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")):
        if file.is_file():
            return file
    raise ValueError("找不到可用字体，请指定 --font 和 --translation-font")


@lru_cache(maxsize=32)
def font(file, size, weight):
    face = ImageFont.truetype(str(file), size)
    if file.name.lower() == "notosanssc-vf.ttf":
        face.set_variation_by_axes([weight])
    return face


def wrap(text, face, width):
    lines = []
    while text:
        if face.getlength(text) <= width:
            lines.append(text)
            break
        a, b = 1, len(text)
        while a + 1 < b:
            middle = (a + b) // 2
            if face.getlength(text[:middle]) <= width:
                a = middle
            else:
                b = middle
        # Prefer word boundaries, and keep closing punctuation with the word.
        split = text.rfind(" ", a // 2, a + 1)
        if split > 0:
            a = split
        while a > 1 and text[a] in "，。！？、…）』」】,.?!":
            a -= 1
        lines.append(text[:a].rstrip())
        text = text[a:].lstrip()
    return lines


def lettering(text, file, size, weight, width, rows=1):
    """Pre-render a tightly bounded alpha mask with word/CJK wrapping."""
    if not text:
        return None
    while size >= 8:
        face = font(file, size, weight)
        parts = wrap(text, face, width)
        if len(parts) <= rows:
            break
        size -= max(1, size // 12)
    else:
        raise ValueError(f"文字过长，请拆分：{text[:30]}")
    spacing = round(size * .29)
    value = "\n".join(parts)
    draw = ImageDraw.Draw(Image.new("L", (1, 1)))
    x, y, right, bottom = draw.multiline_textbbox((0, 0), value, font=face, spacing=spacing)
    mask = Image.new("L", (right - x + 2, bottom - y + 2))
    ImageDraw.Draw(mask).multiline_text((1 - x, 1 - y), value, fill=255, font=face, spacing=spacing)
    return mask


def ink(image, mask, x, y, color, alpha, *, fade_edges=False):
    """Anchor the glyph mask at its left edge and vertical center."""
    x, y = round(x), round(y - mask.height / 2)
    bounds = x, y, x + mask.width, y + mask.height
    # Long wrapped translations must fade before reaching the waveform.
    if fade_edges:
        s = image.height / 1080
        if y < 55 * s or bounds[-1] > 888 * s:
            ys = np.arange(y, bounds[-1]) / s
            fade = np.clip((451 - np.abs(ys - 471)) / 34, 0, 1)
            mask = Image.fromarray((np.asarray(mask) * fade[:, None]).astype("uint8"))
    image.paste(color, bounds, mask if alpha >= 1 else mask.point(lambda v: v * alpha))


def playhead(times, t):
    """Fractional line index. Short cues compress both halves of their slide."""
    current = bisect_right(times, t) - 1
    if current < 0:
        return 0.
    for i in (current, current + 1):
        if not 0 < i < len(times):
            continue
        before = min(.26, (times[i] - times[i - 1]) * .45)
        after = min(.26, (times[i + 1] - times[i]) * .45) if i + 1 < len(times) else .26
        if times[i] - before <= t < times[i] + after:
            return i - 1 + smooth((t - times[i] + before) / (before + after))
    return float(current)


class Lyrics:
    def __init__(self, lines, scale, main, sub, colors):
        self.scale = scale
        self.normal, self.accent = colors
        self.times = [line.time for line in lines]
        self.rows, self.centers = [], []
        edge = 0
        for line in lines:
            first = lettering(line.text, main, round(56 * scale), 660, 817 * scale, 3)
            second = lettering(line.translation, sub, round(35 * scale), 450, 817 * scale, 3)
            height = first.height if first else 0
            if second:
                height += 18 * scale + second.height
            height = max((166 if second else 126) * scale, height + 58 * scale)
            self.centers.append(edge + height / 2)
            edge += height
            self.rows.append((first, second))

    def paint(self, frame, t, level):
        s = self.scale
        head = playhead(self.times, t)
        index = int(head)
        center = self.centers[index]
        if index + 1 < len(self.rows):
            center += (head - index) * (self.centers[index + 1] - center)
        for i in range(max(0, index - 4), min(len(self.rows), index + 6)):
            y = 471 * s + self.centers[i] - center
            strength = max(0., 1 - abs(i - head))
            edge = abs(y / s - 471)
            fade = smooth((438 - edge) / 203)
            if fade <= 0:
                continue
            x = 971 * s
            first, second = self.rows[i]
            if not first:
                dots = ImageDraw.Draw(frame, "RGBA")
                for j in range(3):
                    radius = s * (5 + strength * (1.4 + 1.4 * sin(t * 5 - j * 1.6)))
                    cx = x + (8 + j * 28) * s
                    dots.ellipse((cx - radius, y - radius, cx + radius, y + radius),
                                 (*self.accent, round(255 * fade * (.42 + .58 * strength))))
                continue
            zoom = .76 + .24 * strength
            alpha = fade * (.62 + .38 * strength)
            masks = []
            for m in (first, second):
                if m:
                    masks.append(m if zoom == 1 else m.resize(
                        (max(1, round(m.width * zoom)), max(1, round(m.height * zoom))),
                        Image.Resampling.BILINEAR))
            mid = y - ((masks[1].height + 18 * s * zoom) / 2 if second else 0)
            ink(frame, masks[0], x, mid, self.normal, alpha, fade_edges=True)
            if second:
                sub_y = y + (masks[0].height + 18 * s * zoom) / 2
                color = tuple(round(a + (b - a) * strength) for a, b in zip(self.normal, self.accent))
                ink(frame, masks[1], x, sub_y, color, alpha * (.75 + .25 * strength), fade_edges=True)
            if strength > .5:
                bars = ImageDraw.Draw(frame, "RGBA")
                for j, shift in enumerate((0, 1.4, 3.1, 4.5)):
                    length = (4 + (9 + 9 * sin(shift + t * 8)) * level) * s
                    bx = x - (54 - j * 10) * s
                    bars.rounded_rectangle((bx, mid - length, bx + 5 * s, mid + length),
                                           2.5 * s, (*self.accent, round(255 * smooth(2 * strength - 1))))


def clock(seconds):
    minutes, seconds = divmod(int(seconds), 60)
    return f"{minutes:02d}:{seconds:02d}"


class Scene:
    def __init__(self, cfg, lines, duration, levels):
        self.size = cfg.height * 16 // 9, cfg.height
        self.s = s = cfg.height / 1080
        self.time = duration
        self.period = cfg.period
        main = cfg.font or system_font()
        sub = cfg.translation_font or main
        cover = picture(cfg.cover)
        bg = picture(cfg.background) if cfg.background else cover
        self.base = backdrop(bg, self.size, cfg.blur, cfg.mask_color, cfg.mask_opacity)
        lyric_inks = palette(self.base, (950, 100, 1790, 850), s)
        label_ink, _ = palette(self.base, (110, 775, 806, 910), s)
        self.normal, self.accent = palette(self.base, (100, 948, 1820, 1018), s)
        self.record = Vinyl(self.base, cover, s)
        self.lyrics = Lyrics(lines, s, main, sub, lyric_inks)
        for text, size, weight, y, alpha in (
            (cfg.title, 52, 680, 817 if cfg.artist else 838, 1), (cfg.artist, 29, 450, 879, .80)
        ):
            if text:
                mask = lettering(text, main if weight > 600 else sub, round(size * s),
                                 weight, 702 * s)
                ink(self.base, mask, self.record.x - mask.width / 2, y * s, label_ink, alpha)
        self.timer_font = sub
        self.levels = np.clip(levels / max(float(np.percentile(levels, 99)), 1.e-6), 0, 1)
        self.track = self.waveform()
        self.elapsed = None
        stamp = self.timestamp(duration)
        ink(self.base, stamp, 1820 * s - stamp.width, 983 * s, self.normal, .91)

    def timestamp(self, t):
        return lettering(clock(t), self.timer_font, round(26 * self.s), 520, 118 * self.s)

    def waveform(self):
        # Let transients stand out even on a compressed master. Only the
        # graphic uses this curve. The input for the AAC encoder is untouched.
        s = self.s * 3
        wave = Image.new("L", (round(1460 * s), round(64 * s)))
        pen = ImageDraw.Draw(wave)
        count = 244
        profile = []
        for i in range(count):
            left, right = i * len(self.levels) // count, (i + 1) * len(self.levels) // count
            profile.append(self.levels[left:max(left + 1, right)].mean())
        high = max(float(np.percentile(profile, 97)), 1.e-6)
        for i, peak in enumerate(profile):
            x = (i + .5) * wave.width / count
            span = s * (1.6 + 23 * min(1.2, (peak / high) ** 3))
            pen.rounded_rectangle((x - 1.3 * s, wave.height / 2 - span,
                                   x + 1.3 * s, wave.height / 2 + span),
                                  radius=1.3 * s, fill=255)
        s = self.s
        wave = wave.resize((round(1460 * s), round(64 * s)), Image.Resampling.LANCZOS)
        ink(self.base, wave, 230 * s, 983 * s, self.normal, .38)
        return wave

    def frame(self, t):
        progress = t / self.time
        image = self.base.copy()
        self.record.paint(image, t / self.period, progress)
        sample = min(len(self.levels) - 1, int(t * 100))
        level = self.levels[max(0, sample - 4):sample + 5].mean()
        self.lyrics.paint(image, t, level)
        s = self.s
        if self.elapsed != int(t):
            self.elapsed = int(t)
            self.counter = self.timestamp(t)
        ink(image, self.counter, 100 * s, 983 * s, self.normal, .94)
        played = round(progress * self.track.width)
        if played:
            ink(image, self.track.crop((0, 0, played, self.track.height)),
                230 * s, 983 * s, self.accent, 1)
        x = 230 * s + played
        ImageDraw.Draw(image).rounded_rectangle((x - 2 * s, 952 * s, x + 2 * s, 1014 * s),
                                                2 * s, self.normal)
        return image
