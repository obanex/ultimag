#!/usr/bin/env python3
"""Draw an UltiMag cover poster (1800x1200 JPEG) with Pillow.

Same design as the remade posters: dark blue background, the round logo and ULTI|MAG wordmark,
a section tag, the headline, the author, and on the right a photo in a blue-tinted circle
(or the logo when there is no photo).

Usage: python3 tools/poster.py out.jpg "Titre" "Section" ["Auteur"] [photo.jpg]
"""
import re
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
LOGO = HERE.parent / 'images' / 'logo.png'
W, H = 1800, 1200
NAVY, BLUE, MID, SOFT = (10, 22, 56), (32, 83, 214), (19, 52, 143), (201, 215, 255)
CX, CY, R = 1370, 590, 360  # photo circle


def font(name, size, weight, opsz=None):
    f = ImageFont.truetype(str(HERE / 'fonts' / name), size)
    axes = {'BricolageGrotesque.ttf': [opsz or 96, weight, 100], 'Inter.ttf': [opsz or 32, weight]}[name]
    f.set_variation_by_axes(axes)
    return f


def lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def background():
    # Radial glow centred behind the photo: blue -> mid blue -> navy (drawn small, then scaled up).
    k = 4
    small = Image.new('RGB', (W // k, H // k), NAVY)
    d = ImageDraw.Draw(small)
    cx, cy, rmax = 1440 // k, 540 // k, 1100 // k
    for r in range(rmax, 0, -1):
        t = r / rmax
        c = lerp(BLUE, MID, t / 0.38) if t < 0.38 else lerp(MID, NAVY, min(1, (t - 0.38) / 0.37))
        d.ellipse((cx - r, cy - r * 900 / 1100, cx + r, cy + r * 900 / 1100), fill=c)
    bg = small.resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(6))

    # Dot grid fading out from the top-left corner.
    dots = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(dots)
    for y in range(14, H, 28):
        for x in range(14, W, 28):
            t = 1 - (x * 0.82 + y * 0.57) / (W * 0.55)
            if t > 0:
                d.ellipse((x - 1.6, y - 1.6, x + 1.6, y + 1.6), fill=(255, 255, 255, int(41 * t)))
    return Image.alpha_composite(bg.convert('RGBA'), dots)


def circle_mask(size):
    big = Image.new('L', (size * 4, size * 4), 0)
    ImageDraw.Draw(big).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
    return big.resize((size, size), Image.LANCZOS)


def tinted_photo(path, size):
    im = Image.open(path).convert('RGB')
    # Cover-fit to a square, keeping the upper part (faces) in frame.
    s = min(im.size)
    left = (im.width - s) // 2
    top = int((im.height - s) * 0.2)
    im = im.crop((left, top, left + s, top + s)).resize((size, size), Image.LANCZOS)
    gray = ImageOps.autocontrast(ImageOps.grayscale(im), cutoff=1)
    gray = gray.point(lambda v: min(255, int(v * 1.08)))
    grad = Image.linear_gradient('L').rotate(-20, expand=False).resize((size, size))
    tint = Image.merge('RGB', [grad.point(lambda v, a=a, b=b: round(a + (b - a) * v / 255)) for a, b in zip(SOFT, BLUE)])
    return ImageChops.multiply(Image.merge('RGB', [gray] * 3), tint)


def tracked(draw, xy, text, fnt, fill, tracking):
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=fnt, fill=fill)
        x += draw.textlength(ch, font=fnt) + tracking
    return x


def wrap(draw, text, fnt, width):
    # French quote marks, « : ; ! ? » and the thousands of a number stay on the same line as their word.
    text = re.sub(r'(?<=\d)\s+(?=\d{3}\b)', '\0', text)
    text = re.sub(r'«\s+', '«\0', re.sub(r'\s+([»:;!?])', '\0\\1', text))
    lines, line = [], ''
    for word in (w.replace('\0', ' ') for w in text.split()):
        test = f'{line} {word}'.strip()
        if draw.textlength(test, font=fnt) <= width or not line:
            line = test
        else:
            lines.append(line)
            line = word
    lines.append(line)
    return lines


def make(out, title, section, author=None, photo=None, bg_out=None):
    """Write the poster to out. With bg_out, also write a copy without any text, for cards that
    lay their own headline over the image."""
    img = background()
    d = ImageDraw.Draw(img)

    # Rings and the photo (or logo) circle.
    for r, a in ((520, 30), (430, 70)):
        d.ellipse((CX - r, CY - r, CX + r, CY + r), outline=(255, 255, 255, a), width=2)
    shadow = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse((CX - R, CY - R + 40, CX + R, CY + R + 40), fill=(4, 10, 30, 150))
    img = Image.alpha_composite(img, shadow.filter(ImageFilter.GaussianBlur(45)))
    size = R * 2
    if photo:
        disc = tinted_photo(photo, size)
    else:
        disc = Image.new('RGB', (size, size), (255, 255, 255))
        logo = Image.open(LOGO).convert('RGBA').resize((size - 40, size - 40), Image.LANCZOS)
        disc.paste(logo, (20, 20), logo)
    img.paste(disc, (CX - R, CY - R), circle_mask(size))
    if bg_out:
        img.convert('RGB').save(bg_out, 'JPEG', quality=86, optimize=True, progressive=True)
    d = ImageDraw.Draw(img)

    # Brand: logo badge and ULTI|MAG wordmark.
    badge = Image.open(LOGO).convert('RGBA').resize((92, 92), Image.LANCZOS)
    white = Image.new('RGBA', (92, 92), (255, 255, 255, 255))
    white.paste(badge, (0, 0), badge)
    img.paste(white, (120, 110), circle_mask(92))
    wf = font('BricolageGrotesque.ttf', 40, 800)
    x, y = 234, 128
    w1 = d.textlength('ULTI', font=wf)
    d.rectangle((x, y, x + w1 + 24, y + 56), fill=(255, 255, 255))
    d.text((x + 12, y + 28), 'ULTI', font=wf, fill=BLUE, anchor='lm')
    x2 = x + w1 + 24
    w2 = d.textlength('MAG', font=wf)
    d.rectangle((x2, y, x2 + w2 + 24, y + 56), outline=(255, 255, 255), width=3)
    d.text((x2 + 12, y + 28), 'MAG', font=wf, fill=(255, 255, 255), anchor='lm')

    # Headline block, vertically centred in the left column.
    kf = font('Inter.ttf', 26, 700)
    kick = section.upper()
    kw = sum(d.textlength(c, font=kf) + 3.6 for c in kick) - 3.6
    for size_ in (132, 116, 104, 92, 82, 74, 66):
        hf = font('BricolageGrotesque.ttf', size_, 800)
        lines = wrap(d, title, hf, 740)
        if len(lines) <= (4 if size_ > 74 else 5) and all(d.textlength(l, font=hf) <= 760 for l in lines):
            break
    lh = round(size_ * 1.0)
    af = font('Inter.ttf', 32, 600)
    block = 56 + 36 + lh * len(lines) + (72 if author else 0)
    top = max(250, (220 + 1000) // 2 - block // 2)

    d.rounded_rectangle((120, top, 120 + kw + 48, top + 56), radius=28, fill=(255, 255, 255))
    tracked(d, (144, top + 14), kick, kf, NAVY, 3.6)
    y = top + 56 + 36
    for line in lines:
        d.text((118, y), line, font=hf, fill=(255, 255, 255))
        y += lh
    if author:
        y += 34
        d.rounded_rectangle((120, y + 18, 176, y + 22), radius=2, fill=(255, 255, 255))
        d.text((194, y), f'Par {author}', font=af, fill=SOFT)

    # Footer.
    d.text((120, 1030), 'ultimag.franexsolutions.com', font=font('Inter.ttf', 24, 700), fill=(255, 255, 255))
    d.text((120, 1062), 'Lisez UltiMag, construisons l’avenir', font=font('Inter.ttf', 24, 500), fill=(205, 210, 225))

    img.convert('RGB').save(out, 'JPEG', quality=86, optimize=True, progressive=True)


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) < 3:
        sys.exit(__doc__)
    make(a[0], a[1], a[2], a[3] if len(a) > 3 and a[3] else None, a[4] if len(a) > 4 else None)
