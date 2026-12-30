"""Reference assessment graphics, shared by command-line and Streamlit."""
from PIL import Image, ImageDraw
from .seasonal_maps import font, render, NAVY, INVALID

COLORS = ["#e0e6e9", "#d94824", "#843ca2", "#1465ad"]
METRICS = ("precision","recall","f1","iou")


def canvas(title, subtitle):
    image = Image.new("RGB", (1440,860), "#f5f9fd")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0,0,1440,123), fill=NAVY)
    draw.text((40,17),title,font=font(40),fill="white")
    draw.text((40,76),subtitle,font=font(25),fill="#c3dcef")
    draw.text((40,813),"Khadakwasla   /   Contains modified Copernicus Sentinel data (2024)   /   SCL is a satellite reference",font=font(22),fill=NAVY)
    return image, draw


def figures(out, rows, maps):
    matrix, d = canvas("Agreement with Sentinel-2 SCL   /   Pixel counts",
                       "Rows = SCL reference     ·     Columns = NDWI prediction     ·     Water = SCL class 6")
    chart, c = canvas("Water agreement with Sentinel-2 SCL   /   Percent",
                      "Fixed NDWI (blue) and Adaptive Otsu (teal)     ·     Common reservoir observations")
    for i, (row, (key, (code, valid, roi))) in enumerate(zip(rows,maps.items())):
        title = row["method"]+"    /    "+row["date"]
        x, y = 40+704*(i%2), 148+325*(i//2)
        d.text((x,y),title,font=font(30),fill=NAVY)
        for j, label in enumerate(("Land","Water")):
            d.text((x+262+j*242,y+65),label,font=font(24),anchor="mm",fill=NAVY)
            d.text((x,y+128+j*92),label,font=font(24),anchor="lm",fill=NAVY)
        for k, name in enumerate(("tn","fp","fn","tp")):
            a, b = x+144+242*(k%2), y+86+92*(k//2)
            d.rectangle((a,b,a+233,b+83),fill=COLORS[k])
            d.text((a+117,b+42),f"{name.upper()}  {row[name]:,}",anchor="mm",
                   font=font(27),fill=NAVY if not k else "white")
        frame = Image.new("RGB",(roi.shape[1],roi.shape[0]),"#fafafa")
        for k, color in enumerate(COLORS):
            frame.paste(color,mask=Image.fromarray(roi & valid & (code==k)))
        frame.paste("#e1b85a",mask=Image.fromarray(roi & ~valid))
        render(out/(key+".png"),title,"Khadakwasla   /   Water classification relative to Sentinel-2 SCL class 6",
               frame,list(zip(COLORS,["TN land","FP NDWI only","FN SCL only","TP water"]))+
               [("#e1b85a","Invalid"),("#fafafa","Outside ROI")])
        x = 40+704*(i//2)
        if not i%2:
            c.text((x,150),row["date"],font=font(32),fill=NAVY)
            for j in range(5):
                c.text((x+115*j,211),str(25*j),font=font(20),fill=NAVY)
        for j, metric in enumerate(METRICS):
            y = 247+139*j
            if not i%2:
                c.text((x,y),["Precision","Recall","F1-score","IoU"][j],font=font(24),fill=NAVY)
            y += 35+38*(i%2)
            value = row[metric]
            c.rectangle((x,y,x+460,y+26),fill="#e1eaf2")
            if value:
                c.rectangle((x,y,x+460*value,y+26),fill=["#1465ad","#00796e"][i%2])
            c.text((x+480,y),f"{value:.2%}" if value is not None else "N/A",font=font(24),fill=NAVY)
    matrix.save(out/"matrices.png")
    chart.save(out/"scores.png")
