"""The facing page of a level spread."""
import base64
import tkinter as tk
from tkinter import simpledialog, ttk
from .book import draw_paper


class LocationPage(tk.Canvas):
    fields=(("mechanics","Mechanics"),("loot","Loot"),("narrative","Plot relevance"))

    def __init__(self,parent,app):
        super().__init__(parent,highlightthickness=0)
        self.app=app
        self.links={}
        self.bind("<Configure>",lambda _:self.draw())
        self.bind("<MouseWheel>",lambda e:self.yview_scroll(-1 if e.delta>0 else 1,"units"))
        for key,label in self.fields:
            self.tag_bind(key,"<Button-1>",lambda _,k=key,l=label:self.edit_field(k,l))

    def edit_field(self,key,label):
        app=self.app
        row=app.rows[app.selected]
        if app.locked(row["id"]):return
        value=simpledialog.askstring(label,label,initialvalue=row.get(key,""),parent=app)
        if value is not None and value!=row.get(key,""):
            app.change(lambda:row.update({key:value}))

    def draw(self):
        a=self.app
        row=a.rows.get(a.selected,{})
        if not hasattr(a,"paper") or row.get("kind") not in ("level","object"):return
        self.delete("all")
        w,h=self.winfo_width(),self.winfo_height()
        if min(w,h)<4:return
        self.configure(bg=a.paper)
        draw_paper(self,a,w,h)
        x=23
        ink=a.ink
        def text(y,value,font,tag=""):
            item=self.create_text(x,y,text=value,font=font,anchor="nw",width=max(40,w-x-14),fill=ink,tags=tag)
            return self.bbox(item)[3]
        y=text(18,"SELECTED LOCATION" if row["kind"]=="object" else "LEVEL DETAILS",("Consolas",10))
        self.create_line(x,y+6,w-15,y+6,fill=a.grid if a.plain else "#baa582")
        y=text(y+17,row["name"],(a.face,27,"bold"))
        y=text(y+4,row.get("category") or row.get("shape") or row.get("dimension","Level"),(a.face,14))
        for key,label in self.fields:
            self.create_line(x,y+12,w-15,y+12,fill=a.grid if a.plain else "#c5b498")
            y=text(y+23,label,(a.face,17,"bold"),key)
            y=text(y+4,row.get(key) or "Add "+label.lower(),(a.face,14),key)
        if row.get("notes"):
            y=text(y+18,"Notes",(a.face,17,"bold"))
            y=text(y+4,row["notes"],(a.face,14))
        refs=row.get("refs",[])
        for key in set(self.links)-set(refs):
            self.links.pop(key).destroy()
        for key in refs:
            if key not in self.links:
                self.links[key]=ttk.Button(self,command=lambda k=key:a.navigate(k))
            link=self.links[key]
            link.configure(text="↗   "+a.rows[key]["name"]+"     ›")
            y+=14
            self.create_window(x,y,anchor="nw",window=link,width=max(40,w-x-18))
            y+=link.winfo_reqheight()
        if row.get("footprint") and row.get("asset"):
            digest=a.rows[row["asset"]]["hash"]
            if getattr(self,"image_digest",None)!=digest:
                self.engraving=tk.PhotoImage(master=self,data=base64.b64encode(a.store.blob(digest)))
                self.image_digest=digest
            y=max(y,h-self.engraving.height()-38)
            self.create_image(w//2,y+18,image=self.engraving,anchor="n")
            y+=18+self.engraving.height()
        self.configure(scrollregion=(0,0,w,max(h,y+14)))
