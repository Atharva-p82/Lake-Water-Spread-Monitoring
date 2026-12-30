"""Khadakwasla paired analysis. Run from the project root with python -m scripts.seasonal."""
from pathlib import Path
from time import perf_counter_ns
import json
import numpy as np
import rasterio as rio
from rasterio.features import rasterize
from osgeo import gdal
from .ndwi_calculation import calculate_ndwi

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output/seasonal"
SEASONS = ("pre_monsoon", "post_monsoon")
METHODS = ("fixed", "otsu")
# Fixed envelope digitized on the paired 10 m grid, in (column, row).
# Stop at the western confluence (approx. column 460), excluding feeder channels.
OUTLINE = [
    (460,569),(500,555),(640,553),

    (686,501),(883,495),(940,411),(1095,378),(1150,347),
    (1170,210),(1255,200),(1260,122),(1380,122),(1400,61),
    (1475,61),(1558,131),(1515,220),(1460,292),(1340,285),
    (1325,346),(1290,469),(1200,533),(1010,555),(960,610),
    (805,645),(754,710),(630,710),(460,681)

]
ANCHOR = (160, 1440)  # row, column. SCL class 6 in both source scenes.


def reservoir_roi(shape, transform):
    if shape != (840, 1600) or transform != rio.transform.from_origin(355000, 2040600, 10, 10):
        raise ValueError("The reservoir envelope requires the bundled grid.")
    polygon = {"type": "Polygon", "coordinates": [[transform * p for p in OUTLINE + OUTLINE[:1]]]}
    return rasterize([polygon], out_shape=shape, transform=transform).astype(bool)


def otsu(values):
    """Maximize between-class variance using 512 equal bins and a strict > split."""
    if not values.size or not np.isfinite(values).all() or values.min() == values.max():
        raise ValueError("Otsu requires variable, finite observations.")
    # Right-closed bins agree with the strict > classification at every bin edge.
    bins = np.clip(np.ceil((values.astype(float) + 1) * 256).astype(int) - 1, 0, 511)
    hist = np.bincount(bins, minlength=512).astype(float)
    count = hist.cumsum()
    moment = (hist * np.arange(512)).cumsum()
    split = np.flatnonzero((count > 0) & (count < count[-1]))
    if not split.size:
        raise ValueError("All NDWI values occupy one bin.")
    left = count[split]
    score = (moment[split] * count[-1] - moment[-1] * left)**2 / (left * (count[-1] - left))
    return float((split[score.argmax()] + 1) / 256 - 1)


def classify(index, valid, roi, method):
    if method not in METHODS:
        raise ValueError(method)
    threshold = 0.0 if method == "fixed" else otsu(index[valid])
    full = valid & (index > threshold)
    return threshold, full, full & roi


def boundary(water, observed):
    """Only water edges touching observed land, never a NoData or ROI edge."""
    land = np.pad(observed & ~water, 1)
    return water & (land[:-2,1:-1] | land[2:,1:-1] | land[1:-1,:-2] | land[1:-1,2:])


def changes(before, after, observed, pixel_m2):
    # 0 land, 1 stable water, 2 gain, 3 loss, 255 invalid/outside.
    code = np.full(observed.shape, 255, np.uint8)
    code[observed] = 0
    code[observed & before & after] = 1
    code[observed & ~before & after] = 2
    code[observed & before & ~after] = 3
    land, stable, gain, loss = map(int, np.bincount(code[observed], minlength=4))
    delta = gain - loss
    area = pixel_m2 / 1e6
    return code, dict(unchanged_water_km2=round(stable*area, 6), gained_km2=round(gain*area, 6),
                      lost_km2=round(loss*area, 6), net_km2=round(delta*area, 6),
                      absolute_change_km2=round(abs(delta)*area, 6),
                      percent_change=100*delta/(stable+loss) if stable+loss else None)


def save(path, data, valid, transform):
    with rio.open(path, "w", driver="GTiff", count=1, dtype="uint8", nodata=255,
                  width=data.shape[1], height=data.shape[0], transform=transform,
                  crs="EPSG:32643", compress="deflate") as dst:
        dst.write(np.where(valid, data, 255).astype("uint8"), 1)


def load_pair(out):
    indices, images, dates = [], [], []
    valid = None
    for season in SEASONS:
        folder = ROOT / "data" / season
        dates.append(json.loads((folder / "metadata.json").read_text())["acquired_utc"][:10])
        paths = [folder / name for name in ("green.tif", "nir.tif")]
        for path in paths:
            with rio.open(path) as src:
                if valid is None:
                    transform = src.transform
                    valid = np.ones(src.shape, bool)
                if src.crs.to_epsg() != 32643 or src.transform != transform or src.shape != valid.shape:
                    raise ValueError("Mismatched input grid")
                valid &= src.read_masks(1) > 0
                if path == paths[1]:
                    images.append(src.read(1))
        target = out / (season + "_ndwi.tif")
        calculate_ndwi(str(paths[0]), str(paths[1]), str(target))
        with rio.open(target) as src:
            index = src.read(1)
            valid &= (src.read_masks(1) > 0) & np.isfinite(index)
            indices.append(index)
    return indices, images, dates, valid, transform


def benchmark(index, valid, roi):
    times = {m: [] for m in METHODS}
    results = {}
    for i in range(12):
        for method in METHODS[::1 if i % 2 else -1]:
            start = perf_counter_ns()
            result = classify(index, valid, roi, method)
            elapsed = (perf_counter_ns() - start) / 1e6
            if i >= 2:
                times[method].append(elapsed)
            results[method] = result
    return results, times


def analyze(out=OUT):
    from .seasonal_maps import overlay, change_map
    gdal.UseExceptions()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    indices, images, dates, valid, transform = load_pair(out)
    roi = reservoir_roi(valid.shape, transform)
    observed = roi & valid
    pixel_m2 = abs(transform.determinant)
    save(out / "roi.tif", roi, np.ones_like(valid), transform)
    report = dict(dates=dates, common_pixels=int(valid.sum()), roi_valid_pixels=int(observed.sum()),
                  pixel_m2=pixel_m2, anchor_lon_lat=[73.76336724, 18.43713202],
                  timing="Median of 10 alternating runs after two warmups per method. Threshold, full mask and ROI intersection only.",
                  change_codes={"0":"stable land","1":"stable water","2":"gain","3":"loss","255":"outside or invalid"})
    runs = [benchmark(index, valid, roi) for index in indices]
    for method, label in zip(METHODS, ["Fixed NDWI", "Otsu NDWI"]):
        records = report[method] = {}
        masks = []
        for i, season in enumerate(SEASONS):
            results, times = runs[i]
            threshold, full, water = results[method]
            if not water[ANCHOR]:
                raise ValueError("Reservoir anchor failed")
            masks.append(water)
            edge = boundary(water, observed)
            prefix = method + "_" + season
            save(out / (prefix + "_full.tif"), full, valid, transform)
            save(out / (prefix + "_water.tif"), water, observed, transform)
            save(out / (prefix + "_boundary.tif"), edge, observed, transform)
            record = records[season] = dict(threshold=threshold, full_pixels=int(full.sum()),
                water_pixels=int(water.sum()), area_km2=int(water.sum())*pixel_m2/1e6,
                median_ms=float(np.median(times[method])), trials_ms=times[method])
            overlay(out / (prefix + ".png"), label, dates[i], images[i], valid, roi, edge, record)
        code, records["change"] = changes(*masks, observed, pixel_m2)
        save(out / (method + "_change.tif"), code, observed, transform)
        change_map(out / (method + "_change.png"), label, dates, code, valid)
    (out / "results.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    return report


if __name__ == "__main__":
    from .verify_seasonal import verify
    result = analyze()
    verify(OUT)
    print(json.dumps(result, indent=2))
