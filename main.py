"""Offline Streamlit interface to the verified seasonal workflow."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
import rasterio
import streamlit as st

from scripts.seasonal import ROOT, SEASONS, analyze
from scripts.verify_seasonal import verify
from scripts.reference import assess
from scripts.geospatial import products
from scripts.local_map import map_html
import json

TITLE = "Lake Boundary Extraction and Water Spread Monitoring"
METHODS = {"Fixed NDWI": "fixed", "Adaptive Otsu": "otsu"}
PERIODS = ("Pre-monsoon", "Post-monsoon")
st.set_page_config(page_title=TITLE, layout="wide", initial_sidebar_state="expanded")


def preview(path, kind):
    """Render the complete crop. Preserve NoData, including the ROI exclusion."""
    with rasterio.open(path) as src:
        data = src.read(1)
        valid = src.read_masks(1) > 0
    if kind == "mask":
        rgb = np.where(data[..., None] == 1, [13, 101, 186], [219, 225, 230]).astype("uint8")
    elif kind == "index":
        colors = [[131, 74, 27], [246, 244, 226], [0, 84, 170]]
        rgb = np.stack([np.interp(data, [-1, 0, 1], ch) for ch in zip(*colors)], axis=-1).astype("uint8")
    else:
        lo, hi = np.percentile(data[valid], [2, 98])
        gray = np.clip((data.astype(float)-lo)*255/max(hi-lo, 1), 0, 255).astype("uint8")
        rgb = np.repeat(gray[..., None], 3, axis=2)
    rgb[~valid] = [172, 112, 204]
    if kind == "mask":
        with rasterio.open(path.parent / "roi.tif") as src:
            rgb[src.read(1) == 0] = [250, 250, 250]
    buf = BytesIO()
    Image.fromarray(rgb).save(buf, format="PNG", compress_level=1)
    return buf.getvalue()


def compute():
    # Each run starts empty. The analysis renders the boundary and change PNGs
    # via seasonal_maps. Keep only display data in the browser session.
    with TemporaryDirectory() as temp:
        out = Path(temp)
        report = analyze(out)
        verify(out)
        reference = out / "reference"
        report["reference"] = assess(out, reference)
        images = {p.stem: p.read_bytes() for p in out.glob("*.png")}
        images.update({"ref_"+p.stem: p.read_bytes() for p in reference.glob("*.png")})
        for season in SEASONS:
            images[season] = preview(ROOT / "data" / season / "nir.tif", "nir")
            images[season+"_ndwi"] = preview(out / (season+"_ndwi.tif"), "index")
            for key in METHODS.values():
                name = f"{key}_{season}_water"
                images[name] = preview(out / (name+".tif"), "mask")
        files = products(out, report, images)
    return report, images, files


st.markdown("""<style>
.block-container{padding-top:3.6rem;padding-bottom:2rem;max-width:1550px}
h1{font-size:clamp(1.55rem,2.2vw,2.35rem)!important;letter-spacing:-.035em}
[data-testid="stMetricValue"]{font-size:clamp(1.2rem,1.7vw,1.85rem)}
.eyebrow{font-size:.78rem;font-weight:700;letter-spacing:.12em;color:#1262b5}
.bar{background:#e5eef6;border-radius:5px;overflow:hidden;margin:.38rem 0 1rem}
.bar div{height:17px;border-radius:5px}
</style>""", unsafe_allow_html=True)
with st.sidebar:
    st.markdown('<div class="eyebrow">RESERVOIR MONITOR</div>', unsafe_allow_html=True)
    st.subheader("Analysis controls")
    label = st.radio("Algorithm", list(METHODS))
    method = METHODS[label]
    st.caption("Water is classified where NDWI exceeds zero." if method == "fixed" else
               "Otsu selects a separate threshold for each date using the valid NDWI histogram.")
    run = st.button("Run Analysis", type="primary", width="stretch")
    st.divider()
    st.markdown("**Sentinel-2A MSI · Level-2A**")
    st.markdown("Green B03 and near-infrared B08\n\n10 m pixels · 1600 × 840\n\nUTM zone 43N · EPSG:32643")
    st.caption("Pre-monsoon · 3 May 2024\n\nPost-monsoon · 19 November 2024")
    status = st.empty()

st.markdown('<div class="eyebrow">KHADAKWASLA RESERVOIR &nbsp; / &nbsp; PUNE, MAHARASHTRA</div>', unsafe_allow_html=True)
st.title(TITLE)
st.caption(f"Sentinel-2A satellite imagery   •   3 May 2024 → 19 November 2024   •   {label}")
if run or "analysis" not in st.session_state or len(st.session_state.analysis) != 3:
    try:
        with st.spinner("Processing both Sentinel-2 scenes and verifying areas…"):
            st.session_state.analysis = compute()
            st.session_state.runs = st.session_state.get("runs", 0) + 1
    except Exception as exc:
        st.error(f"Analysis failed. Check the two seasonal data folders and installed requirements. {type(exc).__name__}: {exc}")
        st.stop()

report, images, files = st.session_state.analysis
status.success(f"Run {st.session_state.runs} verified · {report['common_pixels']/1344000:.2%} valid")
result = report[method]
change = result["change"]
areas = [result[s]["area_km2"] for s in SEASONS]
for col, name, value in zip(st.columns(4), [*PERIODS, "Absolute change", "Relative change"],
                            [*(f"{v:.4f} km²" for v in areas), f"{change['absolute_change_km2']:.4f} km²",
                             f"{change['percent_change']:+.2f}%"]):
    col.metric(name, value, border=True)

overview, shoreline, bands, comparison, assessment, geography = st.tabs(["Water spread", "Boundaries & masks", "Satellite & NDWI", "Method comparison", "Reference Assessment", "Interactive Map"])


def pair(prefix="", suffix=""):
    for col, season, period, date in zip(st.columns(2), SEASONS, PERIODS, report["dates"]):
        col.markdown(f"**{period}** · {date}")
        col.image(images[prefix+season+suffix], width="stretch")


with overview:
    left, right = st.columns([2.2, 1], gap="medium")
    with left:
        st.subheader("Seasonal change")
        st.image(images[method+"_change"], width="stretch")
    with right:
        st.subheader("Water area")
        for period, area, color in zip(PERIODS, areas, ["#69a6da", "#125da6"]):
            st.markdown(f'{period}<b style="float:right">{area:.4f} km²</b>'
                        f'<div class="bar"><div style="background:{color};width:{100*area/max(areas):.3f}%"></div></div>',
                        unsafe_allow_html=True)
        st.caption("Bars start at zero and share the same scale.")
        st.divider()
        for key, name, color in [("gained", "Gained", "#10a55b"), ("lost", "Lost", "#dc3839"),
                                 ("unchanged_water", "Unchanged", "#1266c1")]:
            st.markdown(f'<span style="color:{color}">●</span> {name}<b style="float:right">{change[key+"_km2"]:.4f} km²</b>', unsafe_allow_html=True)
        st.caption("Grey = stable land · Purple = invalid · White = outside ROI")
with shoreline:
    st.subheader("Extracted shoreline")
    st.caption("Yellow boundaries over B08 near-infrared grayscale. Purple marks invalid observations.")
    pair(method+"_")
    st.subheader("Reservoir water masks")
    st.caption("Blue = water · Grey = land · Purple = invalid · White = outside ROI")
    pair(method+"_", "_water")
with bands:
    st.subheader("Sentinel-2 true colour")
    st.caption("B04 red · B03 green · B02 blue. Same reflectance stretch on both dates. Light grey = excluded.")
    pair("rgb_")
    st.subheader("Observed shoreline on true colour")
    st.caption(f"{label} · Yellow marks observed water–land edges. NoData and ROI cutoffs are excluded.")
    pair("rgb_"+method+"_")
    st.subheader("B08 near-infrared grayscale")
    st.caption("Each image uses a 2–98 percentile contrast stretch. Purple indicates invalid pixels.")
    pair()
    st.subheader("Normalized Difference Water Index")
    st.caption("Brown (−1) → cream (0) → blue (+1) · Purple = invalid. Both dates use the same scale.")
    pair(suffix="_ndwi")
with comparison:
    st.subheader("Classification results")
    rows = []
    for name, key in METHODS.items():
        for season, period in zip(SEASONS, PERIODS):
            row = report[key][season]
            rows.append({"Method": name, "Season": period, "Threshold": f"{row['threshold']:.8f}",
                         "Water pixels": f"{row['water_pixels']:,}", "Area (km²)": f"{row['area_km2']:.4f}",
                         "Median (ms)": f"{row['median_ms']:.2f}"})
    st.dataframe(rows, hide_index=True, width="stretch")
    st.caption(report["timing"] + " File access, NDWI calculation and drawing are excluded.")
    for name, key in METHODS.items():
        stats = report[key]["change"]
        st.write(f"**{name}**  ·  {stats['net_km2']:+.4f} km²  ·  {stats['percent_change']:+.2f}%")
with assessment:
    ref = report["reference"]
    st.subheader("Agreement with Sentinel-2 Scene Classification Layer")
    st.caption(f"Matched Level-2A scenes · {ref['pixels']:,} common 10 m pixels inside the reservoir ROI · Both methods shown")
    st.write("SCL class 6 represents water, and classes 4 and 5 represent land. We align the native 20 m classes by nearest neighbour and exclude all other classes and invalid observations on either date.")
    table = []
    for item in ref["rows"]:
        row = {"Date": item["date"], "Method": item["method"]}
        for key, title in zip(("agreement", "precision", "recall", "f1", "iou"),
                              ("Agreement", "Precision", "Recall", "F1", "IoU")):
            row[title] = "N/A" if item[key] is None else f"{item[key]:.2%}"
        row["SCL km²"] = f"{item['reference_km2']:.4f}"
        row["NDWI km²"] = f"{item['predicted_km2']:.4f}"
        row["Δ km²"] = f"{item['difference_km2']:+.4f}"
        table.append(row)
    st.dataframe(table, hide_index=True, width="stretch")
    st.caption("Δ = classified water area minus SCL water area. IoU measures the overlap divided by the union of both water masks.")
    for col, key in zip(st.columns(2), ("scores", "matrices")):
        col.image(images["ref_"+key], width="stretch")
    st.write("Fixed NDWI has higher water overlap in May. Otsu has higher overlap in November. Both estimate less water than SCL, especially in November.")
    st.info("SCL shares the source imagery and helped define the valid pixels. Each 20 m label covers four 10 m cells, so shoreline differences are expected. Agreement cannot establish ground-truth accuracy.")
    st.subheader("Spatial agreement by season")
    st.caption("Blue = both water · Grey = both land · Orange = NDWI only · Purple = SCL only · Gold = invalid · White = outside ROI")
    for season in SEASONS:
        for col, key in zip(st.columns(2), METHODS.values()):
            col.image(images[f"ref_{key}_{season}"], width="stretch")

with geography:
    selector, summary = st.columns([1, 2])
    period = selector.selectbox("Imagery and water layer", PERIODS)
    index = PERIODS.index(period)
    season = SEASONS[index]
    key = method+"_"+season
    summary.markdown(f"**{label} · {report['dates'][index]} · {areas[index]:.4f} km²**")
    summary.caption("Select the algorithm in the sidebar. Gain and loss compare May to November.")
    st.iframe(map_html(files, method, season), height=542)
    st.markdown("🔵 Water　 🟡 Observed shoreline　 🟢 Gained　 🔴 Lost")
    st.caption("Light grey = excluded RGB samples. Polygon outlines may include artificial cutoffs. Shoreline lines only follow observed land. Hide water to inspect the imagery.")
    st.subheader("Download analysis")
    st.caption("Vectors use WGS 84 longitude and latitude. Area attributes use the 10 m UTM grid. The GeoTIFF uses EPSG:32643.")
    items = [
        ("Water polygons", key+"_water.geojson", json.dumps(files[key+"_water"]), "application/geo+json"),
        ("Shoreline", key+"_shore.geojson", json.dumps(files[key+"_shore"]), "application/geo+json"),
        ("Change GeoTIFF", method+"_change.tif", files[method+"_change"], "image/tiff"),
        ("Seasonal CSV", "seasonal.csv", files["seasonal"], "text/csv"),
        ("Agreement CSV", "agreement.csv", files["agreement"], "text/csv"),
        ("Change PNG", method+"_change.png", images[method+"_change"], "image/png"),
        ("RGB PNG", season+"_rgb.png", images["rgb_"+season], "image/png"),
        ("Shoreline PNG", key+"_rgb.png", images["rgb_"+key], "image/png")]
    for start in (0,4):
        for col, (title, name, content, mime) in zip(st.columns(4), items[start:start+4]):
            col.download_button(title, content, file_name=name, mime=mime, on_click="ignore", width="stretch")
    st.caption("GeoTIFF codes · 0 stable land · 1 stable water · 2 gained · 3 lost · 255 excluded. CSV tables cover both methods and dates.")

with st.expander("Methodology and limitations"):
    st.write("NDWI = (Green − NIR) / (Green + NIR). Fixed NDWI uses values above zero. Otsu maximizes between-class variance across 512 bins of valid NDWI for each full scene crop.")
    st.write(f"Both methods use the same predefined Khadakwasla reservoir polygon and {report['roi_valid_pixels']:,} common valid pixels within it. Each 10 m pixel covers 100 m². Invalid shoreline samples leave gaps in boundaries.")
    st.write("These are surface area estimates. Storage volume requires depth information. Without independent ground truth, the results cannot establish which method is more accurate.")
st.caption("Contains modified Copernicus Sentinel data (2024) · Based on [NDWI-WaterAnalysis](https://github.com/waveletswave/NDWI-WaterAnalysis) by Yiyun Song · MIT")
