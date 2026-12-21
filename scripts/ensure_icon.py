from pathlib import Path
from PIL import Image, ImageDraw

ICON_PATH = Path(__file__).resolve().parent.parent / "assets" / "icon.ico"


def main():
    if ICON_PATH.exists() and ICON_PATH.stat().st_size > 100:
        print(f"Existing icon preserved: {ICON_PATH}")
        return
    ICON_PATH.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGBA", (256, 256), (11, 17, 32, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([16, 16, 240, 240], radius=52, fill=(14, 165, 233, 255))
    draw.rounded_rectangle([32, 32, 224, 224], radius=40, fill=(15, 23, 42, 255))
    draw.ellipse([78, 78, 178, 178], outline=(56, 189, 248, 255), width=14)
    img.save(ICON_PATH, format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    print(f"Fallback icon created at: {ICON_PATH}")


if __name__ == "__main__":
    main()
