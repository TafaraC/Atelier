"""An optional, editable field-book project using the ordinary portable asset model."""
from pathlib import Path
from .store import project, record


def example_project(store):
    saved_id = store.setting("ashwood_ferraris_example")
    doc = next((d for d in store.projects() if d["id"] == saved_id), None)
    if doc is None:
        doc = project("The Hollow March")
        level = record("level", "Ashwood Crossing", dimension="2D", view="Top-down", units="m", grid=20)
        def layer(name, **fields):
            return record("layer", name, parent=level["id"], **fields)
        sites, drawing = layer("Locations"), layer("Cartography", locked=True)
        asset = record("asset", "Ashwood survey", hash=store.put(Path(__file__).with_name("ashwood.png").read_bytes()))
        def location(name, position, **fields):
            return record("object", name, parent=level["id"], layer=sites["id"], dimension="2D",
                          shape="Marker", pos=position, size=[12,12], rotation=[0,0], colour="#a55435", **fields)
        tower = location("Fort de la Haine", [53,48], category="Landmark")
        trail = location("North trail", [-170,-81], category="Route")
        bridge = location("Stone bridge", [-9,72], category="Traversal", mechanics="Cross the river or descend to the ford.",
                          loot="Ferryman’s key", narrative="First trace of the missing patrol.", refs=[tower["id"]])
        engraving = record("asset", "Stone bridge elevation", hash=store.put(Path(__file__).with_name("bridge.png").read_bytes()))
        bridge.update(asset=engraving["id"], footprint=True, size=[28,19])
        plate = record("object", "Survey map", parent=level["id"], layer=drawing["id"], dimension="2D",
                       shape="Image", asset=asset["id"], pos=[0,0], size=[724,543], rotation=[0,0],
                       colour="#bdaf92", map_underlay=True)
        for row in (level, sites, drawing, asset, engraving, plate, tower, trail, bridge):
            doc["records"][row["id"]] = row
        store.save(doc)
        store.configure("ashwood_ferraris_example",doc["id"])
        store.configure("ashwood_ferraris_bridge",bridge["id"])
    return doc


def open_example(app):
    doc = example_project(app.store)
    app.switch(doc)
    key = app.store.setting("ashwood_ferraris_bridge")
    if key not in app.rows:
        key = next((r["id"] for r in app.rows.values() if r["kind"]=="level"), doc["id"])
    app.navigate(key)
    app.canvas.reset()
    app.canvas.draw()
