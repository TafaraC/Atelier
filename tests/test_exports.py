"""Check project exports against the editable record model."""
import csv
import io
import json
import struct
import unittest
import zipfile
from xml.etree import ElementTree

from atelier.example import example_project
from atelier.exports import blockout, diagram, markdown_bundle, print_book, table
from atelier.store import Store, record


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:")
        self.addCleanup(self.store.db.close)
        self.doc = example_project(self.store)
        self.rows = self.doc["records"]

    def add(self, kind, name, **fields):
        row = record(kind, name, **fields)
        self.rows[row["id"]] = row
        return row

    def test_markdown_links_assets_and_print_chapters(self):
        self.add("character", "Archivist")
        with zipfile.ZipFile(io.BytesIO(markdown_bundle(self.doc,self.store))) as archive:
            self.assertIn("README.md",archive.namelist())
            bridge = next(p for p in archive.namelist() if p.endswith("-Stone-bridge.md"))
            body = archive.read(bridge).decode()
            self.assertIn("![Stone bridge elevation](assets/", body)
            self.assertIn("[Fort de la Haine](",body)
            images = [p for p in archive.namelist() if p.startswith("assets/")]
            self.assertEqual(len(images),2)
            self.assertTrue(all(archive.read(p).startswith(b"\x89PNG") for p in images))
        book = print_book(self.doc,["Levels"],True).decode()
        self.assertIn("Ashwood Crossing",book)
        self.assertIn("Cross the river",book)
        self.assertIn("<svg",book)
        self.assertNotIn("Archivist",book)

    def test_page_interchange(self):
        board = self.add("level","Blockout",dimension="3D")
        self.add("object","Tower",parent=board["id"],shape="Box",pos=[3,2,1],
                 size=[2,4,6],rotation=[0,90,0])
        glb=blockout(self.doc,board,0.5)
        self.assertEqual(struct.unpack_from("<4sII",glb),(b"glTF",2,len(glb)))
        length,kind=struct.unpack_from("<I4s",glb,12)
        self.assertEqual(kind,b"JSON")
        scene=json.loads(glb[20:20+length])
        self.assertEqual(scene["nodes"][0]["matrix"][-4:],[1.5,1,.5,1])
        self.assertEqual(scene["accessors"][0]["count"],36)
        self.assertEqual(struct.unpack_from("<I4s",glb,20+length),(36*12,b"BIN\0"))
        graph=self.add("graph","People")
        people=[self.add("character",n) for n in ("Al","Bea")]
        for i,p in enumerate(people):
            self.add("node","Placement",parent=graph["id"],entity=p["id"],pos=[200*i,0])
        self.add("edge","Allies",parent=graph["id"],source=people[0]["id"],target=people[1]["id"])
        self.assertIn("Allies",list(ElementTree.fromstring(diagram(self.doc,graph)).itertext()))
        self.assertIn("Bea",table(self.doc,graph).decode("utf-8-sig"))
        timeline=self.add("timeline","History",unit="cycles")
        track=self.add("track","City",parent=timeline["id"])
        event=self.add("era","Settlement")
        self.add("entry","Placement",parent=timeline["id"],entity=event["id"],track=track["id"],start=-3,end=2)
        parsed=list(csv.reader(io.StringIO(table(self.doc,timeline).decode("utf-8-sig"))))
        self.assertEqual(parsed[1],["City","Settlement","era","-3","2","cycles"])
