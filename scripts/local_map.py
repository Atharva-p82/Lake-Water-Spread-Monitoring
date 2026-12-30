"""Self-contained Leaflet map with an optional OpenStreetMap layer."""
from base64 import b64encode
import json
from .seasonal import ROOT


def map_html(files, method, season):
    assets = ROOT/"assets/leaflet"
    js = (assets/"leaflet.js").read_text(encoding="utf8").split("//# sourceMappingURL")[0]
    css = (assets/"leaflet.css").read_text(encoding="utf8")
    for icon in (assets/"images").glob("*.png"):
        css = css.replace("images/"+icon.name,"data:image/png;base64,"+b64encode(icon.read_bytes()).decode())
    key = method+"_"+season
    jpeg,bounds = files[season]
    data = dict(image="data:image/jpeg;base64,"+b64encode(jpeg).decode(),bounds=bounds,
                water=files[key+"_water"],shore=files[key+"_shore"],
                gain=files[method+"_gain"],loss=files[method+"_loss"])
    return """<!doctype html><html><head><meta charset="utf-8"><style>""" + css + """
    body{margin:0}#map{height:506px;background:#e4ebf2}
    .leaflet-control-layers{font:14px/1.8 Arial;color:#102e4d}
    #status{background:#112d47;color:white;font:14px/32px Arial;padding:0 12px}
    </style></head><body><div id="map"></div><div id="status"></div>
    <script>""" + js + "</script><script>const data="+json.dumps(data,separators=(",",":"))+""";
    const map=L.map('map',{preferCanvas:true,zoomSnap:0.25,maxZoom:19,minZoom:10});
    const local=L.imageOverlay(data.image,data.bounds,{attribution:'Modified Copernicus Sentinel data (2024)'}).addTo(map);
    const osm=L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{
        attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',maxZoom:19});
    const statusBox=document.getElementById('status');
    const message='Local Sentinel-2 RGB   |   Drag to pan and scroll to zoom';
    statusBox.textContent=message;
    const water=L.geoJSON(data.water,{style:{stroke:false,fillColor:'#008be8',fillOpacity:0.46},
      onEachFeature:(f,l)=>l.bindTooltip(f.properties.date+' / '+f.properties.total_km2+' km² total')}).addTo(map);
    const shore=L.geoJSON(data.shore,{style:{color:'#ffda28',weight:2.3},interactive:false}).addTo(map);
    const change=(g,color)=>L.geoJSON(g,{style:{color,weight:1,fillOpacity:0.93},interactive:false});
    const gain=change(data.gain,'#10e983'), loss=change(data.loss,'#ff3329');
    L.control.layers({'Sentinel-2 RGB':local,'OpenStreetMap (online)':osm},
      {'Water polygons':water,'Observed shoreline':shore,'Gained water':gain,'Lost water':loss},
      {collapsed:false}).addTo(map);
    L.control.scale({imperial:false}).addTo(map);
    map.on('baselayerchange',()=>statusBox.textContent=map.hasLayer(osm)?'OpenStreetMap   |   Online basemap':message);
    osm.on('tileerror',()=>{if(map.hasLayer(osm)){
      map.removeLayer(osm);local.addTo(map);statusBox.textContent='Tiles unavailable · Restored local Sentinel-2 RGB';
    }});
    function fit(){map.invalidateSize();map.fitBounds(water.getBounds(),{paddingTopLeft:[24,26],paddingBottomRight:[230,26]});}
    new ResizeObserver(()=>{if(map.getContainer().clientWidth)fit()}).observe(map.getContainer());
    fit();
    </script></body></html>"""
