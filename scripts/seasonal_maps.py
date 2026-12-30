"""Presentation PNGs for the paired Sentinel-2 analysis."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

NAVY = "#12283b"
INVALID = "#ac70cc"
COLORS = ["#dedcd4", "#1266c1", "#10a55b", "#dc3839"]


def font(size):
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)


def render(path, title, subtitle, frame, legend):
    page = Image.new("RGB", (1600, 1070), NAVY)
    page.paste(frame, (0, 116))
    draw = ImageDraw.Draw(page)
    draw.text((32, 15), title, font=font(40), fill="white")
    draw.text((34, 70), subtitle, font=font(23), fill="#bad1df")
    draw.text((1415, 28), "NORTH  ^", font=font(24), fill="white")
    x = 32
    for color, label in legend:
        draw.rectangle((x, 980, x+22, 1002), fill=color)
        draw.text((x+32, 977), label, font=font(21), fill="white")
        x += 56 + int(draw.textlength(label, font=font(21)))
    draw.line((1340, 995, 1540, 995), fill="white", width=4)
    draw.text((1415, 963), "2 km", fill="white", font=font(20))
    draw.text((32, 1024), "Contains modified Copernicus Sentinel data (2024)    /    UTM 43N    /    10 m pixels", font=font(19), fill="#bad1df")
    page.save(path)


def overlay(path, label, date, nir, valid, roi, edges, record):
    lo, hi = np.percentile(nir[valid], [2, 98])
    grey = np.clip((nir.astype(float)-lo)*190/(hi-lo)+25, 25, 215).astype("uint8")
    frame = Image.fromarray(grey).convert("RGB")
    frame.paste(NAVY, mask=Image.fromarray((~roi).astype("uint8")*130))
    frame.paste(INVALID, mask=Image.fromarray(~valid))
    line = Image.fromarray(edges.astype("uint8")*255).filter(ImageFilter.MaxFilter(3))
    frame.paste("#ffbe29", mask=line)
    render(path, f"Khadakwasla   /   {date}   /   {label}",
           f"Sentinel-2 B08 near-infrared grayscale    |    NDWI > {record['threshold']:.6f}    |    {record['area_km2']:.4f} km2",
           frame, [("#ffbe29", "Water boundary (display widened)"), (INVALID, "Invalid"), ("#465665", "Outside study corridor (dimmed)")])


def change_map(path, label, dates, code, valid):
    frame = Image.new("RGB", (1600, 840), "#f8f8f6")
    for i, color in enumerate(COLORS):
        frame.paste(color, mask=Image.fromarray(code == i))
    frame.paste(INVALID, mask=Image.fromarray(~valid))
    render(path, "Khadakwasla   /   Seasonal water spread   /   " + label,
           "Sentinel-2A    |    " + "   to   ".join(dates) + "    |    Common observations only", frame,
           list(zip(COLORS, ["Stable land", "Stable water", "Gained", "Lost"])) +
           [(INVALID, "Invalid"), ("#f8f8f6", "Outside corridor")])
