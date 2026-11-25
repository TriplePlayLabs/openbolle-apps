"""Deterministic code-drawn assets; no third-party photos or personal data."""
from pathlib import Path
from PIL import Image,ImageDraw
root=Path(__file__).resolve().parents[1]
im=Image.new('RGBA',(256,256),(0,0,0,0));d=ImageDraw.Draw(im)
d.rounded_rectangle((4,4,252,252),radius=76,fill='#D8446E');d.line((92,218,107,166),fill='#fff1e5',width=12);d.line((164,218,149,166),fill='#fff1e5',width=12)
d.polygon([(128,159),(55,93),(54,65),(77,46),(103,49),(128,72),(153,49),(179,46),(202,65),(201,93)],fill='#fff1e5');im.save(root/'logo.png')
im=Image.new('RGB',(96,96),'#444c76');d=ImageDraw.Draw(im);d.ellipse((30,15,66,53),fill='#e6b5a0');d.ellipse((12,54,84,130),fill='#d88e62');d.pieslice((26,9,70,49),180,360,fill='#362938');im.save(root/'tests/portrait.png')
