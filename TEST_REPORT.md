# Extracted submission acceptance | Project 10

Atharva Pawar · CS24B1044 · IIIT Raichur · 30 December 2026

**PASS for the tested application on Windows 11 Home 10.0.26300, x64.** Manual student review remains pending. Tests used a clean ZIP extraction under the Windows temporary directory with no generated output, empty PYTHONPATH and user site disabled. The interpreter search path contained only the working directory and the fresh Conda installation. The application reads bundled paths relative to its source. There was no physical disconnection or OS-level filesystem sandbox.

## Commands and versions

Conda 26.10.0 created lake10-final in 128.72 seconds. Python 3.11.18, NumPy 2.4.6, GDAL 3.12.3, Rasterio 1.4.4, Pillow 13.0.0, Shapely 2.2.0, Streamlit 1.69.0 and bundled Leaflet 1.9.4.

~~~powershell
conda create -n lake10-final --file environment.yml --override-channels -c conda-forge -y -q
conda activate lake10-final
python -m pip check
streamlit run main.py
~~~

The browser test targeted the extracted server on 127.0.0.1 port 8510. The two independent CLI checks ran from a second activated shell.

~~~powershell
python -m scripts.seasonal
python -m scripts.reference
~~~

## Observed checks

| Test | Expected and observed | Status |
|---|---|---|
| Clean start and rerun | Both dates processed in new temporary folders. First tab available after 10.574 s. Run Analysis reached verification after 11.674 s. | Pass |
| Dynamic calculation | Excluding one May water observation in memory reduced fixed count 89,925 → 89,924 and Otsu 88,850 → 88,849. Disk files unchanged. | Pass |
| Six tabs | Edge decoded 1 water map, 4 boundary/mask images, 8 satellite/index images and 6 assessment graphics. Both comparison tables and the interactive map rendered. | Pass |
| Offline interaction | External browser requests blocked, Python HTTP proxies pointed at a closed local endpoint. Switched algorithm and date, toggled water, shoreline, gain and loss, zoomed and panned. Blocked tiles restored local RGB. | Pass |
| Eight downloads | Reopened 44 water polygons and 175 shoreline lines for fixed May in EPSG:4326 via GDAL. Valid geometries. Compared change GeoTIFF pixel-for-pixel, checked both CSVs and decoded three PNGs. | Pass |
| Geometry and boundary | All four projected polygon sets reproduce the masks and areas. Water–land edges exclude invalid and ROI cutoffs. | Pass |
| Independent checks | Seasonal 5.93 s and reference 6.97 s, both exit 0. Matched previous results except variable timings. All 20 agreement scores recomputed from counts, no rounding discrepancies. | Pass |

## Expected and observed results

Values below matched the supplied benchmark exactly at the displayed precision. Classification timings are actual medians in milliseconds, excluding reading, index creation and rendering.

| Method | May km² | November km² | Increase km² | Increase | Gain | Loss | Stable km² | May / Nov ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Fixed | 8.9925 | 9.4649 | 0.4724 | 5.25% | 0.4811 | 0.0087 | 8.9838 | 1.60 / 2.15 |
| Otsu | 8.8850 | 9.5225 | 0.6375 | 7.18% | 0.6380 | 0.0005 | 8.8845 | 37.70 / 45.09 |

| Date and method | TP | TN | FP | FN | Agreement | Precision | Recall | F1 | IoU |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2024-05-03 Fixed NDWI | 87841 | 105166 | 2084 | 4135 | 96.88% | 97.68% | 95.50% | 96.58% | 93.39% |
| 2024-05-03 Adaptive Otsu | 86964 | 105364 | 1886 | 5012 | 96.54% | 97.88% | 94.55% | 96.19% | 92.65% |
| 2024-11-19 Fixed NDWI | 94020 | 96215 | 629 | 8362 | 95.49% | 99.34% | 91.83% | 95.44% | 91.27% |
| 2024-11-19 Adaptive Otsu | 94540 | 96159 | 685 | 7842 | 95.72% | 99.28% | 92.34% | 95.68% | 91.73% |

SCL is a related satellite reference with 199,226 common cells, not independent field validation.

## Terminal excerpts

~~~text
No broken requirements found.
Verified thresholds, masks, areas, changes and six PNG files.
Common evaluation pixels 199226
offline fallback passed
Six tabs, two seasons and algorithms verified
All exported files passed
All extracted files match ZIP
All seasonal and SCL numbers match
~~~

## Notes

An initial Conda command encountered default-channel terms. The documented override avoids those channels. A PyPI DNS failure was resolved by reinstalling into a new environment. The browser harness was adjusted to wait for metric rendering. A GDAL Memory driver deprecation warning did not affect geometry checks. Packaging excludes the test harness and its dependencies. No outstanding functional failure was observed. Other platforms and independent field accuracy are untested.
