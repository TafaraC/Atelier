"""Portable documents and interchange formats derived from saved project records."""
import csv
import io
import json
import math
import re
import struct
import zipfile
from html import escape
from urllib.parse import quote
from xml.etree import ElementTree as ET

from .geometry import Camera, faces, rotate

CHAPTERS = {"Levels": ("level",), "Characters": ("character", "faction", "graph"),
            "History and lore": ("timeline", "event", "era", "lore")}
LINKS = {"parent", "asset", "layer", "source", "target", "entity", "track"}


def descendants(rows, root):
    for row in rows.values():
        if row.get("parent") == root:
            yield row
            yield from descendants(rows, row["id"])


def markdown_bundle(doc, store):
    rows = doc["records"]
    paths = {}
    for index, row in enumerate(rows.values()):
        stem = re.sub(r"[^\w-]+", "-", row["name"]).strip("-")[:64] or "record"
        paths[row["id"]] = ("README.md" if row["id"] == doc["id"] else
                            f"{index:04d}-{stem}.md")
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        assets = {}
        for row in rows.values():
            if row["kind"] != "asset":
                continue
            digest = row["hash"]
            if digest not in assets:
                data = store.blob(digest)
                path = "assets/" + digest + (".gif" if data.startswith(b"GIF") else ".png")
                assets[digest] = path
                archive.writestr(path, data)
            paths[row["id"]] = assets[digest]

        def link(key):
            name = rows[key]["name"].replace("[", r"\[").replace("]", r"\]")
            return f"[{name}]({quote(paths[key])})"

        for key, r in rows.items():
            if r["kind"] == "asset":
                continue
            lines = ["# " + r["name"], "", r["kind"].title(), ""]
            for k, v in r.items():
                if k in ("id", "name", "kind") or v == "":
                    continue
                if k == "refs":
                    value = ", ".join(link(ref) for ref in v)
                elif k in LINKS and v in rows:
                    value = ("!" if k == "asset" else "") + link(v)
                else:
                    value = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
                lines.extend(["## " + k.replace("_", " ").title(), "", value, ""])
            children = [i for i, item in rows.items() if item.get("parent") == key or
                        (key == doc["id"] and i != key and not item.get("parent") and item["kind"] != "asset")]
            if children:
                lines.extend(["## Contents", "", *("- " + link(i) for i in children)])
            archive.writestr(paths[key], "\n".join(lines))
    return output.getvalue()


def csv_data(header, records):
    buf = io.StringIO(newline="")
    writer = csv.writer(buf)
    writer.writerow(header)
    for row in records:
        writer.writerow(["'" + v if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@")) else v for v in row])
    return buf.getvalue().encode("utf-8-sig")


def table(doc, board):
    rows = doc["records"]
    children = list(descendants(rows, board["id"]))
    if board["kind"] == "timeline":
        entries = sorted((r for r in children if r["kind"] == "entry"), key=lambda r: (r["track"], r["start"]))
        return csv_data(("Track", "Event or era", "Type", "Start", "End", "Unit"),
                        ((rows[r["track"]]["name"], rows[r["entity"]]["name"], rows[r["entity"]]["kind"],
                          r["start"], r["end"], board.get("unit", "years")) for r in entries))
    return csv_data(("Source ID", "Source", "Target ID", "Target", "Relationship", "Direction"),
                    ((r["source"], rows[r["source"]]["name"], r["target"], rows[r["target"]]["name"],
                      r["name"], r.get("direction", "")) for r in children if r["kind"] == "edge"))


def blockout(doc, board, scale):
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("Metres per world unit must be positive.")
    scene = {"asset": {"version": "2.0", "generator": "Game Studio"}, "scene": 0,
             "scenes": [{"name": board["name"]}], "nodes": [], "meshes": [],
             "accessors": [], "bufferViews": [], "materials": []}
    binary = bytearray()
    rows = doc["records"]
    for r in descendants(rows, board["id"]):
        if r["kind"] != "object" or rows.get(r.get("layer"), {}).get("hidden"):
            continue
        node = {"name": r["name"], "extras": {"shape": r["shape"]}}
        axes = [rotate(p, r["rotation"]) for p in ((1,0,0),(0,1,0),(0,0,1))]
        node["matrix"] = [v for axis in axes for v in (*axis, 0)] + [n*scale for n in r["pos"]] + [1]
        scene["nodes"].append(node)
        if r["shape"] in ("Text","Marker","Image"):
            continue
        if r["shape"] in ("Route","Sketch"):
            vertices = r.get("points", [])
            mode = 3
        else:
            polygons = faces(dict(r, pos=[0,0,0], rotation=[0,0,0]))
            vertices = []
            # Face winding is immaterial on the drafting canvas. Mesh importers
            # use it for lighting, so orient each triangle away from the interior.
            points = [v for poly in polygons for v in poly]
            inside = [sum(axis) / len(points) for axis in zip(*points)]
            for poly in polygons:
                for i in range(1, len(poly) - 1):
                    a, b, c = poly[0], poly[i], poly[i + 1]
                    u = [y - x for x, y in zip(a, b)]
                    v = [y - x for x, y in zip(a, c)]
                    normal = [u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]]
                    if not any(normal):
                        continue
                    inward = sum(n * (x-y) for n,x,y in zip(normal,inside,a)) > 0
                    vertices.extend((a,c,b) if inward else (a,b,c))
            mode = 4
        if not vertices:
            continue
        vertices = [[n*scale for n in v] for v in vertices]
        start = len(binary)
        for v in vertices:
            binary.extend(struct.pack("<3f", *v))
        idx = len(scene["accessors"])
        scene["bufferViews"].append({"buffer":0,"byteOffset":start,"byteLength":len(binary)-start,"target":34962})
        scene["accessors"].append({"bufferView":idx,"componentType":5126,"count":len(vertices),"type":"VEC3",
                                  "min":list(map(min,zip(*vertices))),"max":list(map(max,zip(*vertices)))})
        colour = r.get("colour","#888888")
        rgb = [int(colour[i:i+2],16)/255 for i in (1,3,5)] if re.fullmatch(r"#[\da-fA-F]{6}",colour) else [.5]*3
        scene["materials"].append({"doubleSided":True,"pbrMetallicRoughness":{"baseColorFactor":rgb+[1],"metallicFactor":0}})
        scene["meshes"].append({"name":r["name"],"primitives":[{"attributes":{"POSITION":idx},"mode":mode,"material":idx}]})
        node["mesh"] = idx
    if scene["nodes"]:
        scene["scenes"][0]["nodes"] = list(range(len(scene["nodes"])))
    for k in ("nodes","meshes","accessors","bufferViews","materials"):
        if not scene[k]: del scene[k]
    if binary: scene["buffers"] = [{"byteLength":len(binary)}]
    data = json.dumps(scene, separators=(",",":")).encode()
    data += b" " * (-len(data)%4)
    chunks = struct.pack("<I4s",len(data),b"JSON")+data
    if binary:chunks += struct.pack("<I4s",len(binary),b"BIN\0")+binary
    return struct.pack("<4sII",b"glTF",2,12+len(chunks))+chunks


def diagram(doc, board):
    """Vector illustration of the complete page for printing."""
    rows = doc["records"]
    root = ET.Element("svg", xmlns="http://www.w3.org/2000/svg", role="img")
    ET.SubElement(root,"title").text = board["name"]
    bounds = []
    def item(tag, **attrs):
        return ET.SubElement(root,tag,{k.replace("_","-"):str(v) for k,v in attrs.items()})
    def label(x,y,name):
        bounds.extend([(x,y-14),(x+len(name)*8,y+4)])
        item("text",x=x,y=y,fill="#27291e",font_size=13,stroke="#fff8e4",stroke_width=3,
             paint_order="stroke").text=name
    items = list(descendants(rows,board["id"]))
    if board["kind"]=="graph":
        definitions = item("defs")
        marker = ET.SubElement(definitions, "marker", id="arrow", markerWidth="8",
                               markerHeight="8", refX="7", refY="4", orient="auto-start-reverse")
        ET.SubElement(marker, "path", d="M0 0 L8 4 L0 8 Z", fill="#596958")
        nodes={r["entity"]:r for r in items if r["kind"]=="node"}
        for r in items:
            if r["kind"]=="edge" and r["source"] in nodes and r["target"] in nodes:
                x,y=nodes[r["source"]]["pos"];u,v=nodes[r["target"]]["pos"]
                dx, dy = u-x, v-y
                def inset(key):
                    half_width = max(106, len(rows[key]["name"])*8+24)/2
                    return min(half_width/abs(dx) if dx else float("inf"),
                               18/abs(dy) if dy else float("inf"), 0.5)
                start, end = inset(r["source"]), inset(r["target"])
                line = item("line",x1=x+dx*start,y1=y+dy*start,
                            x2=u-dx*end,y2=v-dy*end,stroke="#596958")
                if r.get("direction") in ("Directed", "Mutual"):
                    line.set("marker-end", "url(#arrow)")
                if r.get("direction") == "Mutual":
                    line.set("marker-start", "url(#arrow)")
                label((x+u)/2,(y+v)/2-6,r["name"])
        for key,n in nodes.items():
            x,y=n["pos"];name=rows[key]["name"];w=max(106,len(name)*8+24)
            item("rect",x=x-w/2,y=y-18,width=w,height=36,rx=4,fill="#f3ead5",stroke="#586d61")
            bounds.extend([(x-w/2,y-18),(x+w/2,y+18)]);label(x-w/2+9,y+5,name)
    else:
        cam=Camera();cam.view=board.get("view","Orbit")
        def point(p):
            return cam.screen(p) if len(p)==3 else p
        for r in sorted(items,key=lambda r:not r.get("map_underlay")):
            if r["kind"]!="object" or rows.get(r.get("layer"),{}).get("hidden"):continue
            x,y=point(r["pos"]);w,h=r["size"][:2];shape=r["shape"];colour=r.get("colour","#809788")
            bounds.extend([(x-w/2,y-h/2),(x+w/2,y+h/2)])
            if shape=="Image":
                item("image",x=x-w/2,y=y-h/2,width=w,height=h,href="/blob/"+rows[r["asset"]]["hash"],preserveAspectRatio="none")
            elif shape=="Marker":
                item("circle",cx=x,cy=y,r=6,fill=colour);label(x+9,y-4,r["name"])
            elif shape=="Text":label(x,y,r["name"])
            elif shape in ("Route","Sketch"):
                pts=[point([a+b for a,b in zip(r["pos"],p)]) for p in r.get("points",[])]
                bounds.extend(pts);item("polyline",points=" ".join(f"{a},{b}" for a,b in pts),fill="none",stroke=colour,stroke_width=3)
            elif len(r["pos"])==3:
                for face in faces(r):
                    pts=[point(p) for p in face];bounds.extend(pts)
                    item("polygon",points=" ".join(f"{a},{b}" for a,b in pts),fill=colour,stroke="#495444")
            elif shape=="Ellipse":item("ellipse",cx=x,cy=y,rx=w/2,ry=h/2,fill=colour)
            else:item("rect",x=x-w/2,y=y-h/2,width=w,height=h,fill=colour,transform=f"rotate({r['rotation'][0]} {x} {y})")
    bounds=bounds or [(0,0),(200,120)]
    xs,ys=zip(*bounds);root.set("viewBox",f"{min(xs)-16} {min(ys)-16} {max(xs)-min(xs)+32} {max(ys)-min(ys)+32}")
    return ET.tostring(root,encoding="unicode")


def print_book(doc, chapters, notebook):
    rows=doc["records"];project=rows[doc["id"]]
    def esc(value):return escape(str(value))
    sections=[]
    for group,kinds in CHAPTERS.items():
        if group not in chapters:continue
        pages=[r for r in rows.values() if r["kind"] in kinds]
        if pages:sections.append((group,pages))
    toc="".join("<h2>"+esc(group)+"</h2><ul>"+"".join("<li>"+esc(r["name"])+"</li>" for r in pages)+"</ul>" for group,pages in sections)
    parts=["<section class='cover'><small>Game Studio · Design book</small><h1>"+esc(project["name"])+"</h1><p>"+esc(project.get("description",""))+"</p></section>",
           "<section><h1>Contents</h1>"+(toc or "<p>No pages in these chapters.</p>")+"</section>"]
    def fields(r):
        out=[]
        for k,v in r.items():
            if k in {"name","id","kind","parent","layer","hash","asset","map_underlay","shape","dimension","rotation","pos","points","size","colour","footprint"} or v in ("",None,[]):continue
            if k=="refs":v=", ".join(rows[key]["name"] for key in v)
            if k in LINKS:v=rows[v]["name"]
            out.append("<p><b>"+esc(k.replace("_"," ").title())+"</b> "+esc(v)+"</p>")
        return "".join(out)
    for group,pages in sections:
        for r in pages:
            content=["<small>"+esc(group)+"</small><h1>"+esc(r["name"])+"</h1>"]
            if r["kind"] in ("level","graph"):content.append(diagram(doc,r))
            content.append(fields(r))
            if r["kind"] == "timeline":
                data = csv.reader(io.StringIO(table(doc,r).decode("utf-8-sig")))
                content.append("<table>" + "".join("<tr>" + "".join("<td>" + esc(cell) + "</td>" for cell in line) + "</tr>" for line in data) + "</table>")
            for child in descendants(rows,r["id"]):
                if child["kind"] in ("layer","asset","track","entry") or child.get("map_underlay"):continue
                content.extend(["<h3>"+esc(child["name"])+"</h3>",fields(child)])
            parts.append("<section>"+"".join(content)+"</section>")
    paper="background:#f6ead2 url(/paper_parchment.png) center/cover;color:#35271b;font-family:Georgia,serif;" if notebook else "background:white;color:#202020;font-family:Arial,sans-serif;"
    return ("<!doctype html><meta charset=utf-8><title>"+esc(project["name"])+" — design book</title><style>"
            "@page{size:A4;margin:16mm}body{margin:0}section{"+paper+"padding:6mm;break-before:page;min-height:85vh}section:first-child{break-before:auto}"
            "table{border-collapse:collapse}td{padding:2mm;border-bottom:1px solid #aaa}h1{font-size:30pt}h3{break-after:avoid}p{white-space:pre-wrap;overflow-wrap:anywhere}svg{display:block;width:100%;max-height:125mm}"
            ".cover{display:grid;align-content:center}small{text-transform:uppercase;letter-spacing:.1em}*{print-color-adjust:exact}</style>"+"".join(parts)).encode()
