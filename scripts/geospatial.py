"""Geographic products derived from seasonal analysis, without changing classification."""
import csv
from io import StringIO, BytesIO
import json
import numpy as np
import rasterio as rio
from rasterio.features import shapes, rasterize
from rasterio.warp import transform, reproject, calculate_default_transform, transform_bounds
from PIL import Image, ImageFilter
import shapely as sh
from shapely.geometry import shape, mapping
from .seasonal import ROOT, SEASONS, METHODS


def polygons(mask, grid):
    parts = []
    for geometry, _ in shapes(mask.astype("uint8"), mask=mask, transform=grid, connectivity=4):
        fixed = sh.make_valid(shape(geometry), method="structure", keep_collapsed=False)
        parts.extend(sh.get_parts(fixed))
    if parts:
        np.testing.assert_array_equal(rasterize(parts, out_shape=mask.shape, transform=grid), mask)
    assert sum(p.area for p in parts) == int(mask.sum())*abs(grid.determinant)
    return parts


def shoreline(data, grid):
    """Emit only shared sides between a 1 and a 0. Ignore 255 and crop edges."""
    segments = []
    for axis in (0,1):
        a, b = (data[:-1], data[1:]) if axis == 0 else (data[:,:-1], data[:,1:])
        y, x = np.where(((a==1)&(b==0)) | ((a==0)&(b==1)))
        start = np.column_stack(grid*(x+axis, y+1-axis))
        end = np.column_stack(grid*(x+1, y+1))
        segments.append(np.stack([start,end],axis=1))
    lines = np.concatenate(segments)
    if not len(lines):
        return []
    merged = sh.line_merge(sh.multilinestrings(sh.linestrings(lines)))
    assert merged.length == len(lines)*10
    return list(sh.get_parts(merged))


def convert(geoms, source, target):
    def project(xy):
        return np.column_stack(transform(source, target, xy[:,0], xy[:,1]))
    return sh.transform(geoms, project)


def collection(parts, attrs):
    features = []
    if parts:
        geo = convert(parts,32643,4326)
        assert sh.is_valid(geo).all()
        back = convert(geo,4326,32643)
        np.testing.assert_allclose(sh.area(parts),sh.area(back),rtol=0,atol=0.001)
        np.testing.assert_allclose(sh.get_coordinates(parts),sh.get_coordinates(back),atol=1e-5,rtol=0)
        for part, geographic in zip(parts, geo):
            measure = {"area_m2":part.area} if part.geom_type=="Polygon" else {"length_m":part.length}
            features.append(dict(type="Feature",geometry=mapping(geographic),properties={**attrs,**measure}))
    return dict(type="FeatureCollection", features=features)


def encode(image, fmt="PNG"):
    buf = BytesIO()
    image.save(buf,format=fmt,quality=90,compress_level=2)
    return buf.getvalue()


def imagery(folder):
    with rio.open(folder/"rgb.tif") as src:
        rgba = src.read()
        assert src.crs.to_epsg()==32643 and src.count==4
        grid,w,h = calculate_default_transform(src.crs,3857,src.width,src.height,*src.bounds)
        dest = np.zeros((4,h,w),dtype="uint8")
        reproject(rgba,dest,src_transform=src.transform,src_crs=src.crs,
                  dst_transform=grid,dst_crs=3857)
        west,south,east,north = transform_bounds(3857,4326,*rio.transform.array_bounds(h,w,grid))
    def background(bands):
        image = Image.fromarray(bands[:3].transpose(1,2,0))
        image.paste("#dadfe6",mask=Image.fromarray(bands[3]==0))
        return image
    return background(rgba),encode(background(dest),"JPEG"),[[south,west],[north,east]]


def csv_bytes(rows):
    buf = StringIO()
    writer = csv.DictWriter(buf,fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf8")


def products(out, report, images):
    files, rows = {}, []
    for i, season in enumerate(SEASONS):
        rgb, jpeg, bounds = imagery(ROOT/"data"/season)
        images["rgb_"+season] = encode(rgb)
        files[season] = (jpeg,bounds)
        for method in METHODS:
            key = method+"_"+season
            record = report[method][season]
            attrs = dict(date=report["dates"][i],algorithm=method,threshold=record["threshold"],
                         total_km2=record["area_km2"])
            rows.append({**attrs,"pixels":record["water_pixels"],"median_ms":record["median_ms"],
                         **report[method]["change"]})
            with rio.open(out/(key+"_water.tif")) as src:
                data, grid = src.read(1), src.transform
            parts = polygons(data==1,grid)
            assert sum(p.area for p in parts)/1e6 == attrs["total_km2"]
            lines = shoreline(data,grid)
            files[key+"_water"] = collection(parts,attrs)
            files[key+"_shore"] = collection(lines,attrs)
            with rio.open(out/(key+"_boundary.tif")) as src:
                line = src.read(1)==1
            overlay = rgb.copy()
            overlay.paste("#ffcf24",mask=Image.fromarray(line.astype("uint8")*255).filter(ImageFilter.MaxFilter(3)))
            images["rgb_"+key] = encode(overlay)
    for method in METHODS:
        path = out/(method+"_change.tif")
        with rio.open(path,"r+") as src:
            src.update_tags(classes="0 stable land, 1 stable water, 2 gained, 3 lost, 255 excluded",
                            dates=" / ".join(report["dates"]), method=method)
            data = src.read(1)
            for val,name in [(2,"gain"),(3,"loss")]:
                files[method+"_"+name] = collection(polygons(data==val,src.transform),{})
        files[method+"_change"] = path.read_bytes()
    files["seasonal"] = csv_bytes(rows)
    files["agreement"] = csv_bytes(report["reference"]["rows"])
    return files
