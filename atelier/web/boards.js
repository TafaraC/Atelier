import {
  state,
  rows,
  get,
  children,
  rec,
  title,
  el,
  add,
  btn,
  form,
  choose,
  file,
  base64,
  api,
  change,
  render,
  report,
  locked,
  properties,
} from "./app.js";
let tool, zoom, pan, angle, projection, snap, route;
export function resetView() {
  tool = "Select";
  zoom = 1;
  pan = [0, 0];
  angle = 0.65;
  projection = "Orbit";
  snap = true;
  route = [];
}
const fills = {
  Marker: "#ab6746",
  Route: "#538187",
  Cylinder: "#7d9381",
  Ramp: "#ba9468",
  Region: "#979e72",
};
function svg(tag, attrs = {}, parent) {
  const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  if (parent) parent.append(n);
  return n;
}
function select(options, value, fn, label) {
  const s = el("select");
  s.setAttribute("aria-label", label);
  for (const [id, text] of options) s.add(new Option(text, id));
  s.value = value;
  s.onchange = () => Promise.resolve(fn(s.value)).catch(report);
  return s;
}
function text(parent, x, y, value, attrs = {}) {
  const n = svg("text", { x, y, ...attrs }, parent);
  n.textContent = value;
  return n;
}
function asset(r) {
  return "/blob/" + get(r.asset).hash;
}
async function imageData() {
  const f = await file("image/png,image/gif,image/jpeg,image/webp,image/bmp");
  if (!f) return;
  if (f.size > 64 * 1024 * 1024)
    throw Error("Choose an image smaller than 64 MiB.");
  const bitmap = await createImageBitmap(f);
  const w = bitmap.width,
    h = bitmap.height;
  const c = el("canvas");
  c.width = w;
  c.height = h;
  c.getContext("2d").drawImage(bitmap, 0, 0);
  bitmap.close();
  const blob = await new Promise((resolve) => c.toBlob(resolve, "image/png"));
  const result = await api("asset", { image: await base64(blob) });
  return {
    w,
    h,
    name: f.name,
    asset:
      rows().find((r) => r.kind === "asset" && r.hash === result.hash) ||
      rec("asset", f.name, { hash: result.hash }),
  };
}
async function importMap(board) {
  const old = children(board.id).find((r) => r.map_underlay);
  if (
    old &&
    !confirm(
      "Replace the map and keep placed objects at their current coordinates?",
    )
  )
    return;
  const image = await imageData();
  if (!image) return;
  const { w, h, asset, name } = image;
  const layer = old
    ? { ...get(old.layer), locked: true, hidden: false }
    : rec("layer", "Map artwork", { parent: board.id, locked: true });
  const width = old?.size[0] || w * Math.min(1, 1200 / Math.max(w, h));
  const plate = old
    ? { ...old }
    : rec("object", name, {
        shape: "Image",
        dimension: "2D",
        pos: [0, 0],
        rotation: [0, 0],
        parent: board.id,
        map_underlay: true,
        colour: "#b3a78f",
      });
  Object.assign(plate, {
    asset: asset.id,
    name,
    layer: layer.id,
    size: [width, (width * h) / w],
  });
  const layout =
    children(board.id).find(
      (r) => r.kind === "layer" && r.id !== layer.id && !r.hidden && !r.locked,
    ) || rec("layer", "Layout", { parent: board.id });
  state.layer = layout.id;
  await change((rs) => {
    for (const r of [layer, asset, plate, layout]) rs[r.id] = r;
  });
}
function coordinates(point) {
  if (point.length === 2) return point;
  const [x, y, z] = point,
    c = Math.cos(angle),
    s = Math.sin(angle);
  if (projection === "Front") return [x, -y];
  if (projection === "Side") return [z, -y];
  if (projection === "Top") return [x, z];
  return [x * c - z * s, (x * s + z * c) * 0.52 - y * 0.85];
}
function world(x, y, board) {
  let p;
  if (board.dimension !== "3D") p = [x, y];
  else if (projection === "Front") p = [x, -y, 0];
  else if (projection === "Side") p = [0, -y, x];
  else if (projection === "Top") p = [x, 0, y];
  else
    p = [
      x * Math.cos(angle) + (y / 0.52) * Math.sin(angle),
      0,
      -x * Math.sin(angle) + (y / 0.52) * Math.cos(angle),
    ];
  const grid = Number(board.grid) || 20;
  return snap ? p.map((v) => Math.round(v / grid) * grid) : p;
}
function shape(board, kind, pos, size, other = {}) {
  const layer = get(state.layer);
  if (!layer || locked({ layer: layer.id }) || layer.hidden)
    throw Error("Select an unlocked, visible drawing layer.");
  return rec("object", kind, {
    parent: board.id,
    dimension: board.dimension,
    shape: kind,
    layer: layer.id,
    pos,
    size,
    rotation: pos.map(() => 0),
    colour: fills[kind] || "#859695",
    ...other,
  });
}
async function put(r) {
  await change((rs) => (rs[r.id] = r));
  state.selected = r.id;
  render();
}
async function draw3d(g, items, board) {
  const solids = items.filter(
    (r) => !["Marker", "Text", "Image", "Route", "Sketch"].includes(r.shape),
  );
  if (!solids.length) return;
  const output = await api("faces", { objects: solids });
  if (!g.isConnected || state.board !== board.id) return;
  const depth = ([x, y, z]) =>
    projection === "Top"
      ? -y
      : projection === "Front"
        ? z
        : projection === "Side"
          ? x
          : -(x * Math.sin(angle) + z * Math.cos(angle)) * 0.85 - y * 0.52;
  const all = solids.flatMap((r) =>
    output[r.id].map((face, i) => ({
      r,
      face,
      i,
      d: face.reduce((sum, p) => sum + depth(p), 0) / face.length,
    })),
  );
  for (const { r, face, i } of all.sort((a, b) => b.d - a.d))
    svg(
      "polygon",
      {
        points: face.map((p) => coordinates(p).join(",")).join(" "),
        fill: r.colour,
        "fill-opacity": 0.74 + (i % 3) * 0.1,
        stroke: r.id === state.selected ? "#d98243" : "#32443f",
        "data-id": r.id,
      },
      g,
    );
}
function paint(g, r) {
  const [x, y] = coordinates(r.pos),
    [w, h] = r.size;
  const item = svg(
    "g",
    { "data-id": r.id, transform: "translate(" + x + " " + y + ")" },
    g,
  );
  const stroke = r.id === state.selected ? "#d97437" : "#344041";
  if (r.shape === "Image") {
    svg(
      "image",
      {
        href: asset(r),
        x: -w / 2,
        y: -h / 2,
        width: w,
        height: h,
        preserveAspectRatio: "none",
      },
      item,
    );
    return;
  }
  if (["Route", "Sketch"].includes(r.shape)) {
    const origin = coordinates(r.pos);
    const pts = (r.points || []).map((p) =>
      coordinates(p.map((v, i) => v + r.pos[i]))
        .map((v, i) => v - origin[i])
        .join(","),
    );
    svg(
      "polyline",
      {
        points: pts.join(" "),
        stroke: r.colour,
        "stroke-width": 3,
        fill: "none",
      },
      item,
    );
    return;
  }
  if (r.shape === "Text") {
    text(item, 0, 0, r.name);
    return;
  }
  if (r.shape === "Marker") {
    svg("circle", { r: 6, fill: r.colour, stroke, "stroke-width": 2 }, item);
    text(item, 10, -7, r.name);
    return;
  }
  item.setAttribute(
    "transform",
    "translate(" + x + " " + y + ") rotate(" + (r.rotation?.[0] || 0) + ")",
  );
  if (r.shape === "Ellipse")
    svg("ellipse", { rx: w / 2, ry: h / 2, fill: r.colour, stroke }, item);
  else
    svg(
      "rect",
      { x: -w / 2, y: -h / 2, width: w, height: h, fill: r.colour, stroke },
      item,
    );
}
async function narrativeAction(board, action) {
  const items = children(board.id);
  let r;
  if (action === "Add track") {
    const v = await form(action, [["name", "Track name"]]);
    if (v) r = rec("track", v.name, { parent: board.id });
  }
  if (action === "Place profile") {
    const id = await choose(
      action,
      rows()
        .filter((r) => ["character", "faction"].includes(r.kind))
        .map((r) => [r.id, r.name]),
    );
    if (id) {
      const placed = items.find((n) => n.entity === id);
      if (placed) {
        state.selected = placed.id;
        render();
        return;
      }
      const n = items.filter((r) => r.kind === "node").length;
      r = rec("node", get(id).name, {
        entity: id,
        parent: board.id,
        pos: [((n % 3) - 1) * 180, Math.floor(n / 3) * 85],
      });
    }
  }
  if (action === "Relationship") {
    const ids = items
      .filter((r) => r.kind === "node")
      .map((r) => [r.entity, get(r.entity).name]);
    if (ids.length < 2) throw Error("Place two profiles first.");
    const v = await form(action, [
      ["name", "Relationship"],
      ["source", "From", ids[0][0], ids],
      ["target", "To", ids[1][0], ids],
      [
        "direction",
        "Direction",
        "Directed",
        ["Directed", "Mutual", "Undirected"],
      ],
    ]);
    if (v) {
      if (v.source === v.target) throw Error("Choose two different profiles.");
      r = rec("edge", v.name, { ...v, parent: board.id, category: v.name });
    }
  }
  if (action === "Place event") {
    const tracks = items
      .filter((r) => r.kind === "track")
      .map((r) => [r.id, r.name]);
    const events = rows()
      .filter((r) => ["event", "era"].includes(r.kind))
      .map((r) => [r.id, r.name]);
    if (!tracks.length || !events.length)
      throw Error("Create a track and an event or era first.");
    const v = await form(action, [
      ["track", "Track", tracks[0][0], tracks],
      ["entity", "Event or era", events[0][0], events],
      ["start", "Start", 0, "number"],
      ["end", "End (optional)", "", "number"],
    ]);
    if (v) {
      const start = Number(v.start),
        end = Number(v.end || v.start);
      if (end < start) throw Error("End must follow start.");
      r = rec("entry", get(v.entity).name, {
        parent: board.id,
        entity: v.entity,
        track: v.track,
        start,
        end,
      });
    }
  }
  if (r) await put(r);
}
function narrative(g, board, items) {
  const nodes = items.filter((r) => r.kind === "node"),
    tracks = items.filter((r) => r.kind === "track");
  for (const r of items.filter((r) => r.kind === "edge")) {
    const a = nodes.find((n) => n.entity === r.source),
      b = nodes.find((n) => n.entity === r.target);
    if (!a || !b) continue;
    const group = svg("g", { "data-id": r.id }, g);
    svg(
      "line",
      {
        x1: a.pos[0],
        y1: a.pos[1],
        x2: b.pos[0],
        y2: b.pos[1],
        stroke: "currentColor",
      },
      group,
    );
    text(
      group,
      (a.pos[0] + b.pos[0]) / 2,
      (a.pos[1] + b.pos[1]) / 2 - 5,
      r.name,
    );
  }
  for (const n of nodes) {
    const [x, y] = n.pos,
      group = svg("g", { "data-id": n.id }, g);
    svg(
      "rect",
      {
        x: x - 72,
        y: y - 22,
        width: 144,
        height: 44,
        rx: 6,
        fill: "var(--panel)",
        stroke: "var(--accent)",
      },
      group,
    );
    text(group, x, y + 4, get(n.entity).name, { "text-anchor": "middle" });
  }
  const scale = Number(board.spacing) || 30,
    origin = Number(board.origin) || 0;
  tracks.forEach((t, i) => {
    const y = (i - (tracks.length - 1) / 2) * 96;
    svg("line", { x1: -350, y1: y, x2: 350, y2: y, stroke: "var(--rule)" }, g);
    text(g, -342, y - 15, t.name, { "data-id": t.id });
    for (const r of items.filter(
      (r) => r.kind === "entry" && r.track === t.id,
    )) {
      const x = (r.start - origin) * scale,
        group = svg("g", { "data-id": r.id }, g);
      svg(
        "rect",
        {
          x,
          y: y - 5,
          width: Math.max(10, ((r.end ?? r.start) - r.start) * scale),
          height: 12,
          rx: 4,
          fill: "var(--accent)",
        },
        group,
      );
      text(group, x, y + 26, get(r.entity).name);
    }
  });
}
export function drawBoard(parent, board) {
  const toolbar = el("div", "tools"),
    surface = svg("svg", {
      class: "drawing",
      role: "img",
      "aria-label": board.name + " editing canvas",
    }),
    bar = el("div", "tools");
  const workspace = add(el("div", "board-surface"), surface);
  add(parent, toolbar, workspace, bar);
  const items = children(board.id),
    layers = items.filter((r) => r.kind === "layer"),
    level = board.kind === "level",
    three = board.dimension === "3D";
  if (tool === "Select" && !items.some(r => ["object","track","node"].includes(r.kind))) {
    const hint = level ? "Choose a drawing tool to place your first object."
      : board.kind === "graph" ? "Place a character or faction to start this graph."
      : "Add a track to start arranging events.";
    const art = level ? "levels" : board.kind === "graph" ? "profiles" : "history";
    const image = el("img");
    image.src = art + ".jpg";
    image.alt = "";
    workspace.append(add(el("div","empty-board"), image, el("p","",hint)));
  }
  if (level) {
    if (!layers.some((r) => r.id === state.layer))
      state.layer = (
        layers.find((r) => !r.locked && !r.hidden) || layers[0]
      )?.id;
    const options = three
      ? [
          "Select",
          "Hand",
          "Box",
          "Cylinder",
          "Ramp",
          "Plane",
          "Platform",
          "Region",
          "Marker",
          "Route",
          "Text",
          "Image",
        ]
      : [
          "Select",
          "Hand",
          "Room",
          "Wall",
          "Platform",
          "Ellipse",
          "Region",
          "Marker",
          "Route",
          "Sketch",
          "Text",
          "Image",
        ];
    const quick = ["Select", "Hand", three ? "Box" : "Room", "Route", "Marker"];
    for (const name of quick) {
      const b = btn(name, () => {
        tool = name;
        route = [];
        render();
      });
      b.setAttribute("aria-pressed", tool === name);
      toolbar.append(b);
    }
    const more = options.filter((k) => !quick.includes(k));
    toolbar.append(
      select(
        [["", "More tools"], ...more.map((k) => [k, k])],
        more.includes(tool) ? tool : "",
        (v) => {
          if (v) {
            tool = v;
            route = [];
            render();
          }
        },
        "More drawing tools",
      ),
    );
    if (!three) toolbar.append(btn("Import map", () => importMap(board)));
    if (three)
      add(
        toolbar,
        select(
          ["Orbit", "Top", "Front", "Side"].map((k) => [k, k]),
          projection,
          (v) => {
            projection = v;
            render();
          },
          "Camera view",
        ),
        btn("Rotate", () => {
          projection = "Orbit";
          angle += Math.PI / 8;
          render();
        }),
      );
    if (["Route", "Sketch"].includes(tool))
      toolbar.append(
        btn("Finish path", async () => {
          if (route.length < 2) throw Error("Place at least two points.");
          const pos = route[0],
            points = route.map((p) => p.map((v, i) => v - pos[i]));
          await put(
            shape(
              board,
              tool,
              pos,
              pos.map(() => 12),
              { points },
            ),
          );
          route = [];
          render();
        }),
      );
    add(
      bar,
      select(
        layers.map((l) => [l.id, l.name]),
        state.layer,
        (v) => {
          state.layer = v;
          render();
        },
        "Active layer",
      ),
      btn("Add layer", async () => {
        const v = await form("New layer", [["name", "Layer name"]]);
        if (v) {
          const l = rec("layer", v.name, { parent: board.id });
          state.layer = l.id;
          await put(l);
        }
      }),
      btn("Layer settings", () => properties(get(state.layer))),
    );
    const snapButton = btn("Snap", () => {
      snap = !snap;
      render();
    });
    snapButton.setAttribute("aria-pressed", snap);
    bar.append(snapButton);
  } else {
    for (const cmd of board.kind === "graph"
      ? ["Place profile", "Relationship"]
      : ["Add track", "Place event"])
      toolbar.append(btn(cmd, () => narrativeAction(board, cmd)));
  }
  const objects = items.filter(
    (r) => r.kind === "object" && !get(r.layer)?.hidden,
  );
  const points = objects.flatMap((r) => {
    const [x, y] = coordinates(r.pos);
    return [
      [x - r.size[0] / 2, y - r.size[1] / 2],
      [x + r.size[0] / 2, y + r.size[1] / 2],
    ];
  });
  if (!level)
    for (const r of items) {
      if (r.pos) points.push(r.pos);
      if (r.kind === "entry")
        points.push(
          [
            (r.start - (Number(board.origin) || 0)) *
              (Number(board.spacing) || 30),
            0,
          ],
          [
            (r.end - (Number(board.origin) || 0)) *
              (Number(board.spacing) || 30),
            0,
          ],
        );
      if (r.kind === "track")
        points.push([
          0,
          (items.filter((x) => x.kind === "track").indexOf(r) -
            (items.filter((x) => x.kind === "track").length - 1) / 2) *
            96,
        ]);
    }
  const xs = points.map((p) => p[0]),
    ys = points.map((p) => p[1]),
    loX = Math.min(-160, ...xs),
    hiX = Math.max(160, ...xs),
    loY = Math.min(-115, ...ys),
    hiY = Math.max(115, ...ys);
  const width = (hiX - loX + 60) / zoom,
    height = (hiY - loY + 60) / zoom;
  const box = () =>
    surface.setAttribute(
      "viewBox",
      [
        (hiX + loX - width) / 2 + pan[0],
        (hiY + loY - height) / 2 + pan[1],
        width,
        height,
      ].join(" "),
    );
  box();
  const g = svg("g", {}, surface);
  if (level) {
    for (const r of objects.filter((r) => r.map_underlay)) paint(g, r);
    if (three) {
      surface.geometryReady = draw3d(svg("g", {}, g), objects, board);
      surface.geometryReady.catch(report);
    }
    for (const r of objects.filter(
      (r) =>
        !r.map_underlay &&
        (!three ||
          ["Marker", "Text", "Image", "Route", "Sketch"].includes(r.shape)),
    ))
      paint(g, r);
    if (route.length) {
      svg(
        "polyline",
        {
          points: route.map((p) => coordinates(p).join(",")).join(" "),
          stroke: "var(--accent)",
          fill: "none",
          "stroke-width": 3,
        },
        g,
      );
      for (const p of route) {
        const [cx, cy] = coordinates(p);
        svg("circle", { cx, cy, r: 3, fill: "var(--accent)" }, g);
      }
    }
  } else narrative(g, board, items);
  const zoomBy = (f) => {
    zoom = Math.min(16, Math.max(0.1, zoom * f));
    render();
  };
  add(
    bar,
    btn("Zoom out", () => zoomBy(1 / 1.25)),
    btn("Fit", () => {
      zoom = 1;
      pan = [0, 0];
      render();
    }),
    btn("Zoom in", () => zoomBy(1.25)),
  );
  surface.onwheel = (e) => {
    e.preventDefault();
    zoomBy(e.deltaY < 0 ? 1.15 : 1 / 1.15);
  };
  const pt = (e) =>
    new DOMPoint(e.clientX, e.clientY).matrixTransform(
      surface.getScreenCTM().inverse(),
    );
  let drag = null,
    preview = null;
  surface.onpointerdown = (e) => {
    const p = pt(e);
    drag = {
      p,
      id: e.target.closest("[data-id]")?.dataset.id,
      sx: e.clientX,
      sy: e.clientY,
    };
    surface.setPointerCapture(e.pointerId);
  };
  surface.onpointermove = (e) => {
    if (!drag || !level || ["Select", "Hand", "Route", "Sketch"].includes(tool))
      return;
    const p = pt(e);
    if (!preview)
      preview = svg(
        "rect",
        {
          fill: "none",
          stroke: "var(--accent)",
          "stroke-dasharray": "4 3",
          "pointer-events": "none",
        },
        g,
      );
    for (const [k, v] of Object.entries({
      x: Math.min(p.x, drag.p.x),
      y: Math.min(p.y, drag.p.y),
      width: Math.abs(p.x - drag.p.x),
      height: Math.abs(p.y - drag.p.y),
    }))
      preview.setAttribute(k, v);
  };
  surface.onpointercancel = () => {
    drag = null;
    preview?.remove();
    preview = null;
  };
  surface.onpointerup = async (e) => {
    if (!drag) return;
    preview?.remove();
    preview = null;
    const d = drag;
    drag = null;
    try {
      const p = pt(e),
        moved = Math.hypot(e.clientX - d.sx, e.clientY - d.sy) > 4;
      if (
        tool === "Hand" ||
        (moved && !d.id && (!level || tool === "Select"))
      ) {
        pan = [pan[0] + d.p.x - p.x, pan[1] + d.p.y - p.y];
        box();
        return;
      }
      if (!level || tool === "Select") {
        const r = get(d.id);
        if (!r) return;
        if (moved && r.pos && !locked(r)) {
          const a = world(d.p.x, d.p.y, board),
            b = world(p.x, p.y, board);
          await change(
            (rs) => (rs[r.id].pos = r.pos.map((v, i) => v + b[i] - a[i])),
          );
        }
        state.selected = r.id;
        render();
        return;
      }
      const a = world(d.p.x, d.p.y, board),
        b = world(p.x, p.y, board);
      if (["Route", "Sketch"].includes(tool)) {
        route.push(b);
        render();
        return;
      }
      const size = a.map((v, i) => Math.abs(v - b[i]) || (three ? 30 : 40)),
        pos = moved ? a.map((v, i) => (v + b[i]) / 2) : a;
      const r = shape(board, tool, pos, size);
      if (["Text", "Marker"].includes(tool)) {
        const v = await form("Add " + tool.toLowerCase(), [
          ["name", "Name", tool],
        ]);
        if (!v) return;
        r.name = v.name;
      }
      if (tool === "Image") {
        const image = await imageData();
        if (!image) return;
        r.asset = image.asset.id;
        r.name = image.name;
        r.size[1] = (r.size[0] * image.h) / image.w;
        await change((rs) => {
          rs[image.asset.id] = image.asset;
          rs[r.id] = r;
        });
        state.selected = r.id;
        render();
      } else await put(r);
    } catch (error) {
      report(error);
    }
  };
  const details = el("details");
  details.append(el("summary", "", "Contents (" + items.length + ")"));
  for (const r of items)
    details.append(
      btn(
        r.name,
        () => {
          state.selected = r.id;
          render();
        },
        "entry",
      ),
    );
  parent.append(details);
}
