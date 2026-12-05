"""Draw the OperiLedger ledger/growth mark in the maskable icon safe area."""
from pathlib import Path
from PIL import Image, ImageDraw

out = Path(__file__).resolve().parents[1] / "frontend" / "public"
canvas = Image.new("RGB", (1024, 1024), "#0F172A")
draw = ImageDraw.Draw(canvas)
draw.rounded_rectangle((245, 220, 748, 804), 62, fill="#2563EB")
draw.rounded_rectangle((285, 238, 779, 778), 54, fill="#F8FAFC")
draw.rounded_rectangle((326, 273, 392, 741), 18, fill="#14B8A6")
for y, w in [(331, 204), (394, 132)]:
    draw.rounded_rectangle((428, y, 428+w, y+23), 10, fill="#0F172A")
draw.line([(445, 655), (519, 573), (571, 604), (687, 477)], fill="#047857", width=37, joint="curve")
draw.polygon([(621, 472), (704, 461), (698, 547)], fill="#047857")
for size in (192,512):
    canvas.resize((size,size), Image.Resampling.LANCZOS).save(out / f"icon-{size}.png")
