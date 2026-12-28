"""Draw the platter, rotating paper label and an independently pivoted pickup."""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps


def circle(diameter):
    mask = Image.new("L", (diameter * 3,) * 2)
    ImageDraw.Draw(mask).ellipse((0, 0, mask.width - 1, mask.height - 1), fill=255)
    return mask.resize((diameter,) * 2, Image.Resampling.LANCZOS)


def pressing(r):
    """The highlight from the light source stays still as the record turns."""
    axis = (np.arange(-r, r, dtype=np.float32) + 0.5) / r
    x, y = axis[None, :], axis[:, None]
    radius = np.hypot(x, y)
    theta = np.arctan2(y, x)
    reflection = (np.cos(theta + 1.04) ** 20 * 48 +
                  np.cos(theta + 0.78) ** 56 * 24 +
                  np.cos(theta - 0.69) ** 16 * 16)
    bands = 0.82 + 0.12 * np.sin(107 * radius) + 0.06 * np.sin(288 * radius)
    grooves = np.cos(2 * np.pi * (radius * 100 + 0.08 * np.sin(162 * radius)))
    value = 16 + (reflection + 6) * bands + (3.5 + reflection * 0.13) * grooves
    for gap in (0.746, 0.829, 0.91, 0.971):
        value[abs(radius - gap) < 0.005] *= 0.5
    value = np.where(radius < 0.692, 8 + 0.45 * reflection, value)
    value = np.where(radius > 0.976, 6 + reflection * 0.17, value)
    sheen = 0.6 - 0.4 * np.sin(theta + 0.3)
    for ridge, intensity, width in ((0.996, 128, .0024), (0.981, 92, .002),
                                    (0.696, 48, .002), (0.672, 98, .0019)):
        value += intensity * sheen * np.exp(-((radius - ridge) / width) ** 2)
    rgb = np.stack([value * .94, value, value * 1.07 + 2], axis=-1)
    return Image.fromarray(rgb.clip(0, 255).astype("uint8"))


def pickup(scale):
    """Local coordinates in a 1080p layout, with the bearing as rotation origin."""
    geometry = (172, 100, 244, 548)
    px, py, width, height = geometry
    factor = 3
    art = Image.new("RGBA", (width * factor, height * factor))
    pen = ImageDraw.Draw(art)

    def point(x, y):
        return round((px + x) * factor), round((py + y) * factor)

    def box(x, y, w, h, fill, radius=2):
        pen.rounded_rectangle((*point(x, y), *point(x + w, y + h)), radius * factor, fill)

    def disc(x, y, r, color):
        pen.ellipse((*point(x - r, y - r), *point(x + r, y + r)), fill=color)

    def path(points, width, color):
        pen.line([point(x, y) for x, y in points], color, round(width * factor), joint="curve")

    # Counterweight, anodised cartridge, polished curved shaft.
    box(-18, -75, 36, 51, "#10141a", 5)
    for offset, color in ((-14, "#495057"), (-11, "#93979b"), (-8, "#30363c"), (13, "#42474a")):
        box(offset, -72, 3, 43, color)
    for y in range(-66, -43, 4):
        box(-18, y, 36, 1, "#111418")
    for offset, thick, color in ((0, 16, "#0b1016"), (0, 13, "#585c61"),
                                 (-1, 10, "#b3b1a9"), (-2, 6, "#e0ded6"),
                                 (-3, 2, "#fffdf0"), (4, 2, "#40454b")):
        path([(offset, 0), (offset, 304), (offset - 1, 317),
              (offset - 5, 331), (offset - 28, 377)], thick, color)
    for size, color in ((45, "#101319"), (42, "#777c80"), (40, "#282b30"),
                        (36, "#0e1015"), (32, "#3b4149"), (30, "#a2a09d"),
                        (28, "#181b20"), (24, "#0d1014"), (21, "#313338")):
        disc(0, 0, size, color)
    pen.arc((*point(-37, -37), *point(37, 37)), 165, 295, "#e2e2d9", 5)
    box(-12, -36, 24, 90, "#11151a", 6)
    box(-9, -30, 4, 79, "#55595a")
    box(-11, 39, 22, 5, "#caa57d")
    disc(0, 0, 8, "#787979")
    disc(0, 0, 5.6, "#24252a")
    path([(-3, 2), (3, -2)], 1.8, "#93918c")
    head = [(-20, 355), (-43, 404)]
    path(head, 29, "#080a10")
    path(head, 24, "#414044")
    path([(-25, 353), (-48, 402)], 5, "#86827c")
    path([(-17, 358), (-40, 407)], 15, "#1e2228")
    path([(-43, 403), (-47, 412)], 21, "#cd5f38")
    for x, y in ((-24, 365), (-36, 391)):
        disc(x, y, 2.8, "#a6a6a0")
        disc(x, y, 1.4, "#151619")
    path([(-17, 381), (9, 394), (20, 394)], 3, "#bebdbb")
    # Filter premultiplied edges, including the shadow, before rotation.
    art = art.resize((round(width * scale), round(height * scale)), Image.Resampling.LANCZOS)
    shadow = Image.new("RGBA", art.size)
    shadow.putalpha(art.getchannel("A").filter(ImageFilter.GaussianBlur(5 * scale))
                    .point(lambda a: a * .64))
    plate = Image.new("RGBA", art.size)
    plate.paste(shadow, (round(6 * scale), round(11 * scale)))
    plate.alpha_composite(art)
    return plate.convert("RGBa"), (round(px * scale), round(py * scale))


class Vinyl:
    def __init__(self, base, cover, scale):
        self.x, self.y, r = (round(v * scale) for v in (458, 430, 320))
        xy = (self.x - r, self.y - r)
        size = 2 * r
        drop = Image.new("L", base.size)
        outer = circle(size)
        drop.paste(outer, (xy[0] + round(6 * scale), xy[1] + round(21 * scale)))
        base.paste((0, 0, 0), (0, 0, *base.size),
                   drop.filter(ImageFilter.GaussianBlur(25 * scale)).point(lambda v: .69 * v))
        base.paste(pressing(r), xy, outer)
        self.radius = round(.661 * r)
        diameter = self.radius * 2
        # Bleed beyond the crop so that even bilinear edge samples contain art.
        self.cover = ImageOps.fit(cover, (diameter + 4,) * 2, Image.Resampling.LANCZOS)
        self.mask = circle(diameter)
        self.arm, self.pivot = pickup(scale)
        self.mount = (self.x + round(1.025 * r) - self.pivot[0],
                      self.y - round(.945 * r) - self.pivot[1])
        self.pin = max(4, round(8 * scale))

    def paint(self, frame, turns, progress):
        paper = self.cover.rotate(-360 * (turns % 1), resample=Image.Resampling.BILINEAR)
        d = self.radius
        frame.paste(paper.crop((2, 2, 2 + 2 * d, 2 + 2 * d)), (self.x - d, self.y - d), self.mask)
        pen = ImageDraw.Draw(frame)
        for radius, color in ((self.pin, "#13181c"), (.75 * self.pin, "#dbd5c2"),
                              (.46 * self.pin, "#696868")):
            pen.ellipse((self.x - radius, self.y - radius, self.x + radius, self.y + radius), color)
        arm = self.arm.rotate(-10.5 * progress, resample=Image.Resampling.BILINEAR,
                              center=self.pivot).convert("RGBA")
        frame.paste(arm, self.mount, arm)
