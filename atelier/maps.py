"""Import a raster map onto a dedicated layer below editable 2D geometry."""
import base64
import io
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox

from .store import LIMIT, record


def choose_map(app):
    if app.board().get("dimension") != "2D":
        return
    patterns = "*.png *.gif"
    try:
        from PIL import Image
    except ImportError:
        pass
    else:
        patterns += " *.jpg *.jpeg *.webp *.bmp"
    path = filedialog.askopenfilename(parent=app, title="Import background map",
                                      filetypes=[("Map images", patterns)])
    if not path:
        return
    previous = current_map(app)
    if previous and not messagebox.askyesno("Replace background map",
            "Replace the background artwork for this level? Placed objects keep their coordinates.",
            parent=app):
        return
    try:
        import_map(app, Path(path))
    except (OSError, ValueError, tk.TclError) as error:
        messagebox.showerror("Import map", str(error), parent=app)


def current_map(app):
    return next((r for r in app.rows.values() if r.get("parent") == app.active
                 and r.get("map_underlay")), None)


def import_map(app, path):
    if app.board().get("dimension") != "2D":
        raise ValueError("Open a 2D level to import a map.")
    if path.stat().st_size > LIMIT:
        raise ValueError("Choose a map smaller than 64 MiB.")
    data = path.read_bytes()
    if not data.startswith((b"\x89PNG\r\n\x1a\n", b"GIF87a", b"GIF89a")):
        try:
            from PIL import Image, ImageOps
        except ImportError as exc:
            raise ValueError("Choose a PNG or GIF map in this installation.") from exc
        with Image.open(io.BytesIO(data)) as original:
            output = io.BytesIO()
            ImageOps.exif_transpose(original).convert("RGBA").save(output, format="PNG")
            data = output.getvalue()
    image = tk.PhotoImage(master=app, data=base64.b64encode(data))
    w, h = image.width(), image.height()
    if not w or not h:
        raise ValueError("The map has no visible dimensions.")
    digest = app.store.put(data)
    asset = next((r for r in app.rows.values() if r["kind"]=="asset" and r["hash"]==digest), None)
    if asset is None:
        asset = record("asset", path.name, hash=digest)
    previous = current_map(app)
    if previous:
        plate = dict(previous, name=path.stem, asset=asset["id"])
        width = previous["size"][0]
        layer = dict(app.rows[plate["layer"]], hidden=False, locked=True)
    else:
        layer = record("layer", "Map artwork", parent=app.active, locked=True)
        width = w * min(1, 1200 / max(w,h))
        plate = record("object", path.stem, parent=app.active, layer=layer["id"], dimension="2D",
                       shape="Image", asset=asset["id"], pos=[0,0], rotation=[0,0],
                       colour="#baab93", map_underlay=True)
    plate["size"] = [width, width*h/w]
    editable = [r for r in app.rows.values() if r["kind"]=="layer" and r.get("parent")==app.active
                and r["id"]!=layer["id"] and not r.get("locked") and not r.get("hidden")]
    work = next((r for r in editable if r["id"]==app.layer), None)
    if work is None:
        work = editable[0] if editable else record("layer","Layout",parent=app.active)
    app.change(lambda: app.rows.update({r["id"]:r for r in (asset,layer,work,plate)}))
    app.layer=work["id"]
    app.canvas.reset()
    app.refresh()
