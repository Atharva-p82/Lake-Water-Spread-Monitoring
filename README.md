# Lake Boundary Extraction and Water Spread Monitoring

**Atharva Pawar · CS24B1044 · IIIT Raichur · Project 10**

## Run both samples

Extract the ZIP. Open Miniconda PowerShell in the extracted Lake-Water-Spread-Monitoring folder containing main.py and environment.yml. On Windows, enable filename extensions if needed. Use a fresh environment name as supplied. One-time setup requires internet access for conda-forge and PyPI.

~~~powershell
conda create -n lake10-final --file environment.yml --override-channels -c conda-forge -y -q
conda activate lake10-final
python -m pip check
~~~

On subsequent visits activate the same environment. From the project root launch with one command.

~~~powershell
streamlit run main.py
~~~

Open http://127.0.0.1:8510 in a browser. Wait for the verified run message. Both seasons and methods run automatically. Click **Run Analysis** to repeat from the included bands. Choose Fixed NDWI or Adaptive Otsu in the sidebar. In Interactive Map select the season and use the download buttons. Local imagery works offline. Only the optional OpenStreetMap layer needs internet. No keys, satellite downloads or paid services are needed. Stop with Ctrl+C.

For optional independent numerical checks from this same directory run the following commands. They create output/seasonal and output/reference. The dashboard uses temporary files and requires neither folder.

~~~powershell
python -m scripts.seasonal
python -m scripts.reference
~~~

## Study and objectives

Khadakwasla Reservoir supplies a useful test of how changing illumination, land cover and water conditions affect shoreline mapping. How much of the observed water footprint changed between the pre-monsoon and post-monsoon images, and how sensitive is that estimate to the NDWI threshold? The application measures surface extent, separates local gains from losses and compares each classification with a same-date satellite reference.

The original NDWI project supplied the index calculation and fixed-threshold starting point. This contribution pairs two aligned Indian scenes, applies a shared observation mask, compares Otsu and fixed segmentation, isolates a reservoir corridor, measures transitions, audits reference agreement and provides offline maps and GIS downloads.

![Seasonal dashboard](screenshots/fixed.png)

## Data and provenance

Khadakwasla Reservoir, Pune, Maharashtra, India. Sentinel-2A MSI Level-2A tile 43QCA. Each 1600 × 840 crop has 10 m pixels in WGS 84 / UTM zone 43N (EPSG:32643). Bounds in metres are west 355000, south 2032200, east 371000 and north 2040600. The native 20 m scene classification layer (SCL) has 800 × 420 cells. Each sample folder contains green.tif (B03), nir.tif (B08), scl.tif, rgb.tif and two metadata files with source identifiers and processing details.

- [2024-05-03 Earth Search scene](https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a/items/S2A_43QCA_20240503_0_L2A) · [B04](https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/43/Q/CA/2024/5/S2A_43QCA_20240503_0_L2A/B04.tif) · [B03](https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/43/Q/CA/2024/5/S2A_43QCA_20240503_0_L2A/B03.tif) · [B02](https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/43/Q/CA/2024/5/S2A_43QCA_20240503_0_L2A/B02.tif) · [B08](https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/43/Q/CA/2024/5/S2A_43QCA_20240503_0_L2A/B08.tif) · [SCL](https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/43/Q/CA/2024/5/S2A_43QCA_20240503_0_L2A/SCL.tif)
- [2024-11-19 Earth Search scene](https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a/items/S2A_43QCA_20241119_0_L2A) · [B04](https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/43/Q/CA/2024/11/S2A_43QCA_20241119_0_L2A/B04.tif) · [B03](https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/43/Q/CA/2024/11/S2A_43QCA_20241119_0_L2A/B03.tif) · [B02](https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/43/Q/CA/2024/11/S2A_43QCA_20241119_0_L2A/B02.tif) · [B08](https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/43/Q/CA/2024/11/S2A_43QCA_20241119_0_L2A/B08.tif) · [SCL](https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/43/Q/CA/2024/11/S2A_43QCA_20241119_0_L2A/SCL.tif)

The provider already applied the bottom-of-atmosphere offset. Reflectance is DN × 0.0001. The common factor cancels in NDWI. The RGB display uses red/green/blue B04/B03/B02, clipped to 0–0.30 reflectance and raised to power 1/1.6 after normalization. Invalid cells are transparent. The NIR display is grayscale. No display stretch affects classification.

## Architecture and workflow

1. Streamlit main.py reads both local samples. GDAL and NumPy compute NDWI = (B03 − B08) / (B03 + B08). Zero sums are excluded. Rasterio checks grid alignment and masks.
2. Only nonzero valid bands with SCL 4, 5 or 6 on both dates are retained. Nearest-neighbour alignment repeats each SCL cell into 2 × 2 cells. The shared crop has 1,323,784 usable pixels. The same predefined reservoir polygon, ending at the western confluence, retains 199,226 valid cells. Disconnected detections inside the corridor are retained.
3. Fixed NDWI uses a strict threshold above zero. Otsu selects a separate threshold for each date by maximizing between-class variance across 512 bins of the valid full crop. Both masks are intersected with the same ROI. Only observed water–land edges count as shoreline.
4. Each classified cell contributes 100 m². Area in km² = count / 10,000. New water = November only, lost water = May only, stable water = intersection. Net change = gained − lost. Relative change = 100 × net / May area.
5. The reference module checks SCL class 6 against each prediction. Pillow draws overlays and charts. Shapely validates Rasterio polygons and linework. The dashboard runs verification before showing the result. Switching algorithms reuses that session's calculations.
6. Leaflet displays local imagery projected for the web map. Toggle water, shoreline, gains and losses. The optional online layer credits [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). Download WGS 84 GeoJSON, projected change GeoTIFF, seasonal and agreement CSVs or PNGs. Area attributes come from UTM. GeoTIFF codes are 0 stable land, 1 stable water, 2 gain, 3 loss and 255 excluded.

![Interactive reservoir map](screenshots/map_otsu.png)

## Experimental results

| Measurement | Fixed NDWI | Adaptive Otsu |
|---|---:|---:|
| May threshold | 0 | 0.21484375 |
| November threshold | 0 | −0.08984375 |
| May km² | 8.9925 | 8.8850 |
| November km² | 9.4649 | 9.5225 |
| Net increase km² | 0.4724 | 0.6375 |
| Relative increase | 5.25% | 7.18% |
| Gained km² | 0.4811 | 0.6380 |
| Lost km² | 0.0087 | 0.0005 |
| Stable water km² | 8.9838 | 8.8845 |

The isolated Windows test measured median classification times of 1.60 and 2.15 ms for fixed NDWI and 37.70 and 45.09 ms for Otsu (May then November). Each median covers ten alternating trials after two warm-ups. The timer includes threshold selection, classification and ROI intersection and excludes I/O, NDWI and rendering. Times depend on workload.

## Reference agreement

Water is positive. TP and TN denote agreement, FP means NDWI-only water and FN means SCL-only water. Overall agreement = (TP + TN) / N. Precision = TP / (TP + FP). Recall = TP / (TP + FN). F1 = 2TP / (2TP + FP + FN). IoU = TP / (TP + FP + FN). Undefined ratios display as N/A.

| Date and method | TP | TN | FP | FN | Agreement | Precision | Recall | F1 | IoU |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2024-05-03 Fixed NDWI | 87841 | 105166 | 2084 | 4135 | 96.88% | 97.68% | 95.50% | 96.58% | 93.39% |
| 2024-05-03 Adaptive Otsu | 86964 | 105364 | 1886 | 5012 | 96.54% | 97.88% | 94.55% | 96.19% | 92.65% |
| 2024-11-19 Fixed NDWI | 94020 | 96215 | 629 | 8362 | 95.49% | 99.34% | 91.83% | 95.44% | 91.27% |
| 2024-11-19 Adaptive Otsu | 94540 | 96159 | 685 | 7842 | 95.72% | 99.28% | 92.34% | 95.68% | 91.73% |

SCL water area was 9.1976 km² in May and 10.2382 km² in November. Fixed NDWI had higher IoU in May. Otsu had higher IoU in November. Both methods estimated less water than SCL on both dates. The moving threshold changes which marginal cells count as water, contributing to the difference in seasonal estimates.

## Limitations and future work

SCL comes from the same satellite observations and contributes to validity filtering. A repeated 20 m class adds no spatial detail. Agreement does not validate real-world accuracy. Mixed shoreline pixels, missing observations, the chosen confluence cutoff and the predefined ROI affect areas. Two snapshots cannot establish a trend or measure storage volume. Future work could use multi-temporal monitoring, additional reservoirs and independent ground-truth validation.

## Files and credits

- main.py and .streamlit/config.toml provide the interface and local server settings. Use the project root as the working directory.
- scripts/ contains index calculation, seasonal analysis, graphics, reference scoring, verification, vector export and map code. data/ contains the paired observations. screenshots/ illustrates the interface.
- environment.yml installs the Python 3.11 stack. Conda supplies NumPy, Rasterio and GDAL together from conda-forge. Pip installs Pillow, Shapely and Streamlit within that environment. requirements.txt records direct versions. Tested with Conda 26.10.0. Use a current Miniconda supporting YAML files with conda create. Keep Python assertions enabled for verification.
- [Test report](TEST_REPORT.md) records extracted-package checks.
- Adapted from [NDWI-WaterAnalysis](https://github.com/waveletswave/NDWI-WaterAnalysis) by Yiyun Song, 2024. Original [MIT license and copyright](LICENSE) retained. Student enhancements by Atharva Pawar.
- Local [Leaflet 1.9.4](https://leafletjs.com/) assets retain their [BSD 2-Clause license](assets/leaflet/LICENSE).
- Contains modified Copernicus Sentinel data (2024). Earth Search and the public Sentinel COG collection provide the linked sources.
