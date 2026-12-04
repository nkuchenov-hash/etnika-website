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
