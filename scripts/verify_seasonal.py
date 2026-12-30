"""Re-read exported files and cross-check against the original band values."""
import json
import numpy as np
import rasterio as rio
from PIL import Image


def check_threshold(values, threshold):
    # Independent search by minimizing total within-class sum of squares.
    hist = np.histogram(-values, bins=512, range=(-1, 1))[0][::-1]
    x = np.arange(512, dtype=float)
    def cost(weights):
        return np.dot(weights, (x - np.average(x, weights=weights))**2)
    scores = []
    for k in range(1, 512):
        if hist[:k].sum() and hist[k:].sum():
            scores.append((cost(hist*(x < k)) + cost(hist*(x >= k)), k))
    best = min(scores)[0]
    assert any(k/256-1 == threshold and np.isclose(score, best, rtol=1e-12)
               for score, k in scores)


def verify(out):
    from .seasonal import ROOT, SEASONS, METHODS
    report = json.loads((out / "results.json").read_text())
    def read(path):
        with rio.open(path) as src:
            assert src.crs.to_epsg() == 32643 and src.shape == (840, 1600)
            assert src.transform == rio.transform.from_origin(355000, 2040600, 10, 10)
            return src.read(1)
    roi = read(out / "roi.tif") == 1
    bands = [[read(ROOT / "data" / season / name).astype(float)
              for name in ("green.tif", "nir.tif")] for season in SEASONS]
    valid = np.logical_and.reduce([band > 0 for pair in bands for band in pair])
    observed = roi & valid
    assert valid.sum() == report["common_pixels"] == 1323784
    assert observed.sum() == report["roi_valid_pixels"]
    for method in METHODS:
        pair = []
        for season, (g, n), baseline in zip(SEASONS, bands, [94737, 100512]):
            prefix = method + "_" + season
            row = report[method][season]
            t = row["threshold"]
            index = ((g[valid]-n[valid])/(g[valid]+n[valid])).astype("float32")
            np.testing.assert_array_equal(read(out / (season + "_ndwi.tif"))[valid], index)
            if method == "otsu":
                check_threshold(index, t)
            else:
                assert t == 0 and row["full_pixels"] == baseline
            expected = (g-n) > t*(g+n)
            assert row["full_pixels"] == expected[valid].sum()
            actual = read(out / (prefix + "_water.tif"))
            np.testing.assert_array_equal(read(out / (prefix + "_full.tif")), np.where(valid, expected, 255))
            np.testing.assert_array_equal(actual, np.where(observed, expected, 255))
            count = np.count_nonzero(actual == 1)
            assert count == row["water_pixels"] and count/10000 == row["area_km2"]
            edge = read(out / (prefix + "_boundary.tif"))
            assert np.any(edge == 1) and np.all(actual[edge == 1] == 1)
            pair.append(actual[observed])
        a, b = pair
        counts = np.bincount(2*a+b, minlength=4)
        land, gain, loss, stable = map(int, counts)
        stats = report[method]["change"]
        assert gain-loss == int(b.sum())-int(a.sum())
        for key, pixels in zip(["gained","lost","unchanged_water","net","absolute_change"],
                               [gain,loss,stable,gain-loss,abs(gain-loss)]):
            assert stats[key+"_km2"] == pixels/10000
        assert np.isclose(stats["percent_change"], 100*(gain-loss)/(stable+loss))
        code = read(out / (method+"_change.tif"))
        np.testing.assert_array_equal(code[observed], np.array([0,2,3,1])[2*a+b])
        assert np.all(code[~observed] == 255)
        for suffix in (*SEASONS, "change"):
            with Image.open(out / (method+"_"+suffix+".png")) as image:
                assert image.size == (1600,1070)
                image.verify()
    print("Verified thresholds, masks, areas, changes and six PNG files.")
