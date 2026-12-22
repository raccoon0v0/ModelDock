"""Generate the ModelDock application icon (run at build time)."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter


def gradient(size: int, top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    image = Image.new("RGB", (size, size))
    pixels = image.load()
    for y in range(size):
        t = y / max(1, size - 1)
        color = tuple(round(top[i] * (1 - t) + bottom[i] * t) for i in range(3))
        for x in range(size):
            pixels[x, y] = color
    return image


def build_icon(output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    s = 1024
    base = gradient(s, (20, 55, 68), (7, 22, 36)).convert("RGBA")
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle((24, 24, s - 24, s - 24), radius=214, fill=255)
    icon = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    icon.paste(base, (0, 0), mask)
    d = ImageDraw.Draw(icon)
    d.rounded_rectangle((32, 32, s - 32, s - 32), radius=206, outline=(45, 212, 191, 180), width=20)

    glow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((220, 192, 804, 776), fill=(45, 212, 191, 78))
    glow = glow.filter(ImageFilter.GaussianBlur(56))
    icon = Image.alpha_composite(icon, glow)
    d = ImageDraw.Draw(icon)
    # A single teal rail carrying a bright model node: compact and legible at 16 px.
    d.rounded_rectangle((474, 255, 550, 770), radius=38, fill=(45, 212, 191, 255))
    d.ellipse((334, 310, 690, 666), fill=(232, 255, 250, 255))
    d.ellipse((463, 439, 561, 537), fill=(16, 48, 58, 255))
    d.ellipse((616, 218, 676, 278), fill=(134, 239, 218, 230))

    target = output_dir / "app.ico"
    sizes = [256, 128, 64, 48, 32, 24, 16]
    icon.save(target, format="ICO", sizes=[(size, size) for size in sizes])
    icon.resize((512, 512), Image.Resampling.LANCZOS).save(output_dir / "app.png")
    return target


if __name__ == "__main__":
    print(build_icon(Path(__file__).resolve().parent / "assets"))
