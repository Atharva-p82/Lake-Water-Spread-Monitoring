"""Paired Sentinel-2 L2A SCL agreement. Run python -m scripts.reference."""
import json
from pathlib import Path
import numpy as np
import rasterio as rio
from rasterio.enums import Resampling
from .seasonal import ROOT, SEASONS, METHODS, analyze, save
from .verify_seasonal import verify
from .reference_figures import figures

OUT = ROOT / "output/reference"
NAMES = {"fixed": "Fixed NDWI", "otsu": "Adaptive Otsu"}


def ratio(n, d):
    return n / d if d else None


def metrics(tn, fp, fn, tp, pixel_area):
    return dict(tn=tn, fp=fp, fn=fn, tp=tp,
                agreement=ratio(tp+tn, tp+tn+fp+fn),
                precision=ratio(tp, tp+fp), recall=ratio(tp, tp+fn),
                f1=ratio(2*tp, 2*tp+fp+fn), iou=ratio(tp, tp+fp+fn),
                reference_km2=round((tp+fn)*pixel_area, 6),
                predicted_km2=round((tp+fp)*pixel_area, 6),
                difference_km2=round((fp-fn)*pixel_area, 6))


def check(row, ref, pred, area):
    # Independent set operations and harmonic mean, separate from histogram counts.
    both = np.count_nonzero(ref & pred)
    a, b = int(ref.sum()), int(pred.sum())
    union = np.count_nonzero(ref | pred)
    assert [row[k] for k in ("tp","tn","fp","fn")] == [both,len(ref)-union,b-both,a-both]
    precision = both/b if b else None
    recall = both/a if a else None
    f1 = 2/(1/precision+1/recall) if both else (0 if union else None)
    expected = [np.mean(ref == pred), precision, recall, f1, both/union if union else None,
                a*area, b*area, (b-a)*area]
    for key, value in zip(("agreement","precision","recall","f1","iou",
                           "reference_km2","predicted_km2","difference_km2"), expected):
        if value is None:
            assert row[key] is None
        else:
            assert np.isclose(row[key], value, atol=1e-10, rtol=0), key


def assess(work, out):
    """Use seasonal outputs from this run, never precomputed scores."""
    out.mkdir(parents=True, exist_ok=True)
    report = json.loads((work/"results.json").read_text())
    with rio.open(work/"roi.tif") as src:
        roi = src.read(1) == 1
        grid, crs, bounds = src.transform, src.crs, src.bounds
    pixel = abs(grid.determinant)/1e6
    valid = np.ones_like(roi)
    refs, sources = {}, {}
    for season in SEASONS:
        folder = ROOT/"data"/season
        meta = json.loads((folder/"metadata.json").read_text())
        with rio.open(folder/"scl.tif") as src:
            if (src.crs != crs or src.bounds != bounds or src.transform != grid*grid.scale(2)
                    or src.tags()["source_url"] != meta["sources"]["scl"]
                    or src.tags()["acquired"] != meta["acquired_utc"]):
                raise ValueError("SCL source or alignment mismatch")
            scl = src.read(1, out_shape=roi.shape, resampling=Resampling.nearest)
            np.testing.assert_array_equal(scl, src.read(1).repeat(2,0).repeat(2,1))
        valid &= np.isin(scl, [4,5,6])
        for band in ("green", "nir"):
            with rio.open(folder/(band+".tif")) as src:
                valid &= src.read_masks(1)>0
        refs[season] = scl == 6
        sources[season] = meta["sources"]["scl"]
    use = roi & valid
    if not use.any() or use.sum() != report["roi_valid_pixels"]:
        raise ValueError("Reference support differs from seasonal analysis")
    rows, maps = [], {}
    for season, date in zip(SEASONS, report["dates"]):
        ref = refs[season]
        save(out/(season+"_reference.tif"), ref, use, grid)
        for method in METHODS:
            with rio.open(work/f"{method}_{season}_water.tif") as src:
                assert src.crs == crs and src.transform == grid
                np.testing.assert_array_equal(src.read_masks(1)>0, use)
                water = src.read(1) == 1
            code = 2*ref.astype("uint8") + water
            counts = np.bincount(code[use], minlength=4)
            row = metrics(*map(int,counts), pixel)
            check(row, ref[use], water[use], pixel)
            assert row["predicted_km2"] == report[method][season]["area_km2"]
            rows.append(dict(date=date, method=NAMES[method], **row))
            maps[f"{method}_{season}"] = (code, valid, roi)
    result = dict(reference="Sentinel-2A L2A SCL 6 water vs 4/5 non-water, 20 m nearest to 10 m",
                  sources=sources, pixels=int(use.sum()), difference="prediction minus SCL",
                  rows=rows)
    figures(out, rows, maps)
    (out/"agreement.json").write_text(json.dumps(result, indent=2, allow_nan=False))
    return result


if __name__ == "__main__":
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        analyze(work)
        verify(work)
        result = assess(work, OUT)
    for row in result["rows"]:
        print(row)
    print("Common evaluation pixels", result["pixels"])
