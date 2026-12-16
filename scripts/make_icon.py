from pathlib import Path
from PIL import Image, ImageDraw

out_dir = Path("assets")
out_dir.mkdir(parents=True, exist_ok=True)
ico_path = out_dir / "icon.ico"

size = 256
img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
draw = ImageDraw.Draw(img)

# Rounded shield/square gradient background
draw.rounded_rectangle([16, 16, 240, 240], radius=56, fill=(14, 165, 233, 255))
draw.rounded_rectangle([28, 28, 228, 228], radius=46, fill=(15, 23, 42, 255))

# Glowing bridge arc & nodes
draw.arc([58, 72, 198, 212], start=180, end=360, fill=(56, 189, 248, 255), width=18)
draw.ellipse([54, 134, 86, 166], fill=(34, 197, 94, 255))
draw.ellipse([170, 134, 202, 166], fill=(56, 189, 248, 255))
draw.rounded_rectangle([114, 142, 142, 194], radius=8, fill=(241, 245, 249, 255))

img.save(ico_path, format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
print(f"Generated icon at {ico_path}")
