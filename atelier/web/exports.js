import { api, choose, form, base64 } from "./app.js";

function save(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}

async function download(url, filename) {
  const response = await fetch(url);
  if (!response.ok) throw Error("Export failed. " + (await response.text()));
  save(await response.blob(), filename);
}

function files(project, format, options = {}) {
  return new URL("/files?" + new URLSearchParams({ project, format, ...options }), location.href);
}

async function designBook(id) {
  const chapters = ["Levels", "Characters", "History and lore"];
  const spec = [["style", "Print style", document.body.classList.contains("book") ? "Notebook" : "Clean print",
    ["Notebook", "Clean print"]], ...chapters.map(c => [c,c,"Include",["Include","Skip"]])];
  const options = await form("Export design book", spec, "Print / Save as PDF");
  if (!options) return;
  const url = files(id, "print", {style: options.style === "Notebook" ? "notebook" : "clean"});
  const selected = chapters.filter(c => options[c] === "Include");
  if (!selected.length) throw Error("Include at least one chapter.");
  selected.forEach(c => url.searchParams.append("chapter", c));
  document.querySelector("#print-book")?.remove();
  const frame = document.createElement("iframe");
  frame.id = "print-book";
  frame.title = "Design book print preview";
  frame.style.cssText = "position:fixed;width:1px;height:1px;border:0;bottom:0;right:0";
  frame.onload = async () => {
    await Promise.all(Array.from(frame.contentDocument.images, image => image.decode().catch(() => {})));
    frame.contentWindow.focus();
    frame.contentWindow.print();
  };
  frame.src = url;
  document.body.append(frame);
}

export async function exportProject(project) {
  const format = await choose("Export project", [
    ["archive", "Game Studio archive"], ["pdf", "Design book (PDF)"],
    ["markdown", "Markdown and images (ZIP)"], ["json", "Project data (JSON)"]
  ]);
  if (!format) return;
  if (format === "pdf") return designBook(project.id);
  if (format === "archive") return download("/export/" + project.id, project.name + ".gamestudio");
  if (format === "markdown") return download(files(project.id, format), project.name + "-documents.zip");
  const { doc } = await api("open", {id: project.id});
  save(new Blob([JSON.stringify(doc, null, 2)], {type: "application/json"}), project.name + ".json");
}

async function levelPNG(doc, board) {
  const planar = board.dimension === "2D";
  const spec = [["width", "Image width (pixels)", "1920", "number"]];
  if (planar) for (const option of ["Labels", "Grid", "Background map"])
    spec.push([option, option, option === "Grid" ? "Hide" : "Show", ["Show", "Hide"]]);
  const options = await form("Export level image", spec, "Download PNG");
  if (!options) return;
  const width = Number(options.width);
  if (!Number.isInteger(width) || width < 64 || width > 8192) throw Error("Choose a width between 64 and 8192 pixels.");
  const source = document.querySelector(".drawing");
  await source.geometryReady;
  const bounds = source.getBoundingClientRect();
  const height = Math.max(1, Math.round(width * bounds.height / bounds.width));
  if (width * height > 40000000) throw Error("Choose a smaller export width.");
  const drawing = source.cloneNode(true);
  drawing.removeAttribute("class");
  drawing.setAttribute("width",width);
  drawing.setAttribute("height",height);
  if (options.Labels === "Hide") drawing.querySelectorAll("text").forEach(n => n.remove());
  if (options["Background map"] === "Hide") for (const node of drawing.querySelectorAll("[data-id]"))
    if (doc.records[node.dataset.id]?.map_underlay) node.remove();
  for (const image of drawing.querySelectorAll("image")) {
    const res = await fetch(image.getAttribute("href"));
    if (!res.ok) throw Error("A map image could not be loaded.");
    const blob = await res.blob();
    image.setAttribute("href", "data:" + blob.type + ";base64," + await base64(blob));
  }
  for (const label of drawing.querySelectorAll("text"))
    label.setAttribute("style","font:13px sans-serif;fill:#282b28;stroke:#fff8e9;stroke-width:3;paint-order:stroke");
  const canvas = document.createElement("canvas");
  canvas.width = width; canvas.height = height;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#faf5e8"; ctx.fillRect(0,0,width,height);
  if (options.Grid === "Show") {
    const box = source.viewBox.baseVal;
    let step = Number(board.grid) || 20;
    const scale = Math.min(width / box.width, height / box.height);
    while (step * scale < 5) step *= 2;
    const ns = drawing.namespaceURI;
    const pattern = document.createElementNS(ns,"pattern");
    pattern.id = "export-grid";
    pattern.setAttribute("patternUnits","userSpaceOnUse");
    pattern.setAttribute("width",step);
    pattern.setAttribute("height",step);
    const path = document.createElementNS(ns,"path");
    path.setAttribute("d", "M " + step + " 0 H 0 V " + step);
    path.setAttribute("fill","none");
    path.setAttribute("stroke","#827865");
    path.setAttribute("stroke-width",1 / scale);
    pattern.append(path);
    const defs = document.createElementNS(ns,"defs");
    defs.append(pattern);
    drawing.prepend(defs);
    const grid = document.createElementNS(ns,"rect");
    const cx = box.x + box.width / 2, cy = box.y + box.height / 2;
    for (const [k,v] of Object.entries({x:cx-width/scale/2,y:cy-height/scale/2,
      width:width/scale,height:height/scale,fill:"url(#export-grid)"})) grid.setAttribute(k,v);
    const layers = drawing.querySelector("g");
    const maps = Array.from(layers.children).filter(n => doc.records[n.dataset.id]?.map_underlay);
    if (maps.length) maps.at(-1).after(grid);
    else layers.prepend(grid);
  }
  const image = new Image();
  const url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(drawing)], {type:"image/svg+xml;charset=utf-8"}));
  try { image.src=url; await image.decode(); ctx.drawImage(image,0,0); }
  finally { URL.revokeObjectURL(url); }
  const blob = await new Promise(resolve => canvas.toBlob(resolve, "image/png"));
  if (!blob) throw Error("Could not encode the image.");
  save(blob,board.name+".png");
}

export async function exportPage(doc, board) {
  const formats = board.kind === "graph" ? [["svg","Relationship diagram (SVG)"],["csv","Edge list (CSV)"]]
    : board.kind === "timeline" ? [["csv","Timeline placements (CSV)"]]
    : [["png","Current view (PNG)"]];
  if (board.dimension === "3D") formats.push(["glb","3D blockout (GLB)"]);
  const format = formats.length === 1 ? formats[0][0] : await choose("Export page",formats);
  if (!format) return;
  if (format === "png") return levelPNG(doc, board);
  const options = {page:board.id};
  if (format === "glb") {
    const v = await form("Export 3D blockout",[["scale","Metres per world unit","1","number"]],"Download GLB");
    if (!v) return;
    options.scale = v.scale;
  }
  return download(files(doc.id,format,options),board.name+"."+format);
}
