import { drawBoard, resetView } from "./boards.js";
const $ = (s) => document.querySelector(s);
export const state = {
  doc: null,
  revision: "",
  page: "projects",
  board: null,
  selected: null,
  layer: null,
  undo: [],
  redo: [],
};
const groups = {
  levels: ["level"],
  profiles: ["graph", "character", "faction"],
  history: ["timeline", "event", "era", "lore"],
};
const names = {
  levels: "Levels",
  profiles: "Characters",
  history: "History & lore",
  graph: "Relationship graph",
  entry: "Event placement",
  node: "Profile placement",
};
export const title = (s) =>
  names[s] || s.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());
export const rows = () => Object.values(state.doc.records);
export const get = (id) => state.doc.records[id];
export const children = (id) => rows().filter((r) => r.parent === id);
export const rec = (kind, name, fields = {}) => ({
  id: crypto.randomUUID().replaceAll("-", ""),
  kind,
  name,
  ...fields,
});
export function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text != null) n.textContent = text;
  return n;
}
export function btn(text, fn, cls) {
  const n = el("button", cls, text);
  n.type = "button";
  n.onclick = () => Promise.resolve().then(fn).catch(report);
  return n;
}
export function add(parent, ...nodes) {
  parent.append(...nodes.filter(Boolean));
  return parent;
}
export function pic(src, cls = "plate") {
  const n = el("img", cls);
  n.src = src;
  n.alt = "";
  return n;
}
export function report(e) {
  $("#notice").textContent = e.message || String(e);
  clearTimeout(report.timer);
  report.timer = setTimeout(() => ($("#notice").textContent = ""), 6500);
}
export async function api(op, data = {}) {
  const res = await fetch("/api/" + op, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  const out = await res.json();
  if (!res.ok) throw Error(out.error || "Request failed");
  return out;
}
let busy = false,
  library,
  fieldSets;
export async function change(fn, history = true) {
  if (busy) throw Error("A save is in progress.");
  busy = true;
  const before = state.doc,
    doc = structuredClone(before);
  try {
    fn(doc.records, doc);
    $("#status").textContent = "SavingÃ¢â‚¬Â¦";
    const result = await api("save", {
      doc,
      id: doc.id,
      revision: state.revision,
    });
    if (history) {
      state.undo.push(before);
      if (state.undo.length > 40) state.undo.shift();
      state.redo = [];
    }
    Object.assign(state, result);
    $("#status").textContent = "Saved locally";
    render();
  } finally {
    busy = false;
    if ($("#status").textContent === "SavingÃ¢â‚¬Â¦")
      $("#status").textContent = "Save failed";
  }
}
async function undo(redo = false) {
  const src = redo ? state.redo : state.undo,
    dst = redo ? state.undo : state.redo;
  if (!src.length) return;
  const old = state.doc,
    target = src.at(-1);
  await change((r, d) => (d.records = structuredClone(target.records)), false);
  src.pop();
  dst.push(old);
  render();
}
export function form(heading, spec, submit = "Save") {
  const dialog = $("#modal"),
    fields = dialog.querySelector(".fields"),
    f = dialog.querySelector("form");
  fields.replaceChildren();
  dialog.querySelector("h2").textContent = heading;
  dialog.querySelector(".error").textContent = "";
  const entries = [];
  for (const [key, label, value = "", options = null] of spec) {
    const l = el("label", "", label);
    let input;
    if (Array.isArray(options)) {
      input = el("select");
      for (const opt of options) {
        const [v, t] = Array.isArray(opt) ? opt : [opt, opt];
        input.add(new Option(t, v));
      }
    } else {
      input = el(options === "long" ? "textarea" : "input");
      if (input.tagName === "INPUT")
        input.type =
          options === "password"
            ? "password"
            : options === "number"
              ? "number"
              : "text";
      if (options === "number") input.step = "any";
    }
    input.value = value ?? "";
    input.required = key === "name";
    l.append(input);
    fields.append(l);
    entries.push([key, input]);
  }
  f.querySelector("[type=submit]").textContent = submit;
  return new Promise((resolve) => {
    const close = (value) => {
      dialog.close();
      resolve(value);
    };
    f.onsubmit = (e) => {
      e.preventDefault();
      close(Object.fromEntries(entries.map(([k, i]) => [k, i.value.trim()])));
    };
    dialog.oncancel = (e) => {
      e.preventDefault();
      close(null);
    };
    $("#cancel").onclick = () => close(null);
    dialog.showModal();
  });
}
export async function choose(label, items) {
  if (!items.length) throw Error("No entries available.");
  const v = await form(
    label,
    [["item", label, items[0][0], items]],
    "Continue",
  );
  return v?.item;
}
export async function file(accept) {
  return new Promise((resolve) => {
    const input = $("#upload");
    input.value = "";
    input.accept = accept;
    input.onchange = () => resolve(input.files[0]);
    input.oncancel = () => resolve(null);
    input.click();
  });
}
export function base64(blob) {
  return new Promise((ok, no) => {
    const r = new FileReader();
    r.onload = () => ok(r.result.split(",")[1]);
    r.onerror = no;
    r.readAsDataURL(blob);
  });
}
export function go(page, id = null) {
  state.page = page;
  state.board = id;
  state.selected = id;
  state.layer = null;
  resetView();
  render();
  $("#main").focus({ preventScroll: true });
}
export function openRecord(id) {
  const r = get(id);
  if (!r) return;
  const parent = get(r.parent);
  if (parent && ["level", "timeline", "graph"].includes(parent.kind)) {
    go("record", parent.id);
    state.selected = id;
    render();
  } else go("record", id);
}
function load(result) {
  Object.assign(state, result, { undo: [], redo: [] });
  go("home");
  $("#status").textContent = "Saved locally";
}
export function locked(r) {
  return r?.kind !== "layer" && (r?.locked || get(r?.layer)?.locked);
}
export async function properties(r) {
  if (!r || locked(r)) throw Error("Unlock the layer to edit this record.");
  const spec = [["name", "Name", r.name]];
  for (const k of (fieldSets[r.kind] || "description notes").split(" "))
    spec.push([
      k,
      title(k),
      r[k],
      ["description", "notes", "narrative", "background"].includes(k)
        ? "long"
        : null,
    ]);
  for (const k of [
    "pos",
    "size",
    "rotation",
    "points",
    "colour",
    "grid",
    "units",
    "start",
    "end",
  ]) {
    if (k in r && !spec.some((x) => x[0] === k))
      spec.push([
        k,
        title(k),
        Array.isArray(r[k]) ? JSON.stringify(r[k]) : r[k],
      ]);
  }
  if (r.kind === "layer")
    for (const k of ["locked", "hidden"])
      spec.push([k, title(k), String(!!r[k]), ["false", "true"]]);
  const v = await form("Edit " + title(r.kind), spec);
  if (!v) return;
  for (const k of Object.keys(v)) {
    if (["pos", "size", "rotation", "points"].includes(k)) {
      v[k] = JSON.parse(v[k]);
      if (k === "size" && !v[k].every((n) => n > 0))
        throw Error("Sizes must be positive.");
    } else if (["start", "end", "origin", "spacing", "grid"].includes(k)) {
      v[k] = Number(v[k]);
      if (
        !Number.isFinite(v[k]) ||
        (["spacing", "grid"].includes(k) && v[k] <= 0)
      )
        throw Error("Invalid numeric value.");
    } else if (["locked", "hidden"].includes(k)) v[k] = v[k] === "true";
  }
  await change((rs) => Object.assign(rs[r.id], v));
}
async function newRecord(group) {
  const kinds = groups[group] || Object.values(groups).flat();
  const v = await form(
    "Create page",
    [
      ["kind", "Page type", kinds[0], kinds.map((k) => [k, title(k)])],
      ["name", "Name"],
    ],
    "Create",
  );
  if (!v) return;
  const r = rec(v.kind, v.name);
  let layer;
  if (v.kind === "level") {
    v.dimension = await choose("Level design", [
      ["2D", "2D layout"],
      ["3D", "3D blockout"],
    ]);
    if (!v.dimension) return;
    Object.assign(r, {
      dimension: v.dimension,
      grid: 20,
      units: "game units",
      view: v.dimension === "2D" ? "Top-down" : "Orbit",
    });
    layer = rec("layer", "Layout", { parent: r.id });
  }
  if (v.kind === "timeline")
    Object.assign(r, { unit: "years", origin: 0, spacing: 30 });
  await change((rs) => {
    rs[r.id] = r;
    if (layer) rs[layer.id] = layer;
  });
  openRecord(r.id);
}
async function link(r) {
  if (locked(r)) throw Error("Unlock the layer first.");
  const id = await choose(
    "Link record",
    rows()
      .filter(
        (x) => x.id !== r.id && x.kind !== "asset" && !r.refs?.includes(x.id),
      )
      .map((x) => [x.id, x.name]),
  );
  if (id) await change((rs) => (rs[r.id].refs = [...(r.refs || []), id]));
}
async function remove(r) {
  if (r.kind === "project" || locked(r))
    throw Error("This record cannot be removed.");
  if (!confirm("Remove " + r.name + " and its dependent records?")) return;
  await change((rs) => {
    const gone = new Set([r.id]);
    let size;
    do {
      size = gone.size;
      for (const x of Object.values(rs))
        if (
          [
            "parent",
            "layer",
            "entity",
            "track",
            "source",
            "target",
            "asset",
          ].some((k) => gone.has(x[k]))
        )
          gone.add(x.id);
    } while (size !== gone.size);
    for (const id of gone) delete rs[id];
    for (const x of Object.values(rs))
      if (x.refs) x.refs = x.refs.filter((id) => !gone.has(id));
  });
}
function list(records, parent, search = false) {
  const entries = el("div", "entries"),
    input = el("input");
  input.type = "search";
  input.placeholder = "Find a page";
  input.setAttribute("aria-label", "Find a page");
  function filter() {
    entries.replaceChildren();
    for (const r of records.filter((r) =>
      r.name.toLowerCase().includes(input.value.toLowerCase()),
    )) {
      const b = btn("", () => openRecord(r.id), "entry");
      add(
        b,
        el("strong", "", r.name),
        el("small", "", r.dimension || title(r.kind)),
      );
      entries.append(b);
    }
    if (!entries.children.length)
      entries.append(
        el(
          "p",
          "muted",
          records.length ? "No matching pages." : "No pages yet.",
        ),
      );
  }
  input.oninput = filter;
  if (search) add(parent, add(el("div", "row"), input));
  parent.append(entries);
  filter();
}
function section(name, ...buttons) {
  return add(
    el("div", "section"),
    el("h2", "", name),
    add(el("div", "row"), ...buttons),
  );
}
function home(main) {
  const p = el("div", "page");
  const root = get(state.doc.id);
  add(
    p,
    add(
      el("div", "hero"),
      el("h1", "", root.name),
      el("p", "", root.description || "Project overview"),
    ),
  );
  const cards = el("div", "cards");
  for (const [k, kinds] of Object.entries(groups)) {
    const n = rows().filter((r) => kinds.includes(r.kind)).length;
    cards.append(
      add(
        btn("", () => go(k), "card"),
        pic(k + ".jpg", ""),
        add(
          el("span"),
          el("strong", "", title(k)),
          el("small", "", n + " " + (n === 1 ? "page" : "pages")),
        ),
      ),
    );
  }
  if (document.body.classList.contains("book")) {
    const left = el("section", "leaf title-page"),
      right = el("section", "leaf");
    add(
      left,
      el("small", "", "Project notebook"),
      el("h1", "", root.name),
      pic("history.jpg", "frontispiece"),
      el("p", "muted", root.description || ""),
    );
    add(
      right,
      el("h2", "", "Chapters"),
      cards,
      section(
        "Project pages",
        btn("New page", () => newRecord()),
      ),
    );
    list(
      rows().filter((r) => Object.values(groups).flat().includes(r.kind)),
      right,
      true,
    );
    main.append(add(el("div", "spread front"), left, right));
    return;
  }
  add(
    p,
    cards,
    section(
      "Project pages",
      btn("New page", () => newRecord()),
    ),
  );
  list(
    rows().filter((r) => Object.values(groups).flat().includes(r.kind)),
    p,
    true,
  );
  main.append(p);
}
function chapter(main, key) {
  const wrap = el("div", "spread"),
    left = el("section", "leaf"),
    right = el("aside", "leaf");
  add(
    left,
    el("h1", "", key === "explorer" ? "Project explorer" : title(key)),
    btn("New page", () => newRecord(key), "primary"),
  );
  const kinds = groups[key];
  list(
    rows().filter((r) => (kinds ? kinds.includes(r.kind) : r.kind !== "asset")),
    left,
    true,
  );
  add(
    right,
    pic((kinds ? key : "levels") + ".jpg"),
    el("h2", "", get(state.doc.id).name),
    el("p", "", get(state.doc.id).description || ""),
    btn("Project properties", () => properties(get(state.doc.id))),
  );
  main.append(add(wrap, left, right));
}
function inspect(parent, r) {
  add(
    parent,
    el("small", "", r.category || title(r.kind)),
    el("h2", "", r.name),
  );
  for (const [k, v] of Object.entries(r)) {
    if (
      [
        "name",
        "kind",
        "id",
        "parent",
        "layer",
        "asset",
        "hash",
        "refs",
        "points",
        "rotation",
        "pos",
        "size",
        "colour",
        "entity",
        "track",
        "source",
        "target",
        "dimension",
        "shape",
        "colour",
        "footprint",
        "map_underlay",
        "category",
      ].includes(k) ||
      v === "" ||
      typeof v === "object"
    )
      continue;
    add(
      parent,
      add(
        el("div", "record-field"),
        el("h3", "", title(k)),
        el("p", "", String(v)),
      ),
    );
  }
  if (r.asset && get(r.asset)?.hash && !r.map_underlay)
    add(parent, pic("/blob/" + get(r.asset).hash));
  for (const id of [
    ...new Set(
      [...(r.refs || []), r.entity, r.source, r.target].filter(Boolean),
    ),
  ])
    if (get(id))
      parent.append(btn(get(id).name, () => openRecord(id), "entry"));
  add(
    parent,
    add(
      el("div", "row"),
      btn("Edit properties", () => properties(r), "primary"),
      btn("Link record", () => link(r)),
      r.kind !== "project" && btn("Remove", () => remove(r)),
    ),
  );
}
export function render() {
  const main = $("#main");
  main.replaceChildren();
  const atLibrary = !state.doc;
  document.querySelectorAll("[data-page], nav hr, #share").forEach(n => n.hidden = atLibrary);
  if (atLibrary) {
    document.title = "Projects · Atelier";
    $("#crumb").textContent = "";
    $("#status").textContent = "";
    $("#projects").setAttribute("aria-current", "page");
    return projectList(main);
  }
  $("#projects").removeAttribute("aria-current");
  const r = get(state.board);
  $("#crumb").textContent = get(state.doc.id).name;
  document.title = (r?.name || get(state.doc.id).name) + " Ã‚Â· Atelier";
  const group = Object.keys(groups).find((k) => groups[k].includes(r?.kind));
  document.querySelectorAll("[data-page]").forEach((b) => {
    if (b.dataset.page === (group || state.page))
      b.setAttribute("aria-current", "page");
    else b.removeAttribute("aria-current");
  });
  if (state.page === "record" && !r) {
    state.page = "home";
    state.selected = null;
  }
  if (state.page === "home") return home(main);
  if (state.page === "cloud") return cloudPage(main);
  if (state.page !== "record") return chapter(main, state.page);
  const wrap = el("div", "spread"),
    left = el("section", "leaf"),
    right = el("aside", "leaf");
  main.append(add(wrap, left, right));
  add(
    left,
    el("small", "", r.dimension || title(r.kind)),
    el("h1", "", r.name),
  );
  if (["level", "graph", "timeline"].includes(r.kind)) {
    drawBoard(left, r);
    inspect(right, get(state.selected) || r);
  } else {
    inspect(right, r);
    add(
      left,
      pic((group || "history") + ".jpg"),
      btn("Back to chapter", () => go(group || "home")),
    );
  }
}
async function projects() {
  library = await api("library");
  fieldSets = library.fields;
  Object.assign(state, { doc: null, revision: "", undo: [], redo: [] });
  go("projects");
}

async function createProject() {
  const v = await form("New project", [["name", "Project name"]], "Create");
  if (v) load(await api("create", v));
}

function projectList(main) {
  const page = el("section", "page project-library");
  main.append(page);
  const heading = add(el("div", "section"), el("h1", "", "Projects"),
    btn("New project", createProject, "primary"));
  page.append(heading);
  const active = library.projects.filter(p => !p.archived);
  const archived = library.projects.filter(p => p.archived);
  function entries(items) {
    const list = el("div", "entries");
    for (const p of items) {
      const entry = btn("", async () => load(await api("open", { id: p.id })), "entry");
      add(entry, el("strong", "", p.name), el("span", "", "Open"));
      list.append(entry);
    }
    return list;
  }
  if (active.length) page.append(entries(active));
  else page.append(el("p", "muted", archived.length ? "No active projects." : "Create your first project or explore the Ashwood example."));
  if (archived.length) {
    const details = el("details");
    add(details, el("summary", "", "Archived projects (" + archived.length + ")"), entries(archived));
    page.append(details);
  }
  page.append(add(el("div", "row"),
    btn("Open Ashwood example", async () => load(await api("example")))));
}
function download(href, name) {
  const a = el("a");
  a.href = href;
  a.download = name;
  a.click();
}
async function actions() {
  const commands = {
    "Project overview": () => go("home"),
    "New project": createProject,
    "Open project": projects,
    "Open Ashwood example": async () => load(await api("example")),
    "Project properties": () => properties(get(state.doc.id)),
    "New page": () => newRecord(),
    "Project explorer": () => go("explorer"),
    "Duplicate project": async () =>
      load(await api("duplicate", { id: state.doc.id })),
    "Archive / restore project": () =>
      change((rs) => (rs[state.doc.id].archived = !rs[state.doc.id].archived)),
    "Export project archive": () =>
      download("/export/" + state.doc.id, get(state.doc.id).name + ".atelier"),
    "Export JSON": () => {
      const url = URL.createObjectURL(
        new Blob([JSON.stringify(state.doc, null, 2)], {
          type: "application/json",
        }),
      );
      download(url, "project.json");
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    },
    "Import project archive": async () => {
      const f = await file(".atelier,.zip");
      if (f) load(await api("import", { archive: await base64(f) }));
    },
    "Close local app": async () => {
      if (confirm("Stop this Atelier launcher?")) {
        await api("quit");
        document.body.replaceChildren(
          add(
            el("main", "page"),
            el("h1", "", "Atelier closed"),
            el("p", "", "You can close this tab."),
          ),
        );
      }
    },
    Undo: () => undo(),
    Redo: () => undo(true),
    Collaboration: () => go("cloud"),
  };
  if (document.body.classList.contains("book"))
    commands["Toggle paper texture"] = () => {
      document.body.classList.toggle("flat");
      localStorage.setItem(
        "atelier-flat",
        document.body.classList.contains("flat"),
      );
    };
  const action = await choose(
    "Studio actions",
    (state.doc ? Object.keys(commands) : ["New project", "Open Ashwood example",
      "Import project archive", "Close local app"]).map((k) => [k, k]),
  );
  if (action) await commands[action]();
}
const session = { endpoint: "http://127.0.0.1:8462", token: "", account: "" };
function cloudPage(main) {
  const spread = el("div", "spread");
  const p = el("section", "leaf");
  const aside = el("aside", "leaf");
  add(aside, pic("profiles.jpg"), el("h2", "", get(state.doc.id).name),
      el("p", "muted", "Publish this project to share it, or download a project you have joined."));
  main.append(add(spread, p, aside));
  add(
    p,
    el("h1", "", "Collaboration"),
    el(
      "p",
      "muted",
      session.token
        ? "Signed in as " + session.account
        : "Connect to your Atelier service.",
    ),
  );
  const ops = session.token
    ? ["publish", "download", "sync", "invite", "accept", "revoke", "logout"]
    : ["login", "register", "reset"];
  for (const op of ops)
    p.append(
      btn(title(op), async () => {
        let values = {},
          endpoint = session.endpoint;
        if (["login", "register", "reset"].includes(op)) {
          const spec = [
            ["endpoint", "Service URL", endpoint],
            ["account", "Account", session.account],
            ["password", "Password", "", "password"],
          ];
          if (op === "reset") spec.push(["recovery", "Recovery code"]);
          values = await form(title(op), spec, "Continue");
          if (!values) return;
          endpoint = values.endpoint;
          delete values.endpoint;
        }
        const request = (action, v = {}, extra = {}) =>
          api("cloud", {
            action,
            values: v,
            endpoint,
            token: session.token,
            id: state.doc.id,
            ...extra,
          });
        if (op === "download") {
          const result = await request("list");
          const id = await choose(
            "Shared project",
            result.projects.map((r) => [r.id, r.name]),
          );
          if (!id) return;
          values = { id };
        }
        if (op === "invite" || op === "revoke") {
          const spec = [["account", "Collaborator account"]];
          if (op === "invite")
            spec.push([
              "role",
              "Role",
              "editor",
              ["viewer", "editor", "administrator"],
            ]);
          values = await form(title(op), spec);
          if (!values) return;
          values.id = state.doc.id;
        }
        if (op === "accept") {
          values = await form("Accept invitation", [
            ["code", "Invitation code"],
          ]);
          if (!values) return;
        }
        let out = await request(op, values);
        if (out.conflicts) {
          const choices = {};
          for (const id of out.conflicts) {
            const local = get(id),
              remote = out.remote.records[id];
            const side = await choose("Resolve " + (local || remote).name, [
              ["Local", "Keep local record"],
              ["Remote", "Keep shared record"],
            ]);
            if (!side) return;
            choices[id] = side;
          }
          out = await request(op, {}, { choices });
        }
        if (op === "login")
          Object.assign(session, {
            endpoint,
            token: out.token,
            account: values.account,
          });
        if (op === "logout") session.token = "";
        if (out.doc) load(out);
        else render();
        if (out.recovery || out.code)
          await form(
            "Copy your private code",
            [["code", "Code", out.recovery || out.code]],
            "Done",
          );
        else $("#status").textContent = title(op) + " complete";
      }),
    );
}

function design(value) {
  document.body.classList.toggle("book", value === "book");
  document.body.classList.toggle(
    "flat",
    localStorage.getItem("atelier-flat") === "true",
  );
  $("#appearance").textContent =
    value === "book" ? "Studio design" : "Book design";
  const u = new URL(location.href);
  u.searchParams.set("design", value);
  history.replaceState(null, "", u);
  if (library) render();
}
design(
  new URLSearchParams(location.search).get("design") === "studio"
    ? "studio"
    : "book",
);
$("#appearance").onclick = () =>
  design(document.body.classList.contains("book") ? "studio" : "book");
document
  .querySelectorAll("[data-page]")
  .forEach((b) => (b.onclick = () => go(b.dataset.page)));
$("#brand").onclick = () => projects().catch(report);
$("#share").onclick = () => go("cloud");
$("#projects").onclick = () => projects().catch(report);
$("#actions").onclick = () => actions().catch(report);
document.addEventListener("keydown", (e) => {
  if ($("#modal").open || /INPUT|TEXTAREA|SELECT/.test(e.target.tagName))
    return;
  if ((e.ctrlKey || e.metaKey) && ["z", "y", "k"].includes(e.key)) {
    e.preventDefault();
    (e.key === "k" ? actions() : undo(e.key === "y")).catch(report);
  }
});
try {
  await projects();
} catch (e) {
  report(e);
}
