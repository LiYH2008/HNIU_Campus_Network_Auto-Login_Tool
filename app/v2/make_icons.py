from pathlib import Path
from PIL import Image, ImageDraw

out = Path(__file__).parent / "icons"
out.mkdir(exist_ok=True)
for name, color in [("app","#5d50eb"),("idle","#6b7490"),("busy","#6760f1"),("ok","#0d9d74"),("warn","#e97d18")]:
    im = Image.new("RGBA",(256,256))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((4,4,252,252),radius=72,fill=color)
    for x in [68,188]:
        d.rounded_rectangle((x-13,72,x+13,187),radius=13,fill="white")
    d.arc((36,100,220,288),224,316,fill="white",width=24)
    d.arc((77,140,179,236),226,314,fill="white",width=16)
    d.ellipse((117,172,139,194),fill="white")
    im.save(out/(name+".ico"),sizes=[(i,i) for i in (16,20,24,32,40,48,64,128,256)])
