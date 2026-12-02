"""Loopback host for the two local-first browser interfaces."""
import base64
import json
import mimetypes
import os
import subprocess
import sys
import tempfile
import re
import webbrowser
import threading
from contextlib import closing, ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import exports
from .example import example_project
from .geometry import faces
from .properties import FIELDS
from .store import Store, LIMIT, project, clone
from .sync import call, merge

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"


def fetch(store, pid):
    row = store.db.execute("SELECT doc,modified FROM projects WHERE id=?", (pid,)).fetchone()
    if not row:
        raise ValueError("Project no longer exists.")
    return {"doc": json.loads(row[0]), "revision": row[1]}


def command(store, op, data):
    if op == "library":
        docs = store.projects()
        return {"projects": [d["records"][d["id"]] for d in docs], "fields": FIELDS}
    if op == "example":
        return fetch(store, example_project(store)["id"])
    if op == "create":
        name = data["name"].strip()
        if not name:
            raise ValueError("Enter a project name.")
        doc = project(name)
    elif op == "import":
        doc = clone(store.unpack(base64.b64decode(data["archive"], validate=True)))
    elif op == "asset":
        return {"hash":store.put(base64.b64decode(data["image"],validate=True))}
    elif op == "faces":
        return {r["id"]:faces(r) for r in data["objects"]}
    else:
        pid = data["id"]
        if op == "save":
            store.db.execute("BEGIN IMMEDIATE")
        state = fetch(store, pid)
        if op == "open":
            return state
        if op == "duplicate":
            doc = clone(state["doc"])
            doc["records"][doc["id"]]["name"] += " (copy)"
        elif op == "save":
            if state["revision"] != data["revision"] or data["doc"]["id"] != pid:
                raise ValueError("This project changed in another window. Reopen it before editing.")
            doc = data["doc"]
        elif op == "cloud":
            return cloud(store,state["doc"],data)
        else:
            raise ValueError("Unknown action")
    store.save(doc)
    return fetch(store,doc["id"])


def cloud(store,doc,data):
    endpoint,token,action=data["endpoint"].rstrip("/"),data.get("token",""),data["action"]
    pid=doc["id"]
    def request(name,**values):
        return call(endpoint,token,name,**values)
    def baseline(item,rev):
        with store.db:
            store.db.execute("INSERT OR REPLACE INTO baselines VALUES(?,?,?,?)",
                             (item["id"],rev,json.dumps(item),endpoint))
    def archive(item):
        return base64.b64encode(store.pack(item)).decode()
    if action=="publish":
        result=request("publish",id=pid,archive=archive(doc))
        baseline(doc,result["revision"])
        return result
    if action=="download":
        key=data["values"]["id"]
        if store.db.execute("SELECT 1 FROM projects WHERE id=?",(key,)).fetchone():
            raise ValueError("Already downloaded. Open the project and sync.")
        result=request("pull",id=key)
        shared=store.unpack(base64.b64decode(result["archive"]))
        store.save(shared)
        baseline(shared,result["revision"])
        return fetch(store,shared["id"])
    if action=="sync":
        base=store.db.execute("SELECT doc FROM baselines WHERE id=? AND endpoint=?",(pid,endpoint)).fetchone()
        if not base:raise ValueError("Publish or download the project first.")
        remote=request("pull",id=pid)
        shared=store.unpack(base64.b64decode(remote["archive"]))
        merged,conflicts=merge(json.loads(base[0]),doc,shared,data.get("choices"))
        if conflicts:return {"conflicts":conflicts,"remote":shared}
        rev=remote["revision"]
        store.db.execute("BEGIN IMMEDIATE")
        if fetch(store,pid)["doc"]!=doc:raise ValueError("Local changes arrived. Sync again.")
        if merged!=shared:rev=request("push",id=pid,revision=rev,archive=archive(merged))["revision"]
        store.save(merged)
        baseline(merged,rev)
        return fetch(store,pid)
    if action not in {"register","login","reset","logout","invite","accept","revoke","list"}:
        raise ValueError("Unknown collaboration command")
    return request(action,**data.get("values",{}))


class Handler(BaseHTTPRequestHandler):
    def reply(self,data,mime="application/json",status=200):
        if not isinstance(data,bytes):
            data=json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy","default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'self'")
        self.end_headers()
        self.wfile.write(data)

    def allowed(self):
        return self.headers.get("Host")==f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        if not self.allowed():return self.send_error(403)
        name=urlsplit(self.path).path.lstrip("/")
        if name == "files":
            query = parse_qs(urlsplit(self.path).query)
            try:
                store = Store()
                with closing(store.db):
                    doc = fetch(store, query["project"][0])["doc"]
                    fmt = query["format"][0]
                    if fmt == "markdown":
                        return self.reply(exports.markdown_bundle(doc, store), "application/zip")
                    if fmt == "print":
                        return self.reply(exports.print_book(doc, query.get("chapter", []),
                                          query.get("style") == ["notebook"]), "text/html; charset=utf-8")
                    board = doc["records"][query["page"][0]]
                    if fmt == "csv" and board["kind"] in ("graph", "timeline"):
                        return self.reply(exports.table(doc, board), "text/csv; charset=utf-8")
                    if fmt == "svg" and board["kind"] == "graph":
                        return self.reply(exports.diagram(doc, board).encode(), "image/svg+xml")
                    if fmt == "glb" and board.get("dimension") == "3D":
                        return self.reply(exports.blockout(doc, board, float(query["scale"][0])),
                                          "model/gltf-binary")
                    raise ValueError("Unsupported export")
            except (KeyError, ValueError, TypeError) as exc:
                return self.reply({"error":str(exc)}, status=400)
        if name.startswith(("blob/","export/")):
            prefix,key=name.split("/",1)
            if not re.fullmatch("[0-9a-f]{32,64}",key):return self.send_error(404)
            with closing(Store().db) as db:
                row=db.execute("SELECT data FROM assets WHERE hash=?" if prefix=="blob" else "SELECT doc FROM projects WHERE id=?",(key,)).fetchone()
            if not row:return self.send_error(404)
            if prefix=="blob":return self.reply(row[0],"image/gif" if row[0].startswith(b"GIF") else "image/png")
            store=Store()
            with closing(store.db):return self.reply(store.pack(json.loads(row[0])),"application/zip")
        if not name:name="index.html"
        if not re.fullmatch(r"[\w-]+\.(html|js|css|jpg|png)",name):return self.send_error(404)
        path=(ROOT if name.endswith(".png") else WEB)/name
        if not path.is_file():return self.send_error(404)
        self.reply(path.read_bytes(),mimetypes.guess_type(name)[0] or "application/octet-stream")

    def do_POST(self):
        if not self.allowed() or self.headers.get("Origin")!="http://"+self.headers["Host"] or self.headers.get_content_type()!="application/json":
            return self.send_error(403)
        try:
            size=int(self.headers.get("Content-Length",0))
            if not 0<size<=LIMIT*2:raise ValueError("Request exceeds the project limit.")
            if self.path=="/api/quit":
                self.reply({})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return
            store=Store()
            with closing(store.db):
                result=command(store,self.path.removeprefix("/api/"),json.loads(self.rfile.read(size)))
            self.reply(result)
        except Exception as exc:
            self.reply({"error":str(exc)},"application/json",400)

    def log_message(self,*args):
        pass


def app_browsers():
    if sys.platform != "win32":
        return
    for executable in ("Microsoft/Edge/Application/msedge.exe",
                       "Google/Chrome/Application/chrome.exe"):
        for key in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
            root = os.environ.get(key)
            if root:
                path = Path(root) / executable
                if path.is_file():
                    yield path


def launch(studio=False, browser=False):
    with ExitStack() as stack:
        server = stack.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), Handler))
        url = f"http://127.0.0.1:{server.server_port}/?design=" + ("studio" if studio else "book")
        if sys.stdout:
            print("Game Studio is running at", url, flush=True)
        process = None
        if not browser:
            for executable in app_browsers():
                # A separate profile makes the window's lifetime independent of
                # any Edge or Chrome session the user already has open.
                profile = stack.enter_context(tempfile.TemporaryDirectory(
                    prefix="atelier-window-", ignore_cleanup_errors=True))
                try:
                    process = subprocess.Popen([
                        str(executable), "--app=" + url, "--user-data-dir=" + profile,
                        "--no-first-run", "--no-default-browser-check",
                        "--disable-background-mode", "--disable-features=msStartupBoost",
                        "--window-size=1280,840",
                    ])
                    break
                except OSError:
                    continue
        if process is None:
            webbrowser.open(url)
        else:
            def window_closed():
                if process.wait() != 0:
                    # A system policy or missing runtime may prevent app mode.
                    if webbrowser.open(url):
                        return
                server.shutdown()
            threading.Thread(target=window_closed, daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
