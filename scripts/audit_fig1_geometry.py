#!/usr/bin/env python3
"""Check Figure 1 geometry against a decoded raster. Requires Pillow.

Input JSON keys: W, H, label_px, num_px, labels, windows, halos, overlaps.
Each label needs num, text and box. Optional per-label font sizes override defaults.
windows and halos map the same IDs to [left,top,right,bottom] canvas pixels.
For legacy exports pass a separate map via --halos. A plain rectangular terminal
capture without shadows may explicitly use its own box for its halo. Window stacks
may overlap each other. Labels must avoid other labels and all window halos.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path


def number(n):
    return type(n) in (int, float) and math.isfinite(n)


def valid_box(b):
    return (isinstance(b, list) and len(b) == 4 and all(map(number, b))
            and b[0] < b[2] and b[1] < b[3])


def contains(a, b):
    return a[0] <= b[0] and a[1] <= b[1] and a[2] >= b[2] and a[3] >= b[3]


def overlaps(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def audit(image, geometry, sidecar):
    from PIL import Image
    with Image.open(image) as im:
        im.load()
        w, h = im.size
    meta = json.loads(geometry.read_text(encoding='utf-8'))
    if not isinstance(meta, dict):
        raise ValueError('Expected an object in label-boxes.json')
    errors = []
    digest = hashlib.sha256(image.read_bytes()).hexdigest()
    result = dict(image=str(image), sha256=digest, W=w, H=h, geometry=str(geometry),
                  errors=errors, collisions=[], minimum_px={},
                  scope='Declared fonts and boxes only. Review actual pixels, font face and sources separately.')
    if meta.get('sha256', digest) != digest:
        errors.append('image.sha256_mismatch')
    if (meta.get('W'), meta.get('H')) != (w, h):
        errors.append('canvas.dimensions_missing_or_mismatched')
    if w < 3352:
        errors.append('canvas.width_below_3352')
    if meta.get('overlaps') != []:
        errors.append('overlaps.missing_or_nonempty')
    canvas = [0, 0, w, h]
    windows = meta.get('windows')
    halos = meta.get('halos')
    if sidecar:
        external = json.loads(sidecar.read_text(encoding='utf-8'))
        if isinstance(external, dict) and isinstance(external.get('halos'), dict):
            if external.get('sha256', digest) != digest:
                errors.append('sidecar.sha256_mismatch')
            external = external['halos']
        if halos is not None and halos != external:
            errors.append('halos.conflicting_sources')
        result['sidecar'] = str(sidecar)
        halos = external
    if not isinstance(windows, dict) or not windows:
        errors.append('windows.missing')
        windows = {}
    if not isinstance(halos, dict) or not halos or halos.keys() != windows.keys():
        errors.append('halos.missing_or_ids_mismatch')
        halos = {}
    obstacles = {}
    for key, rect in windows.items():
        if not valid_box(rect) or not contains(canvas, rect):
            errors.append(f'windows.{key}.invalid_or_clipped')
            continue
        halo = halos.get(key)
        if not valid_box(halo) or not contains(halo, rect):
            errors.append(f'halos.{key}.missing_or_incomplete')
            obstacles[key] = rect
        else:
            obstacles[key] = halo
    labels = meta.get('labels')
    if not isinstance(labels, list) or not labels:
        errors.append('labels.missing')
        labels = []
    result.update(labels=len(labels), windows=len(windows))
    for field, threshold in [('label_px', 14), ('num_px', 18)]:
        sizes = [meta.get(field)] + [lb[field] for lb in labels if isinstance(lb, dict) and field in lb]
        if not all(number(px) and px > 0 for px in sizes):
            errors.append(f'{field}.missing_or_invalid')
            continue
        result['minimum_px'][field] = {str(c): round(min(sizes)*c/w, 4) for c in (838, 324)}
        if min(sizes)*838 < threshold*w:
            errors.append(f'{field}.below_{threshold}_at_838')
        if 'at_838px' in meta:
            claims = meta['at_838px']
            value = claims.get(field) if isinstance(claims, dict) else None
            if not number(value) or abs(sizes[0]*838/w - value) > 0.005001:
                errors.append(f'{field}.inconsistent_at_838px')
    boxes = {}
    for i, label in enumerate(labels):
        if not isinstance(label, dict):
            errors.append(f'labels.{i}.invalid')
            continue
        if not isinstance(label.get('text'), str) or not label['text'].strip():
            errors.append(f'labels.{i}.missing_text')
        if not str(label.get('num', '')).isdigit() or not str(label['num']).strip('0'):
            errors.append(f'labels.{i}.missing_number')
        rect = label.get('box')
        if not valid_box(rect) or not contains(canvas, rect):
            errors.append(f'labels.{i}.invalid_or_clipped')
            continue
        for group, rects in [('label', boxes), ('halo', obstacles)]:
            for key, other in rects.items():
                if overlaps(rect, other):
                    result['collisions'].append([i, group, key])
        boxes[i] = rect
    if result['collisions']:
        errors.append('labels.collision')
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('image', type=Path)
    p.add_argument('geometry', type=Path)
    p.add_argument('--halos', type=Path, help='Separate JSON halo map for pre-existing artwork')
    p.add_argument('--out', type=Path)
    args = p.parse_args()
    if args.out and args.out.resolve() in {x.resolve() for x in (args.image, args.geometry, args.halos) if x}:
        p.error('The report must have its own path')
    try:
        data = audit(args.image, args.geometry, args.halos)
        code = int(bool(data['errors']))
    except (OSError, ImportError, ValueError, OverflowError) as exc:
        data, code = {'errors': [str(exc)]}, 2
    data.update(ok=code == 0, status=['PASS', 'FAIL', 'ERROR'][code])
    text = json.dumps(data, ensure_ascii=False, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + '\n', encoding='utf-8')
    print(text)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
