#!/usr/bin/env python3
"""Prepare display copies in the Pages staging directory; never modify originals."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageOps

parser = argparse.ArgumentParser()
parser.add_argument('--source', type=Path, required=True)
parser.add_argument('--target', type=Path, required=True)
args = parser.parse_args()
source, target = args.source.resolve(), args.target.resolve()
assert source != target and source.is_dir() and target.is_dir(), 'Use a separate publication directory'
plans = [
    ('assets/portfolio/goals-20261201/blog.jpg', 'assets/portfolio/goals-20261201/blog-display.jpg', 3000, 92),
    ('assets/studio/december-hall-lounge.jpg', 'assets/studio/december-hall-lounge.jpg', 1920, 94),
    ('assets/studio/december-hall-mirror.jpg', 'assets/studio/december-hall-mirror.jpg', 1920, 94),
    ('assets/studio/december-beige-visualization.jpg', 'assets/studio/december-beige-visualization.jpg', 1920, 92),
]

def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

report = []
for src, dst, limit, quality in plans:
    original, output = source / src, target / dst
    original_hash = sha256(original)
    before = original.stat().st_size
    with Image.open(original) as raw:
        image = ImageOps.exif_transpose(raw)
        size = image.size
        profile = image.info.get('icc_profile')
        image = image.convert('RGB')
        image.thumbnail((limit, limit), Image.Resampling.LANCZOS)
        output.parent.mkdir(parents=True, exist_ok=True)
        tmp = output.with_name(output.name + '.tmp')
        image.save(tmp, 'JPEG', quality=quality, subsampling=0, optimize=True, progressive=True,
                   **({'icc_profile': profile} if profile else {}))
    with Image.open(tmp) as check:
        check.verify()
    with Image.open(tmp) as check:
        prepared_size = check.size
        assert abs(prepared_size[0]/prepared_size[1]-size[0]/size[1]) < 0.002, src
    after = tmp.stat().st_size
    assert after < before, f'Prepared image is not smaller: {src}'
    tmp.replace(output)
    assert sha256(original) == original_hash, 'Original changed'
    if src != dst:
        # Only the thumbnail changes. The full gallery/lightbox retains the original.
        for html in (target / 'index.html', target / 'typography-preview.html'):
            text = html.read_text(encoding='utf-8')
            original_tag = f'src="{src}"'
            assert text.count(original_tag) == 1, (html, original_tag)
            html.write_text(text.replace(original_tag, f'src="{dst}"'), encoding='utf-8')
        assert sha256(target / src) == original_hash
    report.append({'source': src, 'display': dst, 'original_dimensions': list(size),
                   'display_dimensions': list(prepared_size), 'original_bytes': before,
                   'display_bytes': after, 'source_sha256': original_hash,
                   'display_sha256': sha256(output), 'quality': quality, 'crop': False})
    print(f'{src}: {before:,} -> {after:,} bytes; {size} -> {prepared_size}', flush=True)
manifest = target / 'assets/december-display-manifest.json'
manifest.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
assert len(report) == len(plans)
print('TOTAL', sum(x['original_bytes'] for x in report), '->', sum(x['display_bytes'] for x in report), flush=True)

# Recover exact archived studio images into the publication directory.
from materialize_studio_sources import materialize
materialize(target)

# Social cover: reproduce the HERO's right-column composition using exact source
# pixels and the original brand artwork. No new scene or modification to HERO.
from PIL import ImageDraw, ImageFont, ImageChops
W, H = 1200, 630
photo = Image.open(source / 'assets/hero-carousel/hero-paper-wide.jpg').convert('RGB')
# The HERO samples the empty left third as backdrop, with the original
# centered portrait shifted into the right column and feathered at its edges.
# Maintain the same floor horizon on both layers to avoid a visible seam.
scaled_h = 790
scaled_w = round(photo.width * scaled_h / photo.height)
offset_y = -165
offset_x = 895 - scaled_w // 2
portrait = photo.resize((scaled_w, scaled_h), Image.Resampling.LANCZOS)
empty = photo.crop((0, 0, photo.width // 3, photo.height))
empty = empty.resize((W, scaled_h), Image.Resampling.LANCZOS)
cover = Image.new('RGB', (W, H))
cover.paste(empty, (0, offset_y))
# Feather only the empty paper outside the subject, not the subject itself.
mask_line = Image.new('L', (scaled_w, 1))
mask_line.putdata([round(255 * min(1, max(0, i/(scaled_w*.27)), max(0, (scaled_w-1-i)/(scaled_w*.12)))) for i in range(scaled_w)])
mask = mask_line.resize((scaled_w, scaled_h))
cover.paste(portrait, (offset_x, offset_y), mask)
# Fill the final five pixels from the same floor rather than introducing a bar.
cover.paste(cover.crop((0, 624, W, 625)).resize((W, 5)), (0, 625))
draw = ImageDraw.Draw(cover)
font_dir = source / 'assets/fonts'
forum = font_dir / 'Forum-Regular.ttf'
geo = font_dir / 'Geologica-VF.ttf'
def cover_font(path, size, weight=None):
    f = ImageFont.truetype(str(path), size)
    if weight is not None:
        try: f.set_variation_by_axes([weight])
        except (OSError, ValueError): pass
    return f
def fit_cover_text(text, path, size, limit, weight=None):
    f = cover_font(path, size, weight)
    while draw.textlength(text, font=f) > limit:
        size -= 1
        f = cover_font(path, size, weight)
    return f
white = (255,255,255)
x = 70
# Clear two-column hierarchy. No extra location/kicker competing with the logo.
brand = fit_cover_text('ЭТНИКА', forum, 145, 460)
brand_y = 193
draw.text((x, brand_y), 'ЭТНИКА', font=brand, fill=white, anchor='lt')
heart = Image.open(source / 'assets/hero-carousel/love-heart-reference.png').convert('RGBA')
heart.thumbnail((90, 100), Image.Resampling.LANCZOS)
white_heart = Image.new('RGBA', heart.size, (255,255,255,0))
white_heart.putalpha(heart.getchannel('A'))
heart_x = int(x+draw.textlength('ЭТНИКА',font=brand)+14)
cover.paste(white_heart, (heart_x, brand_y-3), white_heart)
headline = fit_cover_text('Профессиональные снимки', forum, 43, 560)
draw.text((x, 344), 'Профессиональные снимки', font=headline, fill=white, anchor='lt')
draw.text((x, 395), 'без фотографа', font=headline, fill=white, anchor='lt')
assert heart_x + heart.width < 650
out = target / 'assets/hero-carousel/etnika-social-cover.jpg'
cover.save(out, 'JPEG', quality=95, subsampling=0, optimize=True)
# Versioned filename also bypasses stale social/browser caches.
cover.save(out.with_name('etnika-social-cover-v2.jpg'), 'JPEG', quality=95, subsampling=0, optimize=True)
with Image.open(out) as check:
    assert check.size == (W,H)
print('ETNIKA social cover v2:', out, flush=True)
