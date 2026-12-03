#!/usr/bin/env python3
"""assets/pages/frag.json: the few drawn shapes the 02 / 03 pages reuse exactly from the Figma exports at the repo root
(the pixel-font 0.6, the health curve, small icons). Everything else on those pages is HTML, so text stays sharp on phones.
The two photos (02-1 Home map, 02-3 route picture) were pulled out of the SVGs as assets/pages/02-1.jpg and 02-3.jpg."""
import os, re, json
HERE = os.path.dirname(os.path.abspath(__file__))
def paths(name):
    s = open(os.path.join(HERE, '..', name + '.svg'), encoding='utf-8').read()
    return [m.group(2) for m in re.finditer(r'<path ([^>]*?)d="([^"]+)"([^>]*)/>', s)]
a, c = paths('02-1'), paths('02-3')
F = {'pace': a[11], 'ms': a[10], 'curve': a[16], 'check': c[8], 'excl': c[17], 'mount': c[23], 'arrow': c[31], 'back': a[22]}
json.dump(F, open(os.path.join(HERE, 'assets', 'pages', 'frag.json'), 'w'))
print({k: len(v) for k, v in F.items()})
