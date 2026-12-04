"""Generate the RD icon set with Pillow.

Run with the bundled python (Pillow is available there):

    python tools/rd_icon.py

Targets:
  res/icon.png, res/mac-icon.png, res/128x128.png, res/128x128@2x.png,
  res/64x64.png, res/32x32.png, res/icon.ico
  flutter/assets/icon.png, icon.svg, logo.png, logo_light.png, logo_dark.png
  flutter/android/app/src/main/res/mipmap-*/ic_launcher{,_round,_foreground}.png
  flutter/android/app/src/main/res/mipmap-*/ic_stat_logo.png
"""

import os
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

BRAND_TOP = (43, 108, 246)
BRAND_BOTTOM = (16, 63, 176)
BRAND_SOLID = (27, 79, 216)
WHITE = (255, 255, 255, 255)

FONT_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"
FONT_FALLBACK_BOLD = r"C:\Windows\Fonts\arialbd.ttf"

SS = 4  # supersampling factor


def font(size):
    path = FONT_BOLD if os.path.exists(FONT_BOLD) else FONT_FALLBACK_BOLD
    return ImageFont.truetype(path, size)


def gradient(size):
    img = Image.new("RGB", (1, size), BRAND_TOP)
    draw = ImageDraw.Draw(img)
    for y in range(size):
        t = y / max(size - 1, 1)
        draw.point(
            (0, y),
            fill=(
                round(BRAND_TOP[0] + (BRAND_BOTTOM[0] - BRAND_TOP[0]) * t),
                round(BRAND_TOP[1] + (BRAND_BOTTOM[1] - BRAND_TOP[1]) * t),
                round(BRAND_TOP[2] + (BRAND_BOTTOM[2] - BRAND_TOP[2]) * t),
            ),
        )
    return img.resize((size, size), Image.BILINEAR)


def _glyph_metrics(draw, char, f):
    left, top, right, bottom = draw.textbbox((0, 0), char, font=f)
    return left, top, right - left, bottom - top


def draw_monogram(img, size, color=WHITE, scale=0.52, dy=-0.01):
    """Draw "RD" as one optical block: the two glyph boxes are packed, then centered."""
    draw = ImageDraw.Draw(img)
    f = font(round(size * scale))
    r_left, r_top, r_w, r_h = _glyph_metrics(draw, "R", f)
    d_left, d_top, d_w, d_h = _glyph_metrics(draw, "D", f)
    kern = round(r_w * 0.055)
    total_w = r_w + d_w - kern
    total_h = max(r_h, d_h)
    x0 = (size - total_w) / 2
    y0 = (size - total_h) / 2 + size * dy
    draw.text(
        (x0 - r_left, y0 + (total_h - r_h) / 2 - r_top), "R", font=f, fill=color
    )
    draw.text(
        (x0 + r_w - kern - d_left, y0 + (total_h - d_h) / 2 - d_top),
        "D",
        font=f,
        fill=color,
    )


def rounded_square(size, radius_ratio=0.235):
    big = size * SS
    base = gradient(big).convert("RGBA")
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, big - 1, big - 1), radius=round(big * radius_ratio), fill=255
    )
    out = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    out.paste(base, (0, 0), mask)
    draw_monogram(out, big, WHITE, 0.50)
    return out.resize((size, size), Image.LANCZOS)


def circle(size):
    big = size * SS
    base = gradient(big).convert("RGBA")
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, big - 1, big - 1), fill=255)
    out = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    out.paste(base, (0, 0), mask)
    draw_monogram(out, big, WHITE, 0.46)
    return out.resize((size, size), Image.LANCZOS)


def foreground(size):
    big = size * SS
    out = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw_monogram(out, big, WHITE, 0.40)
    return out.resize((size, size), Image.LANCZOS)


def stat_logo(size):
    big = size * SS
    out = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw_monogram(out, big, WHITE, 0.70)
    return out.resize((size, size), Image.LANCZOS)


def wordmark(width, height, color):
    big_w, big_h = width * SS, height * SS
    out = Image.new("RGBA", (big_w, big_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(out)
    f = font(round(big_h * 0.82))
    r_left, r_top, r_w, r_h = _glyph_metrics(draw, "R", f)
    d_left, d_top, d_w, d_h = _glyph_metrics(draw, "D", f)
    kern = round(r_w * 0.055)
    total_w = r_w + d_w - kern
    total_h = max(r_h, d_h)
    x0 = (big_w - total_w) / 2
    y0 = (big_h - total_h) / 2
    draw.text((x0 - r_left, y0 + (total_h - r_h) / 2 - r_top), "R", font=f, fill=color)
    draw.text(
        (x0 + r_w - kern - d_left, y0 + (total_h - d_h) / 2 - d_top),
        "D",
        font=f,
        fill=color,
    )
    return out.resize((width, height), Image.LANCZOS)


def save(img, rel):
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path)
    print("wrote", rel, img.size, img.mode)


def write_svg(rel):
    path = os.path.join(ROOT, rel)
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">'
        '<defs><linearGradient id="rd" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#2B6CF6"/><stop offset="1" stop-color="#103FB0"/>'
        "</linearGradient></defs>"
        '<rect width="512" height="512" rx="120" fill="url(#rd)"/>'
        '<text x="256" y="256" fill="#ffffff" font-family="Segoe UI, Arial, sans-serif" '
        'font-size="210" font-weight="700" text-anchor="middle" '
        'dominant-baseline="central" letter-spacing="-12">RD</text>'
        "</svg>\n"
    )
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(svg)
    print("wrote", rel)


def main():
    save(rounded_square(1024), "res/icon.png")
    save(rounded_square(1024), "res/mac-icon.png")
    save(rounded_square(256), "res/128x128@2x.png")
    save(rounded_square(128), "res/128x128.png")
    save(rounded_square(64), "res/64x64.png")
    save(rounded_square(32), "res/32x32.png")

    rounded_square(256).save(
        os.path.join(ROOT, "res/icon.ico"),
        format="ICO",
        sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)],
    )
    print("wrote res/icon.ico")

    save(rounded_square(1024), "flutter/assets/icon.png")
    write_svg("flutter/assets/icon.svg")
    save(wordmark(600, 120, BRAND_SOLID), "flutter/assets/logo_light.png")
    save(wordmark(600, 120, WHITE), "flutter/assets/logo_dark.png")
    save(wordmark(600, 120, BRAND_SOLID), "flutter/assets/logo.png")

    densities = {
        "mdpi": (48, 108, 48, 24),
        "hdpi": (72, 162, 72, 36),
        "xhdpi": (96, 216, 96, 48),
        "xxhdpi": (144, 324, 144, 72),
        "xxxhdpi": (192, 432, 192, 96),
    }
    for name, (launcher, fg, round_, stat) in densities.items():
        base = f"flutter/android/app/src/main/res/mipmap-{name}"
        save(rounded_square(launcher), f"{base}/ic_launcher.png")
        save(circle(round_), f"{base}/ic_launcher_round.png")
        save(foreground(fg), f"{base}/ic_launcher_foreground.png")
        save(stat_logo(stat), f"{base}/ic_stat_logo.png")


if __name__ == "__main__":
    main()
