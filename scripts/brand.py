#!/usr/bin/env python3
"""Rebuild pixel-perfect brand assets from Osarikas' skin. Build dependency: Pillow."""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "src/freehand/web"
skin = Image.open(ROOT / "assets/brand/osarikas-skin.png").convert("RGBA")

def face(box, overlay):
    p = skin.crop(box)
    p.alpha_composite(skin.crop(overlay))
    return p

faces = {"front": face((8, 8, 16, 16), (40, 8, 48, 16)),
         "right": face((0, 8, 8, 16), (32, 8, 40, 16)),
         "top": face((8, 0, 16, 8), (40, 0, 48, 8))}
# An isometric cube, with the front dominant. No model-generated artwork.
origins = {"front": ((4, 10), (3, 1), (0, 3)), "right": ((28, 18), (2, -1), (0, 3)),
           "top": ((20, 2), (3, 1), (-2, 1))}
polygons = []
for name, image in faces.items():
    (ox, oy), (ux, uy), (vx, vy) = origins[name]
    for y in range(8):
        for x in range(8):
            c = image.getpixel((x, y))
            if not c[3]:
                continue
            points = [(ox + (x + a) * ux + (y + b) * vx, oy + (x + a) * uy + (y + b) * vy)
                      for a, b in [(0, 0), (1, 0), (1, 1), (0, 1)]]
            polygons.append((points, c))
paths = ''.join('<polygon points="' + ' '.join(f'{x},{y}' for x, y in p) + '" fill="#%02x%02x%02x"/>' % c[:3]
                for p, c in polygons)
static = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><g shape-rendering="crispEdges">' + paths + '</g></svg>'
css = '''<style>@keyframes head-idle {0%,100%{transform:translateY(0) rotate(-2deg)}
50%{transform:translateY(-1.5px) rotate(2deg)}}
.head{transform-origin:24px 24px;animation:head-idle 9s ease-in-out infinite}
@media(prefers-reduced-motion:reduce){.head{animation:none}}</style>'''
animated = static.replace('<g shape-rendering=', css + '<g class="head" shape-rendering=')
(WEB / 'aksorsia-head.svg').write_text(animated)
(WEB / 'favicon.svg').write_text(static)
for theme, color in [('dark', '#e7eceb'), ('light', '#182725')]:
    logo = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 250 52">' + css
    logo += '<g class="head" shape-rendering="crispEdges">' + paths + '</g>'
    logo += f'<text x="60" y="34" fill="{color}" font-family="system-ui,sans-serif" font-size="29" '
    logo += 'font-weight="600" letter-spacing="-1">Aksorsia</text></svg>'
    (WEB / f'logo-on-{theme}.svg').write_text(logo)
# Menu icons must remain still and legible; transparent margin leaves room for desktop icon effects.
png = Image.new('RGBA', (512, 512))
draw = ImageDraw.Draw(png)
for points, color in polygons:
    draw.polygon([(round(x * 9 + 40), round(y * 9 + 30)) for x, y in points], fill=color)
png.save(WEB / 'aksorsia-icon.png')
(ROOT / 'desktop/build').mkdir(exist_ok=True)
png.save(ROOT / 'desktop/build/icon.png')
png.save(ROOT / 'desktop/build/icon-mac.png')
print('Generated Aksorsia icons from Mojang skin, nearest-neighbor pixels.')

# The later user-supplied A mark takes precedence over the early skin-derived menu icon.
import shutil
for src, dst in [(ROOT / 'assets/brand/supplied/aksorsia.svg', WEB / 'favicon.svg'),
                 (ROOT / 'assets/brand/supplied/aksorsia.svg', WEB / 'aksorsia-mark.svg'),
                 (ROOT / 'assets/brand/supplied/aksorsia-512.png', WEB / 'aksorsia-icon.png'),
                 (ROOT / 'assets/brand/supplied/aksorsia-512.png', ROOT / 'desktop/build/icon.png'),
                 (ROOT / 'assets/brand/supplied/aksorsia-512.png', ROOT / 'desktop/build/icon-mac.png')]:
    if src.exists(): shutil.copyfile(src, dst)
