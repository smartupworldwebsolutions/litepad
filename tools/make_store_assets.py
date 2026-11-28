"""Generate all Microsoft Store / MSIX images from assets/icon-master-2048.png.

Run from the repo root:  python tools/make_store_assets.py
Needs Pillow (pip install pillow). Output (safe to re-run, overwrites):
  store/Assets/   package images referenced by AppxManifest.xml (scales + target sizes)
  store/listing/  images for the Partner Center store listing
"""
import os

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MASTER = os.path.join(ROOT, "assets", "icon-master-2048.png")
PKG = os.path.join(ROOT, "store", "Assets")
LISTING = os.path.join(ROOT, "store", "listing")
SCALES = (100, 125, 150, 200, 400)

master = Image.open(MASTER).convert("RGBA")
BG = master.getpixel((2, 2))  # dark background colour of the artwork


def square(size):
    return master.resize((size, size), Image.LANCZOS)


def rounded_tile(side):
    """Only the rounded icon tile (drops the darker vignette around it), with transparent corners."""
    from PIL import ImageDraw

    crop = master.crop(tuple(int(v * master.width) for v in (0.135, 0.135, 0.865, 0.865)))
    big = 4 * side
    tile = crop.resize((big, big), Image.LANCZOS)
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, big - 1, big - 1), radius=int(big * 0.2), fill=255)
    tile.putalpha(mask)
    return tile.resize((side, side), Image.LANCZOS)


def canvas(w, h, icon_ratio=0.8):
    """Wide / tall image: rounded tile centred on the artwork's own background colour."""
    img = Image.new("RGBA", (w, h), BG)
    side = int(min(w, h) * icon_ratio)
    img.alpha_composite(rounded_tile(side), ((w - side) // 2, (h - side) // 2))
    return img


def save(img, folder, name):
    os.makedirs(folder, exist_ok=True)
    img.save(os.path.join(folder, name), optimize=True)


def scaled(base_w, base_h, name, make):
    for s in SCALES:
        w, h = round(base_w * s / 100), round(base_h * s / 100)
        save(make(w, h), PKG, f"{name}.scale-{s}.png")


# Square logos: full artwork
scaled(44, 44, "Square44x44Logo", lambda w, h: square(w))
scaled(150, 150, "Square150x150Logo", lambda w, h: square(w))
scaled(71, 71, "SmallTile", lambda w, h: square(w))
scaled(310, 310, "LargeTile", lambda w, h: square(w))
scaled(50, 50, "StoreLogo", lambda w, h: square(w))
# Wide tile and splash screen: artwork centred
scaled(310, 150, "Wide310x150Logo", lambda w, h: canvas(w, h, 0.8))
scaled(620, 300, "SplashScreen", lambda w, h: canvas(w, h, 0.6))
# Taskbar / title bar / app list pixel-perfect sizes (plated, unplated dark, unplated light)
for t in (16, 24, 32, 48, 256):
    for suffix in ("", "_altform-unplated", "_altform-lightunplated"):
        save(square(t), PKG, f"Square44x44Logo.targetsize-{t}{suffix}.png")
# Plain names (fallback if a manifest points at un-scaled files)
save(square(44), PKG, "Square44x44Logo.png")
save(square(150), PKG, "Square150x150Logo.png")
save(square(50), PKG, "StoreLogo.png")
save(square(71), PKG, "SmallTile.png")
save(square(310), PKG, "LargeTile.png")
save(canvas(310, 150, 0.8), PKG, "Wide310x150Logo.png")
save(canvas(620, 300, 0.6), PKG, "SplashScreen.png")

# Partner Center store listing (box art must have no transparency)
flat = lambda im: im.convert("RGB")
save(flat(square(300)), LISTING, "app-tile-1to1-300x300.png")
save(flat(square(1080)), LISTING, "box-art-1to1-1080x1080.png")
save(flat(square(2160)), LISTING, "box-art-1to1-2160x2160.png")
save(flat(canvas(720, 1080, 0.85)), LISTING, "poster-art-2to3-720x1080.png")
save(flat(canvas(1440, 2160, 0.85)), LISTING, "poster-art-2to3-1440x2160.png")
save(flat(canvas(1920, 1080, 0.7)), LISTING, "super-hero-16to9-1920x1080.png")
print("done:", len(os.listdir(PKG)), "package images,", len(os.listdir(LISTING)), "listing images")
