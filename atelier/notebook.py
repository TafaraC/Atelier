"""Windows illustrated notebook front end. Editor commands use the existing Studio."""
import hashlib
import json
import tempfile
import os
from pathlib import Path
import subprocess
from tkinter import messagebox

from .book import CHAPTERS, PAGE_TYPES


def notebook_data(studio):
    pages = []
    types = {kind for entries in PAGE_TYPES.values() for kind, _ in entries}
    for row in studio.rows.values():
        if row["kind"] in types:
            kind = row.get("dimension", row["kind"].title())
            pages.append(dict(id=row["id"], kind=row["kind"], name=row["name"],
                              label=f"{row['name']}    ·    {kind}",
                              description=str(row.get("description") or row.get("notes") or "")[:400]))
    counts = []
    for kind in ("level", "character", "event"):
        count = sum(page["kind"] == kind for page in pages)
        counts.append(f"{count} {kind}" + ("" if count == 1 else "s"))
    return dict(name=studio.rows[studio.doc["id"]]["name"], chapter=studio.chapter,
                texture=studio.texture.get(), labels=dict(CHAPTERS),
                summary="   ·   ".join(counts),
                types={chapter:[dict(kind=k,label=v) for k,v in entries]
                       for chapter,entries in PAGE_TYPES.items()},
                pages=sorted(pages, key=lambda page: page["name"].casefold()))


def notebook_host():
    directory = Path(__file__).resolve().parent
    source = directory / "Notebook.cs"
    version = hashlib.sha256(source.read_bytes()).hexdigest()[:20]
    cache = Path(os.environ["LOCALAPPDATA"]) / "Game Studio" / "UI"
    cache.mkdir(parents=True, exist_ok=True)
    host = cache / f"Notebook-{version}.exe"
    if not host.exists():
        framework = Path(os.environ["SystemRoot"], "Microsoft.NET/Framework64/v4.0.30319")
        libs = ["PresentationFramework", "PresentationCore", "WindowsBase"]
        with tempfile.TemporaryDirectory(dir=cache) as temp:
            output = Path(temp) / "Notebook.exe"
            command = [str(framework / "csc.exe"), "/nologo", "/target:exe",
                       f"/out:{output}", "/reference:System.Web.Extensions.dll", "/reference:System.Xaml.dll"]
            command.extend(f"/reference:{framework / 'WPF' / (lib+'.dll')}" for lib in libs)
            subprocess.run(command+[str(source)], capture_output=True, check=True,
                           creationflags=subprocess.CREATE_NO_WINDOW)
            if not host.exists():
                os.replace(output, host)
    return [str(host), str(directory)]


def show_notebook(studio):
    studio.withdraw()
    try:
        result = subprocess.run(notebook_host(),
                                input=json.dumps(notebook_data(studio)), capture_output=True,
                                encoding="utf-8", errors="replace", creationflags=subprocess.CREATE_NO_WINDOW,
                                check=True)
        action = json.loads(result.stdout) if result.stdout.strip() else None
    except (OSError, ValueError, subprocess.SubprocessError):
        studio.deiconify()
        studio.illustrated = False
        messagebox.showwarning("Game Studio", "The illustrated notebook could not start. The studio index is available.",parent=studio)
        return
    if not action:
        studio.destroy()
        return
    studio.deiconify()
    studio.chapter = action["chapter"]
    studio.pages.populate()
    command, value = action["action"], action["value"]
    if command=="open":
        studio.navigate(value)
        if studio.rows[value]["kind"] not in ("level","graph","timeline"):
            studio.edit()
    elif command=="new":
        if value=="level":
            studio.new_level()
        else:
            studio.new_record(value)
    elif command=="example":
        studio.open_example()
    elif command=="projects":
        studio.open_project()
        studio.after_idle(studio.show_index)
    elif command=="actions":
        studio.actions()

