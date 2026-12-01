"""Presentation for the genre-neutral studio frontend."""
import tkinter as tk
from tkinter import ttk
from .book import CHAPTERS


class ChapterCards(ttk.Frame):
    """Chapter shortcuts with geometric covers and native keyboard controls."""
    def __init__(self,parent,app):
        super().__init__(parent,style="Page.TFrame")
        self.counts={}
        for col,(kind,label) in enumerate(CHAPTERS):
            self.columnconfigure(col,weight=1,uniform="chapters")
            card=ttk.Frame(self,style="Page.TFrame")
            card.grid(row=0,column=col,sticky="nsew",padx=(0,8))
            open_chapter=lambda k=kind:app.open_chapter(k)
            art=tk.Canvas(card,bg={"level":"#237d88","graph":"#815ab3","timeline":"#ab5c42"}[kind],height=49,highlightthickness=0,cursor="hand2")
            art.pack(fill="x")
            art.bind("<Configure>",lambda e,k=kind:self.cover(e.widget,k,e.width))
            art.bind("<Button-1>",lambda e,fn=open_chapter:fn())
            self.counts[kind]=tk.StringVar(value=label)
            ttk.Button(card,textvariable=self.counts[kind],style=kind+".Card.TButton",
                       command=open_chapter).pack(fill="x")

    @staticmethod
    def cover(c,kind,w):
        c.delete("all")
        if kind=="level":
            for x in range(-110,w,67):
                c.create_polygon(x,50,x+66,3,x+122,50,fill="#4fbcae",outline="")
                c.create_polygon(x+66,3,x+87,50,x+122,50,fill="#308f96",outline="")
        elif kind=="graph":
            for x in range(-30,w,83):
                c.create_line(x,9,x+40,38,x+83,9,fill="#dbc4f4",width=2)
                c.create_oval(x+33,31,x+47,45,fill="#f3c6e6",outline="")
                c.create_oval(x-5,4,x+5,14,fill="#e2c9fa",outline="")
        else:
            for x in range(-60,w,70):
                c.create_polygon(x,50,x+58,0,x+78,0,x+20,50,fill="#eda575",outline="")



def apply(app):
    nav, panel = "#182036", "#252f48"
    app.paper, app.ink, app.grid = "#242d45", "#f4f5fa", "#45506a"
    app.chapter_ink = {"level": "#176868", "graph": "#67458a", "timeline": "#375984"}
    app.tool_icons = {}
    app.configure(background=panel)
    style = app.style
    style.configure(".", font=("Segoe UI", 10), background=panel, foreground=app.ink,
                    fieldbackground=app.paper, bordercolor=app.grid)
    style.configure("TButton", padding=(10, 6),background="#35415e",relief="flat",borderwidth=0,focuscolor="#a3efe4")
    style.configure("TEntry",foreground="#172134",fieldbackground="#e9eef6",insertcolor="#172134",padding=5)
    style.configure("TCombobox",foreground="#172134",fieldbackground="#e9eef6")
    style.map("TCombobox",fieldbackground=[("readonly","#e9eef6")],foreground=[("readonly","#172134")])
    style.configure("Treeview",fieldbackground=app.paper,background=app.paper,foreground=app.ink)
    style.configure("TMenubutton",background="#35415e",foreground=app.ink)
    style.map("TMenubutton",background=[("active","#485779")])
    style.map("TCheckbutton",background=[("active","#38445f")])
    style.map("TButton", background=[("pressed", "#1c666c"), ("active", "#485779")])
    style.configure("TMenubutton", padding=(9, 6))
    style.configure("Cover.TFrame", background=nav)
    style.configure("Project.TLabel", background=nav, foreground="#edf2fb")
    style.configure("Section.TLabel", font=("Segoe UI", 12, "bold"))
    for name in ("Cover.TButton", "Brand.TButton"):
        style.configure(name, background=nav, foreground="#ffffff", borderwidth=0,
                        focuscolor="#99d8df", padding=(9, 7))
        style.map(name, background=[("active", "#394861")])
    style.configure("Brand.TButton", font=("Segoe UI", 16, "bold"))
    for kind, _ in CHAPTERS:
        name = kind + ".TButton"
        style.configure(name, foreground="white", background=app.chapter_ink[kind],
                        anchor="w", padding=(12, 9), borderwidth=0, focuscolor="white")
        style.map(name, background=[("active", "#394861")])
        style.configure(kind+".Card.TButton",background=app.chapter_ink[kind],foreground="white",
                        font=("Segoe UI",11,"bold"),anchor="w",padding=(10,5))
    app.detail.tag_configure("title", font=("Segoe UI", 20, "bold"), spacing3=6)
    app.detail.tag_configure("field", font=("Segoe UI", 11, "bold"), spacing1=6)
