"""Make a self-contained, printable storyboard from a script. Python standard library only."""
import base64
from html import escape
import json
from pathlib import Path
import re
import sys


def board(root):
    script = json.loads((root / 'voice/script.json').read_text(encoding='utf-8'))
    timing = json.loads((root / 'voice/words.json').read_text(encoding='utf-8'))
    panels = []
    for seg, beat in zip(script['segments'], timing['segments'], strict=True):
        if (seg['id'], seg['text']) != (beat['id'], beat['text']):
            raise SystemExit('Script changed. Regenerate timings first.')
        card = seg.get('card', '')
        image = ''
        if re.fullmatch(r'[a-zA-Z0-9_-]+', card):
            png = root / 'chars/out' / (card + '.png')
            if png.is_file():
                data = base64.b64encode(png.read_bytes()).decode()
                image = f'<img alt="{card}" src="data:image/png;base64,{data}">'
        number = len(panels) + 1
        start = beat['t0']
        panels.append(f"""<article>
          <figure>{image or f'<b>{number:02}</b>'}</figure>
          <section><small>{number:02} &nbsp; / &nbsp; {start:05.1f} s &nbsp; · &nbsp; {escape(seg['id'])}</small>
          <h2>{escape(seg.get('shot', 'Plan the camera and action here.'))}</h2>
          <p>{escape(seg['text'])}</p></section></article>""")
    mode = 'Estimated timing' if timing.get('draft') else 'Narration timing'
    html = """<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Storyboard | Clara Vale Studio</title><style>
    body{background:#fffcf6;color:#34232e;font:17px/1.55 system-ui;max-width:880px;margin:auto;padding:5vw}
    h1,h2{font:normal 1.6em/1.1 Georgia,serif;margin:.5em 0}h1{font-size:clamp(42px,8vw,84px)}
    small{color:#804055;letter-spacing:.08em;text-transform:uppercase;font-weight:600}
    article{display:grid;grid-template-columns:24% 1fr;gap:5%;padding:2em 0;border-top:1px solid #dacdc8;break-inside:avoid}
    figure{display:grid;place-items:center;margin:0;background:linear-gradient(#fee4ec,#fff1ba);border-radius:8px}
    img{width:100%;max-height:300px;object-fit:contain}b{font:2em Georgia}p{margin:0}
    @media(max-width:520px){article{display:block}figure{height:180px;margin-bottom:1em}img{height:180px}}
    </style><body><small>Clara Vale Studio</small><h1>Storyboard</h1>"""
    html += f'<p>{mode} · {timing["total"]:.1f} seconds · {len(panels)} beats</p>'
    target = root / 'storyboard.html'
    target.write_text(html + ''.join(panels) + '</body></html>', encoding='utf-8')
    print(target)


if __name__ == '__main__':
    board(Path(sys.argv[1]))
