# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow", "requests"]
# ///
"""Make an :old_man_yells_at_<thing>: Slack emoji.

The cloud in the newspaper photo gets swapped for the thing's icon.

    uv run old_man_yells.py snowflake.com          # domain -> favicon lookup
    uv run old_man_yells.py ~/Downloads/logo.png   # local image
    uv run old_man_yells.py https://.../logo.png   # image URL
    uv run old_man_yells.py dbt.com --name dbt --size 90 --offset 0,-5
"""

import argparse
import io
import re
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
BASE = HERE / "old_man_yells_base.png"

# Coordinates are in the 680x383 base image.
PANEL_CROP = (118, 88, 408, 378)
CLOUD_BOX = (148, 104, 226, 142)
ICON_CENTER = (196, 128)
ICON_SIZE = 62
SKY_SAMPLE = (300, 105)
EMOJI_PX = 256


def load_icon(source: str) -> Image.Image:
    path = Path(source).expanduser()
    if path.exists():
        data = path.read_bytes()
    else:
        url = source if re.match(r"https?://", source) else (
            f"https://www.google.com/s2/favicons?domain={source}&sz=256"
        )
        resp = requests.get(url, timeout=15, headers={"User-Agent": "emoji-maker"})
        resp.raise_for_status()
        data = resp.content
    if data.lstrip()[:5] in (b"<?xml", b"<svg ") or b"<svg" in data[:200]:
        raise SystemExit("SVG not supported; export a PNG first (or pass the domain).")
    return Image.open(io.BytesIO(data)).convert("RGBA")


def trim(icon: Image.Image) -> Image.Image:
    bbox = icon.getchannel("A").getbbox()
    return icon.crop(bbox) if bbox else icon


def with_outline(icon: Image.Image, px: int) -> Image.Image:
    """White halo so dark logos read against the blue sky."""
    pad = px * 2
    canvas = Image.new("RGBA", (icon.width + pad * 2, icon.height + pad * 2))
    canvas.paste(icon, (pad, pad), icon)
    alpha = canvas.getchannel("A").filter(ImageFilter.MaxFilter(px * 2 + 1))
    halo = Image.new("RGBA", canvas.size, (255, 255, 255, 255))
    halo.putalpha(alpha)
    halo.alpha_composite(canvas)
    return halo


def build(source: str, size: int, offset: tuple[int, int], outline: int) -> Image.Image:
    base = Image.open(BASE).convert("RGBA")
    sky = base.getpixel(SKY_SAMPLE)
    ImageDraw.Draw(base).rectangle(CLOUD_BOX, fill=sky)

    icon = trim(load_icon(source))
    icon.thumbnail((size, size), Image.LANCZOS)
    if outline:
        icon = with_outline(icon, outline)

    cx, cy = ICON_CENTER[0] + offset[0], ICON_CENTER[1] + offset[1]
    base.alpha_composite(icon, (cx - icon.width // 2, cy - icon.height // 2))

    return base.crop(PANEL_CROP).resize((EMOJI_PX, EMOJI_PX), Image.LANCZOS)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("icon", help="domain (snowflake.com), image URL, or local image path")
    p.add_argument("--name", help="thing in :old_man_yells_at_<name>: (default: derived from icon)")
    p.add_argument("--size", type=int, default=ICON_SIZE, help=f"icon size in base px (default {ICON_SIZE})")
    p.add_argument("--offset", default="0,0", help="x,y nudge in base px, e.g. 0,-6")
    p.add_argument("--outline", type=int, default=2, help="white halo px, 0 to disable")
    p.add_argument("--out-dir", default=str(HERE / "out"))
    args = p.parse_args()

    name = args.name or re.sub(r"^(www\.)|\.[a-z]+$", "", Path(args.icon.split("?")[0]).stem.lower())
    name = re.sub(r"[^a-z0-9_-]+", "_", name.lower()).strip("_")
    dx, dy = (int(v) for v in args.offset.split(","))

    emoji = build(args.icon, args.size, (dx, dy), args.outline)
    out = Path(args.out_dir).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    dest = out / f"old_man_yells_at_{name}.png"
    emoji.save(dest, optimize=True)
    print(dest)


if __name__ == "__main__":
    main()
