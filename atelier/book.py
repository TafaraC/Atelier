"""Book-cover lettering, chapter inks and the notebook contents page."""

import math
from pathlib import Path
from tkinter import ttk
import tkinter as tk


CHAPTERS = (("level", "Levels"), ("graph", "Characters"), ("timeline", "History & lore"))


def style_book(app):
    colours = (
               "#fcf4e3", "#322c25", "#e4d7c1", "#f4e8d3", "#e3cfb2",
               "#245f51", "#9b4536", "#395975", "#265f53", "#984632", "#355c7a")
    app.paper, app.ink, app.grid, panel, selection, *pigments = colours
    app.chapter_ink = dict(zip(("level", "graph", "timeline"), pigments[3:]))
    style = app.style
    style.configure(".", background=panel, foreground=app.ink, fieldbackground=app.paper, font=("Segoe UI", 10))
    cover = "#39271c"
    style.configure("Cover.TFrame", background=cover)
    for name, font in (("Title", ("Garamond", 24, "italic")), ("Project", ("Garamond", 13))):
        style.configure(name+".TLabel", background=cover, foreground="#fff2d5", font=font)
    style.configure("Section.TLabel", font=("Garamond", 14, "bold"))
    style.configure("TButton", padding=(9, 6), relief="flat", borderwidth=1,
                    bordercolor=panel, lightcolor=panel, darkcolor=panel,
                    focuscolor=app.ink, focusthickness=2)
    style.configure("Tool.TButton",padding=(4,5))
    style.map("Tool.TButton",background=[("pressed","#ceab80"),("active",selection)])
    style.configure("TEntry", padding=4, insertcolor=app.ink)
    style.map("TEntry",bordercolor=[("focus",app.chapter_ink["level"])])
    style.map("TButton", background=[("active", selection)], foreground=[("active", app.ink)])
    style.configure("Treeview", background=app.paper, fieldbackground=app.paper, foreground=app.ink, rowheight=27)
    style.map("Treeview", background=[("selected", selection)], foreground=[("selected", app.ink)])
    style.map("TCombobox", fieldbackground=[("readonly", app.paper)], foreground=[("readonly", app.ink)])
    style.configure("Cover.TButton",background=cover,foreground="#f8e8ce",font=("Segoe UI",10),
                    bordercolor="#917a62",focuscolor="#f4d5a1",padding=(10,4))
    style.configure("Brand.TButton",background=cover,foreground="#f6d69a",font=("Garamond",23),
                    focuscolor="#f6d69a",padding=(3,0))
    for name in ("Cover.TButton","Brand.TButton"):
        style.map(name,background=[("active","#59402c")],foreground=[("active","#fff3cc")])
    app.button_faces={key:tk.PhotoImage(master=app,file=str(Path(__file__).with_name("outline_"+key+".png")))
                      for key in ("normal","active","selected","cover")}
    for name,normal in (("ink.outline","normal"),("cover.outline","cover")):
        style.element_create(name,"image",app.button_faces[normal],
                             ("pressed",app.button_faces["selected"]),("active",app.button_faces["active"]),
                             border=(6,6,6,6),sticky="nsew")
        layout=[(name,{"sticky":"nsew","children":[("Button.focus",{"sticky":"nsew","children":[
                ("Button.padding",{"sticky":"nsew","children":[("Button.label",{"sticky":"nsew"})]})]})]})]
        if normal=="normal":
            style.layout("TButton",layout)
            style.configure("TButton",font=("Garamond",12,"bold"),padding=(10,5))
            style.configure("Tool.TButton",font=("Garamond",12,"bold"),padding=(6,5))
            style.layout("TMenubutton",[(name,{"sticky":"nsew","children":[("Menubutton.padding",{
                "sticky":"nsew","children":[("Menubutton.indicator",{"side":"right"}),
                ("Menubutton.label",{"side":"left"})]})]})])
            style.configure("TMenubutton",font=("Garamond",12,"bold"),padding=(9,5))
        else:
            style.layout("Cover.TButton",layout)
            style.map("Cover.TButton",foreground=[("pressed",app.ink),("active",app.ink)])
    style.layout("Brand.TButton",[("Button.focus",{"children":[("Button.label",{})]})])
    style.configure("Brand.TButton",font=("Garamond",26,"bold"))
    app.tool_icons={name:tk.PhotoImage(master=app,file=str(Path(__file__).with_name("ink_"+name.lower()+".png")))
                    for name in ("Select","Hand","Room","Route","Marker","Undo")}
    app.tab_images={}
    for kind,_ in CHAPTERS:
        image=tk.PhotoImage(master=app,file=str(Path(__file__).with_name("tab_"+kind+".png")))
        app.tab_images[kind]=image
        element=kind+".ribbon"
        style.element_create(element,"image",image,border=(4,5,10,5),sticky="nsew")
        name=kind+".TButton"
        style.layout(name,[(element,{"sticky":"nsew","children":[("Button.focus",{"sticky":"nsew",
                     "children":[("Button.padding",{"sticky":"nsew","children":[("Button.label",{"sticky":"nsew"})]})]})]})])
        style.configure(name,foreground="#fff1db",focuscolor="#fff1db",font=("Garamond",12),padding=(6,9))
        style.map(name,foreground=[("active","#ffffff")])
    app.detail.tag_configure("title", font=("Garamond", 22, "bold"), spacing3=4)
    app.detail.tag_configure("field", foreground=app.ink, font=("Garamond", 13, "bold"), spacing1=4)



PAGE_TYPES = {
    "level": (("level", "Level"),),
    "graph": (("graph", "Graph"), ("character", "Character"), ("faction", "Faction")),
    "timeline": (("timeline", "Timeline"), ("event", "Event"), ("era", "Era"), ("lore", "Lore")),
}


class PageBrowser(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, style="Page.TFrame")
        self.app = app
        self.keys = []
        self.query = tk.StringVar(master=self)
        ttk.Label(self, text="Find a page", style="Page.TLabel").pack(anchor="w")
        ttk.Entry(self, textvariable=self.query).pack(fill="x", pady=(2, 6))
        actions = ttk.Frame(self, style="Page.TFrame")
        actions.pack(side="bottom", fill="x", pady=(6, 0))
        self.open_button = ttk.Button(actions, text="Open", command=self.open)
        self.open_button.pack(side="left")
        self.create_button = ttk.Menubutton(actions, text="New page")
        self.create_button.pack(side="right")
        self.menu = tk.Menu(self.create_button, tearoff=False)
        self.create_button.configure(menu=self.menu)
        self.listing = tk.Listbox(self, activestyle="underline", exportselection=False,
                                  font=("Segoe UI", 10), borderwidth=0, highlightthickness=1)
        scroll = ttk.Scrollbar(self, command=self.listing.yview)
        scroll.pack(side="right", fill="y")
        self.listing.configure(yscrollcommand=scroll.set)
        self.listing.pack(fill="both", expand=True)
        self.listing.bind("<Return>", self.open)
        self.listing.bind("<Double-1>", self.open)
        self.query.trace_add("write", lambda *_: self.populate())

    def theme(self):
        a = self.app
        a.style.configure("Page.TFrame", background=a.paper)
        a.style.configure("Page.TLabel", background=a.paper, foreground=a.ink)
        self.listing.configure(bg=a.paper, fg=a.ink, selectbackground=a.chapter_ink["level"],
                               selectforeground="white" if a.plain else a.paper, highlightbackground=a.grid, highlightcolor=a.ink)

    def populate(self):
        a = self.app
        types = dict(PAGE_TYPES[a.chapter])
        self.menu.delete(0, "end")
        for kind, label in types.items():
            action = a.new_level if kind == "level" else lambda k=kind: a.new_record(k)
            self.menu.add_command(label="New "+label.lower(), command=action)
        chosen = self.listing.curselection()
        previous = self.keys[chosen[0]] if chosen and self.keys else None
        self.keys.clear()
        self.listing.delete(0, "end")
        needle = self.query.get().strip().casefold()
        for row in sorted(a.rows.values(), key=lambda r: r["name"].casefold()):
            if row["kind"] in types:
                label = row.get("dimension", types[row["kind"]])+"  ·  "+row["name"]
                if needle in label.casefold():
                    self.keys.append(row["id"])
                    self.listing.insert("end", label)
        if self.keys:
            index = self.keys.index(previous) if previous in self.keys else 0
            self.listing.selection_set(index)
            self.listing.activate(index)
            self.listing.see(index)
        else:
            self.listing.insert("end", "No matching pages" if needle else "No pages yet")
        self.open_button.configure(state="normal" if self.keys else "disabled")

    def focus_list(self):
        (self.listing if self.keys else self.create_button).focus_set()

    def open(self, _=None):
        selection = self.listing.curselection()
        if self.keys and selection:
            self.app.navigate(self.keys[selection[0]])
            if self.app.active:
                self.app.canvas.focus_set()
            else:
                self.app.edit()
        return "break"


def draw_index(canvas, app, width, height):
    if width < 50 or height < 50:
        return
    if app.plain:
        offset=108 if app.selected==app.doc["id"] else 0
        canvas.create_text(20,offset+12,anchor="nw",text=dict(CHAPTERS)[app.chapter],font=(app.face,18,"bold"),fill=app.ink)
        app.pages.place(x=20,y=offset+54,width=max(80,width-40),height=max(65,height-offset-66))
        app.viewstatus.set("Project index")
        return
    spread = width >= 545
    spine = int(width*.46)
    ink = app.chapter_ink[app.chapter]
    left = 30 if spread else 19
    if spread:
        canvas.create_line(spine-3, 0, spine-3, height, fill=app.grid, width=5)
        canvas.create_line(spine+2, 0, spine+2, height, fill=app.grid)
        for y in range(40, height-12, 63):
            canvas.create_oval(spine-12,y-2,spine-8,y+2,fill=app.ink,outline="")
            canvas.create_oval(spine+8,y-2,spine+12,y+2,fill=app.ink,outline="")
            canvas.create_line(spine-10,y,spine,y-6,spine+10,y,smooth=True,fill=app.ink,width=2)
        canvas.create_text(left,34,anchor="nw",text="PROJECT DESIGN BOOK",font=("Consolas",10),fill=ink)
        title = canvas.create_text(left,61,anchor="nw",width=spine-left-24,
                                   text=app.rows[app.doc["id"]]["name"],font=("Garamond",23,"italic"),fill=app.ink)
        top = canvas.bbox(title)[3]+20
        for kind,label in CHAPTERS:
            tag="chapter-"+kind
            colour=app.chapter_ink[kind]
            canvas.create_rectangle(left,top,spine-22,top+39,fill=app.paper,outline=app.grid,tags=tag)
            canvas.create_rectangle(left,top,left+6,top+39,fill=colour,outline="",tags=tag)
            canvas.create_text(left+15,top+19,anchor="w",text=label,font=("Garamond",13),fill=colour,tags=tag)
            top+=46
        # A miniature contour sketch in the lower margin of the title page.
        if height-top>115:
            for ring in range(6):
                points=[]
                for i in range(48):
                    angle=2*math.pi*i/48
                    radius=(1-ring*.13)*(1+.14*math.sin(3*angle)+.1*math.cos(5*angle))
                    points.extend((spine*.48+spine*.29*radius*math.cos(angle),
                                   height-72+39*radius*math.sin(angle)))
                canvas.create_polygon(points,smooth=True,fill="",outline=app.grid if ring%2 else ink)
    page_left = spine+27 if spread else left
    page_right = width-20
    canvas.create_text(page_left,26,anchor="nw",text=dict(CHAPTERS)[app.chapter],
                       fill=ink,font=("Garamond",20,"bold"))
    canvas.create_line(page_left,68,page_right,68,fill=ink)
    app.pages.place(x=page_left,y=82,width=max(80,page_right-page_left),height=max(85,height-105))
    app.viewstatus.set("Project index")


def draw_paper(canvas, app, width, height, filename="paper_parchment.png"):
    """Fit the page surface while keeping the book corners at their natural scale."""
    if app.plain or not app.texture.get() or min(width,height)<2:
        return
    if filename=="paper_parchment.png":
        leaf=canvas.master
        while leaf is not None and not isinstance(leaf,Leaf):
            leaf=leaf.master
        if leaf is not None:
            leaf.surfaces.add(canvas)
            if hasattr(leaf,"paper_sheet"):
                x=leaf.winfo_rootx()-canvas.winfo_rootx()
                y=leaf.winfo_rooty()-canvas.winfo_rooty()
                canvas.create_image(x,y,image=leaf.paper_sheet,anchor="nw",tags="paper")
            return
    key = (width,height,app.paper,filename)
    if getattr(canvas,"paper_key",None)!=key:
        if getattr(canvas,"paper_file",None)!=filename:
            canvas.paper_source=tk.PhotoImage(master=canvas,file=str(Path(__file__).with_name(filename)))
            canvas.paper_file=filename
        source=canvas.paper_source
        # Stretch the complete sheet so irregular stains blend continuously across the page.
        try:
            from PIL import Image, ImageTk
        except ImportError:
            strip=tk.PhotoImage(master=canvas,width=width,height=source.height())
            for x in range(width):
                sx=x*source.width()//width
                canvas.tk.call(strip,"copy",source,"-from",sx,0,sx+1,source.height(),"-to",x,0)
            sheet=tk.PhotoImage(master=canvas,width=width,height=height)
            for y in range(height):
                sy=y*source.height()//height
                canvas.tk.call(sheet,"copy",strip,"-from",0,sy,width,sy+1,"-to",0,y)
        else:
            with Image.open(Path(__file__).with_name(filename)) as page:
                if filename.startswith("leaf_"):
                    # Fixed corner and spine widths keep the binding legible at any aspect ratio.
                    border = min(22, width//2, height//2)
                    fitted = Image.new("RGB", (width,height))
                    for x1,x2,l,r in zip((0,54,page.width-54),(54,page.width-54,page.width),
                                          (0,border,width-border),(border,width-border,width)):
                        for y1,y2,t,b in zip((0,54,page.height-54),(54,page.height-54,page.height),
                                              (0,border,height-border),(border,height-border,height)):
                            if r>l and b>t:
                                fitted.paste(page.crop((x1,y1,x2,y2)).resize((r-l,b-t), Image.Resampling.BILINEAR),(l,t))
                else:
                    fitted = page.resize((width,height),Image.Resampling.BILINEAR)
                sheet=ImageTk.PhotoImage(fitted,master=canvas)
        canvas.paper_sheet=sheet
        canvas.paper_key=key
    canvas.create_image(0,0,image=canvas.paper_sheet,anchor="nw",tags="paper")

class PaperPanel(tk.Canvas):
    """Lay out live widgets on a clipped portion of their parent page."""
    def __init__(self,parent,app):
        super().__init__(parent,width=1,height=1,borderwidth=0,highlightthickness=0)
        self.app=app
        self.bind("<Configure>",lambda _:self.repaint())

    def repaint(self):
        if not hasattr(self.app,"paper"):return
        if self.cget("background")!=self.app.paper:
            self.configure(background=self.app.paper)
        self.delete("paper")
        draw_paper(self,self.app,self.winfo_width(),self.winfo_height())


class Leaf(tk.Canvas):
    """A resizable scanned leaf with a clear writing area and visible binding."""
    def __init__(self,parent,app,side):
        super().__init__(parent,highlightthickness=0,width=200,height=160,background="#f1e3c8")
        self.app=app
        self.side=side
        self.surfaces=set()
        self.body=ttk.Frame(self) if app.plain else PaperPanel(self,app)
        left,right=(25,17) if side=="left" else (15,22)
        if app.plain:left=right=0
        self.body.place(x=left,y=13,relwidth=1,width=-left-right,relheight=1,height=-26)
        self.bind("<Configure>",lambda _:self.paint())

    def paint(self):
        if not hasattr(self.app,"paper"):return
        self.delete("all")
        w,h=self.winfo_width(),self.winfo_height()
        if self.app.plain:
            self.configure(background=self.app.paper)
            return
        draw_paper(self,self.app,w,h,"leaf_"+self.side+".png")
        # A sash move can shift the image origin without resizing every child.
        self.after_idle(self.align_surfaces)
        if self.app.texture.get():
            return
        seam=w if self.side=="left" else 0
        direction=-1 if self.side=="left" else 1
        for fraction in (.2,.5,.8):
            y=round(h*fraction)
            tip=seam+direction*10
            self.create_oval(tip-2,y-2,tip+2,y+2,fill="#523e2b",outline="")
            self.create_line(seam,y-2,tip+direction*2,y,fill="#755336",width=3)
            self.create_line(seam,y-3,tip,y-1,fill="#bb9969")


    def align_surfaces(self):
        for surface in tuple(self.surfaces):
            if not surface.winfo_exists():
                self.surfaces.discard(surface)
                continue
            if not surface.winfo_ismapped():continue
            surface.delete("paper")
            draw_paper(surface,self.app,surface.winfo_width(),surface.winfo_height())
            surface.tag_lower("paper")
