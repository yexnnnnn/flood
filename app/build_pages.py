#!/usr/bin/env python3
"""app/assets/pages/*.svg from the Figma exports at the repo root (02-1 Myself, 02-2 Family, 02-3 Safe plan,
03-1 shelter, 03-2 shelter detail). Embedded PNGs are swapped for the JPEGs next to them (same picture, ~1/20 the size).
Text paths that the app rewrites are removed here and drawn as HTML on top (see template.html, .pg .tx).
03-1 is split into a background (the gradient only) and a foreground, so the 3D map can sit between them."""
import os, re, base64
HERE = os.path.dirname(os.path.abspath(__file__)); P = os.path.join(HERE, 'assets', 'pages')
PATH = re.compile(r'<path d="[^"]*"[^>]*/>')
DROP = {'02-2': [13], '02-3': [22, 24], '03-1': [1], '03-2': [1, 3, 5, 7]}   # path indices (document order) replaced by HTML text
BG = re.compile(r'<rect width="402" height="874" rx="47.6351" fill="url\(#paint\d_\w+\)"( fill-opacity="[\d.]+")?/>\n')

def load(name):
    s = open(os.path.join(HERE, '..', name + '.svg'), encoding='utf-8').read()   # Figma exports at the repo root
    jpg = os.path.join(P, name + '.jpg')
    if os.path.exists(jpg):
        b = base64.b64encode(open(jpg, 'rb').read()).decode()
        s = re.sub(r'xlink:href="data:image/png;base64,[^"]+"', f'xlink:href="data:image/jpeg;base64,{b}"', s)
    k = [-1]
    def drop(m):
        k[0] += 1
        return '' if k[0] in DROP.get(name, []) else m.group(0)
    return PATH.sub(drop, s)

for n in ['02-1', '02-2', '02-3', '03-1', '03-2']:
    s = load(n)
    if n == '03-1':
        a = s.index('<g clip-path="url(#clip0_'); bgs = BG.findall(s)
        head = s[:a]; m = list(BG.finditer(s)); body_end = s.index('</g>\n</g>\n<defs>')
        bg = s[:m[-1].end()] + s[body_end:]
        fg = BG.sub('', s)
        open(os.path.join(P, n + '-bg.svg'), 'w', encoding='utf-8').write(bg)
        open(os.path.join(P, n + '-fg.svg'), 'w', encoding='utf-8').write(fg)
    else:
        open(os.path.join(P, n + '.svg'), 'w', encoding='utf-8').write(s)
    print(n, 'ok')
