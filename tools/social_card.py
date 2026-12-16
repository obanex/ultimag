#!/usr/bin/env python3
"""Draw an UltiMag social card (1080x1350 JPEG, Instagram's 4:5 portrait) with Pillow.

The article's cover photo fills the card, with a dark gradient at the bottom carrying the section
tag, the headline and the UltiMag brand. Articles without a photo get the poster's blue
background with the logo instead.

Usage: python3 tools/social_card.py out.jpg "Titre" "Section" [photo.jpg]
"""
import sys

from PIL import Image, ImageDraw, ImageFilter

from poster import BLUE, LOGO, NAVY, background, circle_mask, font, tracked, wrap

W, H = 1080, 1350
PAD = 72


def cover_fit(im, w, h):
    """Crop the photo to w:h around its upper-middle (faces) and resize it."""
    im = im.convert('RGB')
    scale = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
    left = (im.width - w) // 2
    top = int((im.height - h) * 0.3)
    return im.crop((left, top, left + w, top + h))


def make(out, title, section, photo=None):
    if photo:
        img = cover_fit(Image.open(photo), W, H).convert('RGBA')
    else:
        # Poster background, cropped to portrait, with the logo in a white disc.
        bg = background()
        img = cover_fit(bg.convert('RGB'), W, H).convert('RGBA')
        size = 520
        disc = Image.new('RGB', (size, size), (255, 255, 255))
        logo = Image.open(LOGO).convert('RGBA').resize((size - 40, size - 40), Image.LANCZOS)
        disc.paste(logo, (20, 20), logo)
        shadow = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        x0, y0 = (W - size) // 2, 150
        ImageDraw.Draw(shadow).ellipse((x0, y0 + 30, x0 + size, y0 + size + 30), fill=(4, 10, 30, 150))
        img = Image.alpha_composite(img, shadow.filter(ImageFilter.GaussianBlur(40)))
        img.paste(disc, (x0, y0), circle_mask(size))

    d = ImageDraw.Draw(img)

    # Headline: as large as fits in at most 5 lines.
    for size in (84, 76, 68, 62, 56, 50):
        hf = font('BricolageGrotesque.ttf', size, 800)
        lines = wrap(d, title, hf, W - 2 * PAD)
        if len(lines) <= 5:
            break
    lh = round(size * 1.06)
    kf = font('Inter.ttf', 26, 700)
    kick = section.upper()
    kw = sum(d.textlength(c, font=kf) + 3.4 for c in kick) - 3.4

    footer_h = 120
    block = 56 + 30 + lh * len(lines)
    top = H - footer_h - 40 - block

    # Dark gradient from above the text block to the bottom, so the text stays readable.
    g0 = max(0, top - 260)
    grad = Image.new('L', (1, H - g0))
    for y in range(H - g0):
        grad.putpixel((0, y), int(235 * min(1, (y / (H - g0)) ** 0.8 * 1.25)))
    shade = Image.new('RGBA', (W, H - g0), NAVY + (0,))
    shade.putalpha(grad.resize((W, H - g0)))
    img.alpha_composite(shade, (0, g0))
    d = ImageDraw.Draw(img)

    # Section tag.
    d.rounded_rectangle((PAD, top, PAD + kw + 48, top + 56), radius=28, fill=BLUE)
    tracked(d, (PAD + 24, top + 14), kick, kf, (255, 255, 255), 3.4)

    # Headline.
    y = top + 56 + 30
    for line in lines:
        d.text((PAD - 2, y), line, font=hf, fill=(255, 255, 255))
        y += lh

    # Footer: logo badge, ULTI|MAG wordmark and the site address.
    fy = H - footer_h + 18
    badge = Image.open(LOGO).convert('RGBA').resize((64, 64), Image.LANCZOS)
    white = Image.new('RGBA', (64, 64), (255, 255, 255, 255))
    white.paste(badge, (0, 0), badge)
    img.paste(white, (PAD, fy), circle_mask(64))
    wf = font('BricolageGrotesque.ttf', 28, 800)
    x, yy = PAD + 80, fy + 12
    w1 = d.textlength('ULTI', font=wf)
    d.rectangle((x, yy, x + w1 + 18, yy + 40), fill=(255, 255, 255))
    d.text((x + 9, yy + 20), 'ULTI', font=wf, fill=BLUE, anchor='lm')
    x2 = x + w1 + 18
    w2 = d.textlength('MAG', font=wf)
    d.rectangle((x2, yy, x2 + w2 + 18, yy + 40), outline=(255, 255, 255), width=2)
    d.text((x2 + 9, yy + 20), 'MAG', font=wf, fill=(255, 255, 255), anchor='lm')
    sf = font('Inter.ttf', 24, 600)
    site = 'ultimag.franexsolutions.com'
    d.text((W - PAD - d.textlength(site, font=sf), yy + 20), site, font=sf, fill=(205, 210, 225), anchor='lm')

    img.convert('RGB').save(out, 'JPEG', quality=88, optimize=True, progressive=True)


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) < 3:
        sys.exit(__doc__)
    make(a[0], a[1], a[2], a[3] if len(a) > 3 else None)
