import copy
import json
import os
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, simpledialog, messagebox

from .store import Store, BOARDS, project, record, clone
from .board import Board, PLAN, BLOCK
from .forms import ask
from .book import CHAPTERS, style_book, PageBrowser, Leaf, PaperPanel


class Studio(tk.Tk):
    def __init__(self, store=None, illustrated=False, plain=False):
        super().__init__()
        self.plain=plain
        self.face="Segoe UI" if plain else "Garamond"
        self.illustrated=illustrated and not plain and os.name=='nt'
        self.title("Game Studio")
        self.geometry("1260x800")
        self.configure(background="#39271c")
        self.minsize(820,520)
        self.store=store or Store()
        projects=self.store.projects()
        self.doc=next((d for d in projects if not d["records"][d["id"]].get("archived")),None) or project("Untitled project")
        self.store.save(self.doc)
        self.chapter='level'
        self.active=self.layer=None
        self.selected=self.doc["id"]
        self.past,self.future=[],[]
        self.status=tk.StringVar(value="Saved locally")
        self.viewstatus=tk.StringVar()
        self.snap=tk.BooleanVar(value=True)
        self.query=tk.StringVar()
        self.filter=tk.StringVar(value="All records")
        self.style=ttk.Style(self)
        self.style.theme_use("clam")
        self.texture=tk.BooleanVar(value=self.store.setting("paper_texture","on")=="on")
        self.command_groups={}
        self.menus()
        shell=ttk.Frame(self,padding=(16,9),style='Cover.TFrame')
        shell.pack(fill="x")
        ttk.Button(shell,text="Game Studio",width=0,style="Brand.TButton",command=self.show_index).pack(side="left")
        self.heading=ttk.Label(shell,style="Project.TLabel")
        ttk.Button(shell,text="Actions",style="Cover.TButton",command=self.actions).pack(side="right",padx=(8,0))
        self.heading.pack(side="left",padx=16)
        ttk.Button(shell,text="Share",style="Cover.TButton",command=self.sync_panel).pack(side="right")


        chapters=ttk.Frame(self,style="Cover.TFrame",padding=(12,20) if plain else (0,56,6,4))
        chapters.pack(side="left" if plain else "right",fill="y")
        for kind,label in CHAPTERS:
            ttk.Button(chapters,text=label,style=kind+".TButton",
                       command=lambda k=kind:self.open_chapter(k)).pack(fill="x",pady=3)
        if plain:
            ttk.Separator(chapters).pack(fill="x",pady=12)
            for label,command in (("New project",self.new_project),("Open project",self.open_project),("Project explorer",self.toggle_explorer),("Ashwood example",self.open_example)):
                ttk.Button(chapters,text=label,style="Cover.TButton",command=command).pack(fill="x",pady=3)
        self.panes=ttk.Panedwindow(self,orient="horizontal")
        self.panes.pack(fill="both",expand=True,padx=(12,0),pady=(2,12))
        left=ttk.Frame(self.panes,padding=9)
        self.explorer_panel=left
        ttk.Label(left,text="Project explorer",style="Section.TLabel").pack(anchor="w",pady=6)
        ttk.Label(left,text="Search records").pack(anchor="w")
        ttk.Entry(left,textvariable=self.query,width=23).pack(fill="x")
        ttk.Combobox(left,textvariable=self.filter,values=("All records","2D","3D"),state="readonly",width=15).pack(fill="x",pady=5)
        self.tree=ttk.Treeview(left,show="tree",selectmode="browse")
        self.tree.column("#0",width=190)
        self.tree.pack(fill="both",expand=True)
        self.tree.bind("<<TreeviewSelect>>",self.open_tree)
        self.left_leaf=Leaf(self.panes,self,"left")
        self.panes.add(self.left_leaf,weight=5)
        middle=self.left_leaf.body
        if plain:middle.configure(padding=(12,8,10,6))
        def surface(parent):
            return ttk.Frame(parent) if plain else PaperPanel(parent,self)
        self.page_title=tk.Canvas(middle,height=64,highlightthickness=0)
        self.page_title.bind("<Configure>",lambda _:self.draw_title())
        self.page_title.pack(fill="x")
        self.controls=surface(middle)
        self.controls.pack(side="bottom",fill="x")
        self.toolbar=surface(middle)
        self.toolbar.pack(fill="x")
        for bar in (self.controls,self.toolbar):
            bar.bind("<Configure>",lambda event:self.wrap_level_tools(event.widget),add="+")
        self.canvas=Board(self,middle)
        self.canvas.pack(fill="both",expand=True)
        self.pages=PageBrowser(self.canvas,self)
        self.right_leaf=Leaf(self.panes,self,"right")
        self.panes.add(self.right_leaf,weight=2)
        right=self.right_leaf.body
        self.panes.bind("<Map>",self.initial_spread,add="+")
        self.section=ttk.Label(right,text="SELECTED RECORD",font=("Consolas",10))
        self.section.pack(anchor="w",pady=4)

        self.reference_bar=surface(right)
        from .location_page import LocationPage
        self.location_page=LocationPage(right,self)
        if plain:
            from .studio_style import ChapterCards
            self.overview=ChapterCards(self.canvas,self)
        self.detail=tk.Text(right,width=25,wrap="word",relief="flat",padx=8,pady=10,font=("Segoe UI",10))
        self.detail.pack(fill="both",expand=True)
        self.reference_bar.pack(fill="x")
        record_tools=surface(right)
        self.record_tools=record_tools
        record_tools.pack(fill="x")
        ttk.Button(record_tools,text="Edit properties",command=self.edit).pack(side="left",expand=True)
        options=ttk.Menubutton(record_tools,text="Record actions")
        options_menu=tk.Menu(options,tearoff=False)
        for label,cmd in (("Link record",self.link),("Follow reference",self.follow),("Remove selected",self.remove)):
            options_menu.add_command(label=label,command=cmd)
        options.configure(menu=options_menu)
        options.pack(side="right",expand=True,pady=2)
        foot=ttk.Frame(shell,style="Cover.TFrame")
        foot.pack(side="right",padx=12)
        ttk.Label(foot,textvariable=self.status,style="Project.TLabel").pack(side="left")

        self.query.trace_add("write",lambda *_:self.explorer())
        self.filter.trace_add("write",lambda *_:self.explorer())
        self.bind("<Control-k>",lambda _:self.actions())
        self.bind("<Control-z>",lambda _:self.undo())
        self.bind("<Control-y>",lambda _:self.undo(True))
        self.bind("<Escape>",lambda _:self.tool("Select"))
        self.bind("<Return>",lambda _:self.canvas.finish() if self.focus_get()==self.canvas else None)
        self.palette()
        self.refresh()
        if self.illustrated:self.after_idle(self.show_index)

    @property
    def rows(self):return self.doc["records"]

    def board(self):return self.rows.get(self.active,{})

    def grid_size(self):
        return max(1,float(self.board().get("grid",20)))

    def menus(self):
        bar=tk.Menu(self)
        self.config(menu=bar)
        def menu(title,items):
            m=tk.Menu(bar,tearoff=False)
            self.command_groups[title]=m
            bar.add_cascade(label=title,menu=m)
            for label,fn in items:m.add_command(label=label,command=fn)
            return m
        menu("Project",[("Project index",self.show_index),("Project explorer",self.toggle_explorer),("Open Ashwood example",self.open_example),("New project…",self.new_project),("Open project…",self.open_project),
             ("Duplicate project",self.duplicate),("Archive / restore project",self.archive),
             ("Import archive…",self.import_file),("Export archive…",self.export),("Export JSON…",lambda:self.export(True))])
        menu("Create",[("Import map into 2D level",self.import_map),("Level…",self.new_level),("Drawing layer…",self.new_layer)]+
             [(k.title()+"…",lambda k=k:self.new_record(k)) for k in ("graph","character","faction","timeline","event","era","lore")])
        menu("Edit",[("Undo",self.undo),("Redo",lambda:self.undo(True)),("Properties…",self.edit),("Link record…",self.link)])
        menu("Collaboration",[("Open sync panel…",self.sync_panel)])
        themes=menu("Appearance",[])
        if not self.plain:themes.add_checkbutton(label="Paper texture",variable=self.texture,command=self.toggle_texture)

    def toggle_texture(self):
        self.store.configure("paper_texture","on" if self.texture.get() else "off")
        self.canvas.draw()
        self.location_page.draw()
        self.left_leaf.paint()
        self.right_leaf.paint()
        self.draw_title()

    def actions(self):
        dialog=tk.Toplevel(self)
        dialog.title("Studio actions")
        dialog.transient(self)
        body=ttk.Frame(dialog,padding=14)
        body.pack(fill="both",expand=True)
        ttk.Label(body,text="Studio actions",style="Section.TLabel").grid(row=0,column=0,sticky="w")
        ttk.Label(body,text="Search actions").grid(row=1,column=0,sticky="w",pady=(8,2))
        term=tk.StringVar(master=dialog)
        entry=ttk.Entry(body,textvariable=term,width=40)
        entry.grid(row=2,column=0,columnspan=2,sticky="ew")
        listing=tk.Listbox(body,height=12,activestyle="underline",exportselection=False,
                           bg=self.paper,fg=self.ink,selectbackground=self.chapter_ink["graph"],
                           selectforeground=self.paper,highlightcolor=self.chapter_ink["graph"],highlightthickness=2)
        listing.grid(row=3,column=0,sticky="nsew",pady=6)
        scroll=ttk.Scrollbar(body,command=listing.yview)
        scroll.grid(row=3,column=1,sticky="ns",pady=6)
        listing.configure(yscrollcommand=scroll.set)
        body.rowconfigure(3,weight=1)
        body.columnconfigure(0,weight=1)
        matches=[]
        def run(_=None):
            selected=listing.curselection()
            if selected:
                menu,index=matches[selected[0]]
                dialog.destroy()
                menu.invoke(index)
            return "break"
        buttons=ttk.Frame(body)
        buttons.grid(row=4,column=0,sticky="e")
        ttk.Button(buttons,text="Close",command=dialog.destroy).pack(side="left",padx=4)
        execute=ttk.Button(buttons,text="Run action",command=run)
        execute.pack(side="left")
        def filter_actions(*_):
            listing.delete(0,"end")
            matches.clear()
            for group,menu in self.command_groups.items():
                for index in range(menu.index("end")+1):
                    title=menu.entrycget(index,"label")
                    label=group+"  /  "+title
                    if term.get().strip().casefold() in label.casefold():
                        if group=="Appearance":
                            if title=="Paper texture":label+=" (on)" if self.texture.get() else " (off)"
                        matches.append((menu,index))
                        listing.insert("end",label)
            execute.configure(state="normal" if matches else "disabled")
            if matches:listing.selection_set(0)
            else:listing.insert("end","No matching actions")
        term.trace_add("write",filter_actions)
        filter_actions()
        entry.bind("<Down>",lambda _:listing.focus_set())
        entry.bind("<Return>",run)
        listing.bind("<Return>",run)
        listing.bind("<Double-1>",run)
        dialog.bind("<Escape>",lambda _:dialog.destroy())
        dialog.grab_set()
        entry.focus_set()

    def palette(self):
        if self.plain:
            from .studio_style import apply
            apply(self)
        else:
            style_book(self)
        self.style.configure("Sash",sashthickness=3,gripcount=0)
        self.style.configure("TPanedwindow",background=self.grid if self.plain else "#795331")
        self.pages.theme()
        self.detail.configure(bg=self.paper,fg=self.ink)
        self.canvas.draw()

    def import_map(self):
        from .maps import choose_map
        choose_map(self)

    def open_example(self):
        from .example import open_example
        open_example(self)

    def report_callback_exception(self,exc,value,tb):
        messagebox.showerror("Game Studio",str(value) or exc.__name__,parent=self)

    def change(self,fn):
        prev=copy.deepcopy(self.doc)
        try:
            fn()
            self.store.save(self.doc)
        except Exception:
            self.doc=prev
            raise
        self.past=(self.past+[prev])[-60:]
        self.future=[]
        self.status.set("Saved locally · pending sync")
        self.refresh()

    def undo(self,redo=False):
        source,dest=(self.future,self.past) if redo else (self.past,self.future)
        if source:
            doc=source[-1]
            self.store.save(doc)
            dest.append(self.doc)
            self.doc=source.pop()
            self.status.set("Saved locally · pending sync")
            self.refresh()

    def add(self,row):
        self.selected=row["id"]
        self.change(lambda:self.rows.update({row["id"]:row}))

    def switch(self,doc):
        self.store.save(doc)
        self.doc=doc
        self.past.clear()
        self.future.clear()
        self.active=self.layer=None
        self.selected=doc["id"]
        self.canvas.reset()
        self.status.set("Saved locally")
        self.refresh()

    def new_project(self):
        name=simpledialog.askstring("New project","Project name",parent=self)
        if name and name.strip():self.switch(project(name.strip()))

    def choose(self,title,rows):
        pairs={f"{r['name']}  ·  {r['kind']}  [{r['id'][:8]}]":r["id"] for r in rows}
        if not pairs:
            messagebox.showinfo(title,"No matching records yet.",parent=self)
            return
        result=ask(self,title,[("Record",next(iter(pairs)),list(pairs))])
        return pairs[result["Record"]] if result else None

    def open_project(self):
        docs=self.store.projects()
        key=self.choose("Open project",[dict(d["records"][d["id"]],name=d["records"][d["id"]]["name"]+(" (archived)" if d["records"][d["id"]].get("archived") else "")) for d in docs])
        if key:self.switch(next(d for d in docs if d["id"]==key))

    def duplicate(self):
        doc=clone(self.doc)
        doc["records"][doc["id"]]["name"]+=" (copy)"
        self.switch(doc)

    def archive(self):
        row=self.rows[self.doc["id"]]
        self.change(lambda:row.update(archived=not row.get("archived",False)))

    def export(self,structured=False):
        ext=".json" if structured else ".gamestudio"
        path=filedialog.asksaveasfilename(defaultextension=ext,filetypes=[("Game Studio project","*"+ext)],parent=self)
        if path:
            data=json.dumps(self.doc,indent=2).encode() if structured else self.store.pack(self.doc)
            Path(path).write_bytes(data)

    def import_file(self):
        path=filedialog.askopenfilename(filetypes=[("Game Studio archive","*.gamestudio *.atelier *.zip")],parent=self)
        if path:self.switch(clone(self.store.unpack(Path(path).read_bytes())))

    def show_index(self):
        self.active=self.layer=None
        self.selected=self.doc["id"]
        self.canvas.reset()
        self.refresh()
        if self.illustrated:
            from .notebook import show_notebook
            show_notebook(self)

    def open_chapter(self,kind):
        self.chapter=kind
        self.pages.query.set("")
        self.show_index()
        self.pages.focus_list()

    def new_level(self):
        val=ask(self,"Create level",[("Name","Untitled level",None),("Design type","2D",["2D","3D"]),("Plan convention","Top-down",["Top-down","Side-view","Isometric"])])
        if not val or not val["Name"]:return
        r=record("level",val["Name"],dimension=val["Design type"],view=val["Plan convention"] if val["Design type"]=="2D" else "Orbit",units="game units",grid=20)
        layer=record("layer","Base geometry",parent=r["id"])
        self.active=self.selected=r["id"]
        self.layer=layer["id"]
        self.canvas.reset()
        self.change(lambda:self.rows.update({r["id"]:r,layer["id"]:layer}))

    def new_layer(self):
        if self.board().get("kind")!="level":return
        name=simpledialog.askstring("Layer","Layer or floor name",parent=self)
        if name:
            r=record("layer",name,parent=self.active)
            self.layer=r["id"]
            self.add(r)

    def new_record(self,kind):
        name=simpledialog.askstring("Create "+kind,kind.title()+" name",parent=self)
        if name:
            r=record(kind,name)
            if kind in BOARDS:
                self.active=r["id"]
                self.canvas.reset()
            self.add(r)
            if kind not in BOARDS:self.edit()

    def locked(self,key):
        row=self.rows.get(key,{})
        return row.get("locked") or self.rows.get(row.get("layer"),{}).get("locked")

    def tool(self,name):
        self.canvas.tool=name
        for button in self.toolbar.winfo_children():
            if isinstance(button,ttk.Button):button.state(["pressed" if button.cget("text")==name else "!pressed"])
        self.canvas.path=[]
        self.canvas.focus_set()
        self.canvas.draw()
        self.status.set("Route · click waypoints, then Finish" if name=="Route" else name)

    def refresh(self):
        if self.active not in self.rows:self.active=None
        if self.selected not in self.rows:self.selected=self.active or self.doc["id"]
        layers=[r for r in self.rows.values() if r["kind"]=="layer" and r["parent"]==self.active]
        if self.layer not in [r["id"] for r in layers]:self.layer=layers[0]["id"] if layers else None
        self.heading.configure(text=self.rows[self.doc["id"]]["name"]+"   /   "+self.board().get("name","Project overview" if self.plain else "Project notebook"))
        if not self.active:self.pages.populate()
        self.draw_title()
        self.explorer()
        self.draw_tools(layers)
        self.select(self.selected)

    def draw_title(self):
        from tkinter import font
        from .book import draw_paper
        page=self.page_title
        page.delete("all")
        width=page.winfo_width()
        if width<2:return
        page.configure(bg=self.paper)
        draw_paper(page,self,width,64)

        board=self.board()
        name=board.get("name",self.rows[self.doc["id"]]["name"] if self.plain else "Project notebook")
        face=font.Font(family=self.face,size=24,weight="bold")
        budget=max(60,width-180)
        while len(name)>2 and face.measure(name)>budget:
            name=name[:-2]+"…"
        title=page.create_text(12,32,text=name,anchor="w",fill=self.ink,font=(self.face,24,"bold"))
        if board.get("dimension"):
            page.create_text(page.bbox(title)[2]+13,32,text=board["dimension"]+" level",anchor="w",
                             fill=self.ink,font=(self.face,12,"italic"))
            if width>460:
                page.create_text(width-12,32,text=board.get("view","Top view"),anchor="e",fill=self.ink,font=(self.face,12))
        page.create_line(8,63,width-8,63,fill=self.grid)

    def initial_spread(self,event):
        if getattr(self,"spread_ready",False):return
        def arrange():
            width=self.panes.winfo_width()
            if width>100 and len(self.panes.panes())==2 and not getattr(self,"spread_ready",False):
                self.panes.sashpos(0,round(width*.63))
                self.spread_ready=True
        self.panes.after_idle(arrange)

    def toggle_explorer(self):
        if str(self.explorer_panel) in self.panes.panes():
            self.panes.forget(self.explorer_panel)
        else:
            self.panes.insert(0,self.explorer_panel,weight=0)

    def explorer(self):
        self.tree.delete(*self.tree.get_children())
        q=self.query.get().casefold()
        for r in self.rows.values():
            kind=r["kind"]
            if self.filter.get()!="All records" and r.get("dimension")!=self.filter.get():continue
            if q and q not in json.dumps(r,ensure_ascii=False).casefold():continue
            if r.get("parent") and not q and r["parent"]!=self.active:continue
            if kind in ("object","node","entry","edge","track") and not q:continue
            label=r.get("dimension",kind.title())
            self.tree.insert("","end",iid=r["id"],text=f"{label}  ·  {r['name']}")

    def open_tree(self,_):
        keys=self.tree.selection()
        if keys:self.navigate(keys[0])

    def navigate(self,key):
        r=self.rows[key]
        board=key if r["kind"] in BOARDS else r.get("parent")
        if board in self.rows and board!=self.active:
            self.active=board
            self.canvas.reset()
        if r["kind"]=="layer":self.layer=key
        self.selected=key
        self.refresh()

    def select(self,key):
        self.selected=key
        r=self.rows.get(key,{})
        self.detail.configure(state="normal")
        self.detail.delete("1.0","end")
        for button in self.reference_bar.winfo_children():button.destroy()
        if self.plain:
            home=key==self.doc["id"] and not self.active
            if home:
                from .book import PAGE_TYPES
                for kind,label in CHAPTERS:
                    kinds=dict(PAGE_TYPES[kind])
                    count=sum(row["kind"] in kinds for row in self.rows.values())
                    self.overview.counts[kind].set(f"{label}   ·   {count}")
                for widget in (self.location_page,self.section,self.detail,self.record_tools):
                    widget.pack_forget()
                self.overview.place(x=18,y=4,relwidth=1,width=-36,height=96)
                if str(self.right_leaf) in self.panes.panes():
                    self.panes.forget(self.right_leaf)
                self.detail.configure(state="disabled")
                self.canvas.draw()
                return
            self.overview.place_forget()
            if str(self.right_leaf) not in self.panes.panes():
                self.panes.add(self.right_leaf,weight=2)
                self.panes.update_idletasks()
                divider=self.panes.panes().index(str(self.right_leaf))-1
                self.panes.sashpos(divider,round(self.panes.winfo_width()*.63))
            if not self.record_tools.winfo_manager():self.record_tools.pack(fill="x")
        location=r.get("kind") in ("object","level")
        self.section.configure(text="SELECTED LOCATION" if r.get("kind")=="object" else "SELECTED RECORD")
        self.detail.insert("end",r.get("name","")+"\n","title")
        if location:
            self.detail.pack_forget()
            self.section.pack_forget()
            self.location_page.pack(fill="both",expand=True,before=self.reference_bar)
            self.location_page.yview_moveto(0)
            self.location_page.draw()
        else:
            self.location_page.pack_forget()
            self.detail.pack(fill="both",expand=True,before=self.reference_bar)
            self.section.pack(anchor="w",before=self.detail)
            self.detail.insert("end",r.get("kind","").upper()+"\n","field")
            for k,v in r.items():
                if k in ("id","kind","name","parent","points","hash"):continue
                if isinstance(v,str) and v in self.rows:v=self.rows[v]["name"]
                if k=="refs":v=", ".join(self.rows[i]["name"] for i in v)
                self.detail.insert("end",k.replace("_"," ").title()+"\n","field")
                self.detail.insert("end",f"{v}\n")
        self.detail.configure(state="disabled")
        self.canvas.draw()

    def wrap_level_tools(self,bar):
        if self.board().get("kind")!="level":return
        widgets=[w for w in bar.winfo_children() if w.winfo_manager()]
        if not widgets:return
        row_height=max(widget.winfo_reqheight() for widget in widgets)+4
        width=bar.winfo_width()-12
        if width<30:return
        x=row=0
        for widget in widgets:
            needed=widget.winfo_reqwidth()+4
            if x and x+needed>width:
                row+=1
                x=0
            if widget.winfo_manager()=="pack":widget.pack_forget()
            widget.place(x=x,y=row*row_height+(row_height-widget.winfo_reqheight())//2,width=needed-3,height=widget.winfo_reqheight())
            x+=needed
        height=(row+1)*row_height+10
        if int(bar.cget("height"))!=height:bar.configure(height=height)

    def draw_tools(self,layers):
        for child in self.toolbar.winfo_children():child.destroy()
        for child in self.controls.winfo_children():child.destroy()
        self.toolbar.configure(height=1)
        self.controls.configure(height=1)
        if self.board().get("kind")!="level":
            self.narrative_tools()
            return
        from .contents import show_contents
        if self.canvas.dimension()=="2D":
            ttk.Button(self.controls,text="Import map",command=self.import_map).pack(side="left",padx=2)
        choices=BLOCK if self.canvas.dimension()=="3D" else PLAN
        def combo(items,current,callback):
            widget=ttk.Combobox(self.controls,values=items,width=11,state="readonly")
            widget.set(current)
            widget.pack(side="left",padx=2)
            widget.bind("<<ComboboxSelected>>",lambda _:callback(widget.get()))
        common=("Select","Hand",choices[1],"Route","Marker")
        for tool in common:
            ttk.Button(self.toolbar,text=tool,width=0,image=self.tool_icons.get(tool,""),compound="left",style="Tool.TButton",command=lambda t=tool:self.tool(t)).pack(side="left")
        more=ttk.Menubutton(self.toolbar,text="More",width=5)
        menu=tk.Menu(more,tearoff=False)
        for tool in choices:
            if tool not in common:menu.add_command(label=tool,command=lambda t=tool:self.tool(t))
        menu.add_separator()
        menu.add_command(label="Level contents",command=lambda:show_contents(self))
        menu.add_command(label="Finish route",command=self.canvas.finish)
        menu.add_command(label="Undo",command=self.undo)
        more.configure(menu=menu)
        more.pack(side="right")
        if self.canvas.dimension()=="3D":
            def view(v):
                self.canvas.cam.view=v
                self.canvas.draw()
            combo(["Orbit","Top","Front","Side"],self.canvas.cam.view,view)
        layer_keys={f"{r['name']} [{r['id'][:4]}]":r["id"] for r in layers}
        if layer_keys:
            ttk.Label(self.controls,text="Layer").pack(side="left")
            combo(list(layer_keys),next(k for k,v in layer_keys.items() if v==self.layer),lambda v:self.navigate(layer_keys[v]))
        ttk.Checkbutton(self.controls,text="Snap",variable=self.snap).pack(side="left")
        for label,factor in (("+",1.13),("−",1/1.13)):
            ttk.Button(self.controls,text=label,width=2,command=lambda f=factor:self.canvas.zoom_at(f)).pack(side="right")
        ttk.Label(self.controls,textvariable=self.viewstatus).pack(side="right")
        undo=ttk.Button(self.toolbar,text="Undo",image=self.tool_icons.get("Undo",""),compound="left",style="Tool.TButton",command=self.undo)
        if self.winfo_width()>=1000:undo.pack(side="left")
        for button in self.toolbar.winfo_children():
            if isinstance(button,ttk.Button) and button.cget("text")==self.canvas.tool:button.state(["pressed"])
        for bar in (self.toolbar,self.controls):self.wrap_level_tools(bar)

    def edit(self):
        from .properties import edit_record
        edit_record(self)

    def remove(self):
        key=self.selected
        if key==self.doc["id"] or self.locked(key):return
        pending={key}
        while True:
            extra={r["id"] for r in self.rows.values() if any(r.get(k) in pending for k in ("parent","source","target","entity","layer","asset","track"))}
            if extra<=pending:break
            pending|=extra
        if not messagebox.askyesno("Remove records",f"Remove {len(pending)} record(s) and clear their references? Undo is available.",parent=self):return
        def apply():
            for id_ in pending:del self.rows[id_]
            for r in self.rows.values():
                if "refs" in r:r["refs"]=[i for i in r["refs"] if i not in pending]
        self.change(apply)

    def link(self):
        r=self.rows[self.selected]
        key=self.choose("Link shared record",[v for v in self.rows.values() if v["id"]!=self.selected and v["kind"] in ("character","faction","event","era","level","lore")])
        if key and key not in r.get("refs",[]):self.change(lambda:r.setdefault("refs",[]).append(key))

    def follow(self):
        r=self.rows[self.selected]
        ids=r.get("refs",[])+[r[k] for k in ("entity","source","target","asset") if k in r]
        key=self.choose("Follow reference",[self.rows[i] for i in ids])
        if key:self.navigate(key)

    def choose_asset(self):
        from .assets import choose_asset
        return choose_asset(self)

    def draw_narrative(self,children):
        from .narrative import draw
        draw(self,children)

    def narrative_tools(self):
        if self.active:
            from .narrative import toolbar
            toolbar(self)

    def sync_panel(self):
        from .sync_ui import panel
        panel(self)


