"use strict";
const $ = s => document.querySelector(s);
const CLASSES = { light: "Light", medium: "Medium", heavy: "Heavy", td: "Tank destroyer", spg: "Artillery" };
const SHELLS = { ap: "AP", apcr: "APCR", aphe: "APHE", heat: "HEAT", he: "HE", hesh: "HESH", flame: "Flame" };
const GUNS = { cannon: "cannon", lmg: "light machine gun", mmg: "machine gun", hmg: "heavy machine gun", flame: "flamethrower", rocket: "rocket launcher" };
const MODULES = { engine: "Engine", ammo: "Ammo rack", fuel: "Fuel tank", "turret-ring": "Turret ring", gun: "Gun", optics: "Optics", "track-l": "Left track", "track-r": "Right track" };

// Every number that can be changed: name, unit, step, whether more is better (1), worse (-1).
const FIELDS = {
  hp: ["Health", "HP", 10, 1], view_range: ["View range", "m", 5, 1], "concealment.still": ["Hiding, standing still", "", .01, 1, "0.3: seen from 70% of the enemy's view range"], "concealment.moving": ["Hiding on the move", "", .01, 1], "concealment.fired": ["Hiding after a shot", "", .01, 1], speed: ["Top speed", "km/h", 1, 1], reverse: ["Reverse speed", "km/h", 1, 1],
  power: ["Engine power", "kW", 5, 1, "Climbing and getting up to speed"], hull_turn: ["Hull turning", "°/s", 1, 1], turret_turn: ["Turret turning", "°/s", 1, 1],
  moving_spread: ["Spread at top speed", "times", .1, -1, "How many times wider the aim is at top speed than standing still, 1 to 6. Turning the hull widens it too"],
  reload: ["Reload", "s", .1, -1, "Whole cycle, the shots of a magazine included"], burst: ["Shots in the magazine", "", 1, 1, "1 is an ordinary gun"], burst_gap: ["Time between shots", "s", .1, -1, "Within one magazine"],
  aim_time: ["Aiming time", "s", .1, -1], dispersion: ["Spread at 100 m", "m", .01, -1, "Smaller is more accurate"], gun_turn: ["Raising and lowering", "°/s", 1, 1], ammo: ["Shells carried", "", 1, 1],
  "pen.0": ["Piercing at 100 m", "mm", 1, 1], "pen.1": ["Piercing at 500 m", "mm", 1, 1], damage: ["Damage", "HP", 1, 1], module_damage: ["Module damage", "HP", 1, 1], velocity: ["Speed", "m/s", 10, 1], radius: ["Blast radius", "m", .1, 1],
};
const WHOLE = /\.(burst|ammo)$/;
const MAY_BE_ZERO = /^(reverse|turret_turn)$|(burst_gap|ammo|gun_turn|module_damage|radius)$/;

let tanks = [], byId = {}, shapes = {}, records = {}, draft = new Map(), past = [], future = [], live = [], jobs = [], closing = null, stale = null, openGuns = new Set(), saved = false;

// ---- small helpers

function h(tag, props, ...kids) {
  const [name, ...classes] = tag.split("."), e = document.createElement(name);
  if (classes.length) e.className = classes.join(" ");
  if (props && (props instanceof Node || typeof props !== "object" || Array.isArray(props))) { kids.unshift(props); props = null; }
  for (const [k, v] of Object.entries(props || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else if (k === "style") Object.assign(e.style, v);
    else if (k in e && !["list", "for", "width", "height"].includes(k)) e[k] = v; else e.setAttribute(k, v);
  }
  e.append(...kids.flat(9).filter(x => x !== null && x !== undefined && x !== false));
  return e;
}
async function api(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : undefined).catch(() => null);
  if (!r) throw new Error("The workbench is not running any more. Start it again and reload this page.");
  const data = await r.json(); if (!r.ok) throw new Error(data.error || "That did not work"); return data;
}
let toastTimer;
function toast(text, act, bad) {
  const t = $("#toast"); t.replaceChildren(h("span", text), act ? h("button", { onclick: () => { t.className = ""; act[1](); } }, act[0]) : "");
  t.className = bad ? "on bad" : "on"; clearTimeout(toastTimer); toastTimer = setTimeout(() => { t.className = ""; }, bad ? 9000 : 6000);
}
const oops = e => toast(e.message, null, true);
const show = (v, d = 2) => typeof v !== "number" ? String(v ?? "–") : String(+v.toFixed(d));
const tidy = (v, step) => { const d = (String(step).split(".")[1] || "").length; return +(Math.round(v / step) * step).toFixed(d); };
const plural = (n, one, many = one + "s") => `${n} ${n === 1 ? one : many}`;
const tierOf = t => get(t.id, "tier");
const ALIKE = t => tanks.filter(o => tierOf(o) === tierOf(t));

function badge(kind) {
  const bars = { light: 1, medium: 2, heavy: 3 }[kind];
  const inner = kind === "td" ? '<path d="M2 4h16l-8 13z"/>' : kind === "spg" ? '<path d="M3 3h14v14H3z"/>' : '<path d="M10 1l9 9-9 9-9-9z"/>';
  const cut = bars > 1 ? (bars === 2 ? '<path class="cut" d="M5 15L15 5"/>' : '<path class="cut" d="M4 12L12 4M8 16l8-8"/>') : "";
  const s = h("span.badge", { title: CLASSES[kind] }); s.innerHTML = `<svg viewBox="0 0 20 20" aria-hidden="true">${inner}${cut}</svg>`; return s;
}
const picture = t => h("img", { src: `/thumb/${t.id}.webp`, alt: "", loading: "lazy", onerror: e => { e.target.style.visibility = "hidden"; } });

// ---- values: what is saved, and what is changed but not saved yet

function base(id, path) {
  const t = byId[id];
  if (path === "name") return t.name;
  if (path === "special") return !!t.special;
  if (path.startsWith("armor.")) { const [, g, i] = path.split("."); return shapes[id].armor[g].tris[i][3]; }
  if (path.startsWith("layer.")) return shapes[id].armor[path.split(".")[1]].layer;
  if (path.startsWith("mounts.")) { const [, i, k] = path.split("."); return t.guns[i][k]; }
  return path.split(".").reduce((o, k) => o?.[k], t.stats);
}
// Once a gun has other shells than before, its whole list is the change.
const LOAD = /^(guns\.\d+\.shells)\.(.+)$/;
const same = (a, b) => a === b || (Array.isArray(a) && JSON.stringify(a) === JSON.stringify(b));
function get(id, path) {
  const k = `${id}|${path}`, m = path.match(LOAD); if (draft.has(k)) return draft.get(k);
  return m && draft.has(`${id}|${m[1]}`) ? m[2].split(".").reduce((o, x) => o?.[x], draft.get(`${id}|${m[1]}`)) : base(id, path);
}
const isChanged = (id, path) => !same(get(id, path), base(id, path));
function set(changes, group) {
  const step = [];
  for (let [id, path, value] of changes) {
    if (same(get(id, path), value)) continue;
    const m = path.match(LOAD);
    if (m && draft.has(`${id}|${m[1]}`)) {
      const list = structuredClone(draft.get(`${id}|${m[1]}`)), way = m[2].split("."), last = way.pop();
      way.reduce((o, x) => o[x], list)[last] = value; path = m[1]; value = list;
    }
    const k = `${id}|${path}`, old = draft.get(k);
    step.push([k, old]); same(value, base(id, path)) ? draft.delete(k) : draft.set(k, value);
  }
  if (!step.length) return;
  // Dragging a slider is one step back, not fifty.
  const last = past[past.length - 1];
  if (group && last && last.group === group && Date.now() - last.at < 900) { const known = new Set(last.step.map(s => s[0])); last.step.push(...step.filter(s => !known.has(s[0]))); last.at = Date.now(); }
  else past.push({ step, group, at: Date.now() });
  future = []; refresh(); noteTanks();
}
function back(from, to) {
  const last = from.pop(); if (!last) return;
  to.push({ step: last.step.map(([k]) => [k, draft.get(k)]), at: 0 });
  for (const [k, old] of last.step.reverse()) old === undefined ? draft.delete(k) : draft.set(k, old);
  refresh(); noteTanks();
}
function refresh() { if (stale?.()) route(); else live.forEach(f => f()); bar(); }
const watch = f => { live.push(f); f(); };

async function save() {
  if (!draft.size) return;
  document.activeElement?.blur();
  const changes = {};
  for (const [k, v] of draft) { const [id, path] = k.split("|"); (changes[id] ||= {})[path] = v; }
  try {
    await flush();
    const out = await api("/api/save", { changes });
    for (const [k, v] of draft) { const [id, path] = k.split("|"); if (path.startsWith("armor.")) { const [, g, i] = path.split("."); shapes[id].armor[g].tris[i][3] = v; } }
    const moved = [...draft.keys()].filter(k => k.includes("|layer.")).map(k => k.split("|")[0]);
    out.tanks.forEach(take); draft.clear(); moved.forEach(id => { delete shapes[id]; }); past = []; future = []; saved = true; if (moved.length) { route(); bar(); } else refresh(); loadRecords();
    toast(`Saved ${plural(out.tanks.length, "tank")}. The game uses it the next time it starts.`, ["Take back", takeBack]);
  } catch (e) { refused(e); }
}
async function takeBack() {
  try { await api("/api/undo", {}); shapes = {}; await load(); route(); toast("The last save is taken back."); } catch (e) { oops(e); }
}
function discard() { if (!draft.size) return; set([...draft.keys()].map(k => { const [id, path] = k.split("|"); return [id, path, base(id, path)]; })); toast("Changes thrown away.", ["Undo", () => back(past, future)]); }

function wording(path) {
  if (path === "name") return "Name"; if (path === "class") return "Class"; if (path === "tier") return "Tier"; if (path === "special") return "Special";
  if (path.startsWith("modules.")) return MODULES[path.slice(8)];
  const s = path.match(/^guns\.(\d+)\.shells\.(\d+)\.(.+)$/), g = path.match(/^guns\.(\d+)\.(.+)$/);
  if (path.startsWith("mounts.")) return `Gun ${+path.split(".")[1] + 1}: ${path.endsWith("kind") ? "type" : "calibre"}`;
  if (/shells$/.test(path)) return `Gun ${+path.split(".")[1] + 1}: shells`;
  if (s) return `Gun ${+s[1] + 1}, shell ${+s[2] + 1}: ${s[3] === "kind" ? "kind" : FIELDS[s[3]][0].toLowerCase()}`;
  if (g) return `Gun ${+g[1] + 1}: ${FIELDS[g[2]][0].toLowerCase()}`;
  return FIELDS[path][0];
}
const brief = v => typeof v === "boolean" ? (v ? "yes" : "no") : Array.isArray(v) ? v.map(s => SHELLS[s.kind]).join(", ") : GUNS[v] || CLASSES[v] || SHELLS[v] || show(v);
let listOpen = false;
function bar() {
  const b = $("#bar"); b.hidden = !draft.size; if (b.hidden) { listOpen = false; return; }
  const per = {}; for (const k of draft.keys()) { const [id, path] = k.split("|"); (per[id] ||= []).push(path); }
  const lines = Object.entries(per).map(([id, paths]) => {
    const isPlate = p => /^(armor|layer)\./.test(p), plates = paths.filter(isPlate), pieces = new Set(plates.map(p => p.slice(6))).size;
    // Another type of gun changes all of its numbers: that is one change.
    const types = paths.filter(p => /^mounts.*kind$/.test(p)).map(p => p.split(".")[1]), of = p => /^(guns|mounts)\./.test(p) && types.includes(p.split(".")[1]) ? p.split(".")[1] : null;
    return h("div.tank", h("a", { href: `#/tank/${id}` }, get(id, "name")),
      paths.filter(p => !isPlate(p) && (of(p) === null || /^mounts.*kind$/.test(p))).map(p => h("div.line", h("span", wording(p)), h("s", brief(base(id, p))), h("b", brief(get(id, p))), h("button.x", { title: "Put this one back", onclick: () => set((of(p) === null ? [p] : paths.filter(q => of(q) === of(p))).map(q => [id, q, base(id, q)])) }, "×"))),
      plates.length ? h("div.line", h("span", "Armour"), h("b", `${plural(pieces, "triangle")} changed`), h("button.x", { title: "Put the armour back", onclick: () => set(plates.map(p => [id, p, base(id, p)])) }, "×")) : null);
  });
  b.replaceChildren(listOpen ? h("div.list", lines) : "", h("div.row",
    h("button.quiet", { onclick: () => { listOpen = !listOpen; bar(); }, "aria-expanded": listOpen }, `${plural(Object.keys(per).length, "tank")} changed ${listOpen ? "▾" : "▴"}`),
    h("button.quiet", { onclick: () => back(past, future), disabled: !past.length, title: "Ctrl+Z" }, "Undo"), h("button.quiet", { onclick: discard }, "Discard"),
    h("button.main", { onclick: save, title: "Ctrl+S" }, "Save")));
}

// ---- figures worked out from the others

const mount = (t, i) => ({ kind: get(t.id, `mounts.${i}.kind`), caliber: get(t.id, `mounts.${i}.caliber`) });
const alike = (t, i, k) => { const a = mount(t, i), b = mount(t, k); return a.kind === b.kind && a.caliber === b.caliber; };
const mains = t => t.guns.map((g, i) => i).filter(i => alike(t, i, 0));
function perMinute(t, i = 0, count = 1) {
  const g = p => get(t.id, `guns.${i}.${p}`), n = g("burst");
  // The reload is the whole cycle, from the first shot of a magazine to the next first one.
  return g("shells.0.damage") * n * 60 / Math.max(g("reload"), (n - 1) * g("burst_gap") + .05) * count;
}
// kW for each tonne: how quickly a tank gets going and climbs.
const perTonne = t => get(t.id, "power") / (t.mass / 1000);
const FIGURES = [
  ["Health", t => get(t.id, "hp"), 1], ["Damage a minute", t => perMinute(t, 0, mains(t).length), 1], ["Damage a shot", t => get(t.id, "guns.0.shells.0.damage"), 1],
  ["Piercing", t => get(t.id, "guns.0.shells.0.pen.0"), 1], ["Top speed", t => get(t.id, "speed"), 1], ["Power / weight, kW/t", perTonne, 1, 1], ["View range", t => get(t.id, "view_range"), 1], ["Hiding, %", t => Math.round(get(t.id, "concealment.still") * 100), 1],
];

// ---- one number: name, slider over the tier's range, box

function numberBox(ids, path, step, more = {}) {
  const [id, first] = ids[0], whole = WHOLE.test(path), zero = MAY_BE_ZERO.test(path);
  const put = (v, group) => { v = whole ? Math.round(v) : +(+v).toFixed(4); if (!Number.isFinite(v) || v < 0 || (v === 0 && !zero)) return false; set(ids.map(([i, p]) => [i, p, v]), group); return true; };
  const input = h("input", { type: "text", inputMode: "decimal", "aria-label": more.label || wording(first), autocomplete: "off" });
  const now = () => get(id, first);
  input.onfocus = () => input.select();
  input.oninput = () => { const v = Number(input.value.replace(",", ".")); input.classList.toggle("wrong", input.value.trim() === "" || !(v >= 0) || (v === 0 && !zero) || (whole && v !== Math.round(v))); if (!input.classList.contains("wrong")) put(v, `${id}${first}`); };
  input.onblur = () => { input.classList.remove("wrong"); input.value = show(now(), 4); };
  input.onkeydown = e => {
    if (e.key === "Enter") input.blur();
    if (e.key === "ArrowUp" || e.key === "ArrowDown") { e.preventDefault(); put(Math.max(0, tidy(now() + (e.key === "ArrowUp" ? 1 : -1) * step * (e.shiftKey ? 10 : 1), step)), `${id}${first}`); input.value = show(now(), 4); }
  };
  watch(() => { if (document.activeElement !== input) input.value = show(now(), 4); input.classList.toggle("changed", isChanged(id, first)); });
  return Object.assign(input, { put, now });
}
function field(t, paths, key, compare = true) {
  const [label, unit, step, better, hint] = FIELDS[key] || [MODULES[key], "HP", 5, 1], path = paths[0];
  const peers = compare ? ALIKE(t).filter(o => o.id !== t.id && typeof base(o.id, path) === "number") : [];
  const all = [...peers.map(o => base(o.id, path)), base(t.id, path)], top = Math.max(...all), bottom = Math.min(...all);
  const low = Math.max(WHOLE.test(path) ? (MAY_BE_ZERO.test(path) ? 0 : 1) : 0, tidy(bottom * .6, step)), high = Math.max(tidy(top * 1.35, step), low + step * 10);
  const box = numberBox(paths.map(p => [t.id, p]), path, step, { label });
  const range = h("input", { type: "range", min: low, max: high, step, tabIndex: -1, "aria-label": label, oninput: () => { const v = Number(range.value); box.put(v === 0 && !MAY_BE_ZERO.test(path) ? step : v, t.id + path); box.value = show(box.now(), 4); } });
  const place = v => `${Math.max(0, Math.min(1, (v - low) / (high - low))) * 100}%`;
  const ticks = h("div.ticks", peers.map(o => { const v = get(o.id, path); return h("i", { style: { left: place(v) }, title: `${get(o.id, "name")}: ${show(v)} ${unit}` }); }));
  const rank = h("span.rank"), note = h("div.note");
  watch(() => {
    const v = box.now(), rule = retyped(t, path) ? undefined : t.edits[path]?.[0], was = base(t.id, path);
    range.value = v; range.style.setProperty("--at", place(v));
    if (peers.length) { const n = 1 + peers.filter(o => (get(o.id, path) - v) * better > 1e-9).length; rank.textContent = n === 1 ? "best" : `${n}. of ${peers.length + 1}`; rank.title = `In tier ${tierOf(t)}`; }
    note.replaceChildren(...(v !== was ? [h("button.link", { onclick: () => set(paths.map(p => [t.id, p, base(t.id, p)])), title: "Back to what is saved" }, `↺ was ${show(was)}`)] : rule !== undefined ? [h("button.link.mine", { onclick: () => set(paths.map(p => [t.id, p, t.edits[p]?.[0] ?? base(t.id, p)])), title: "Your own value. Click for the value of the balance rules" }, `✎ yours, rules say ${show(rule)}`)] : hint ? [hint] : []));
  });
  return h("div.field", h("div.name", label, note), h("div.slide", ticks, range), h("div.value", box, h("span.unit", unit)), rank);
}

// ---- pages

const verdict = t => records[t.id];
const mood = r => !r || r.battles < 20 ? "" : r.verdict.toLowerCase().includes("strong") ? "strong" : r.verdict.toLowerCase().includes("weak") ? "weak" : "";
function chip(t) { const r = verdict(t), m = mood(r); return m ? h(`span.chip.${m}`, { title: `${show(r.impact)} times the usual damage in ${r.battles} battles` }, r.verdict.toLowerCase()) : null; }

function tanksPage(page) {
  const grid = h("div.matrix"); page.append(grid);
  const cards = (list, odd) => h(odd ? "div.cell.odd" : "div.cell", list.map(t =>
    h("a.card", { href: `#/tank/${t.id}` }, picture(t), h("span.title", odd ? badge(get(t.id, "class")) : null, get(t.id, "name")), h("span.tags", chip(t)))));
  grid.append(h("div.corner"), ...Object.entries(CLASSES).map(([k, n]) => h("div.head", badge(k), n)), h("div.head", { title: "Weird and unbelievable tanks. They play only where the match rules allow them, and keep their class and stats. Tick \"Special\" on a tank's page to move it here." }, "Special"));
  for (let tier = 1; tier <= 10; tier++) {
    grid.append(h("div.tier", h("b", tier), h("a", { href: `#/compare/${tier}` }, "compare")));
    const here = tanks.filter(t => tierOf(t) === tier), odd = t => get(t.id, "special");
    for (const kind of Object.keys(CLASSES)) grid.append(cards(here.filter(t => !odd(t) && get(t.id, "class") === kind)));
    grid.append(cards(here.filter(odd), true));
  }
}

const TABS = { stats: "Stats", guns: "Guns", armour: "Armour", balance: "Auto balance", battles: "Battles" };
function tankPage(page, id, tab = "stats") {
  const t = byId[id]; if (!t) return page.append(h("p.empty", "This tank is not there. It may have moved to another tier."));
  const same = ALIKE(t), at = same.indexOf(t);
  const name = h("input.bigname", { value: get(id, "name"), "aria-label": "Name", maxLength: 60, spellcheck: false, oninput: () => name.value.trim() && set([[id, "name", name.value.trim()]], id + "name"), onkeydown: e => e.key === "Enter" && name.blur(), onblur: () => { name.value = get(id, "name"); } });
  watch(() => { if (document.activeElement !== name) name.value = get(id, "name"); });
  const kind = h("select", { "aria-label": "Class", onchange: () => set([[id, "class", kind.value]]) }, Object.entries(CLASSES).map(([k, n]) => h("option", { value: k }, n))), mark = h("span");
  watch(() => { kind.value = get(id, "class"); mark.replaceChildren(badge(kind.value)); });
  const odd = h("input", { type: "checkbox", onchange: () => set([[id, "special", odd.checked]]) });
  watch(() => { odd.checked = get(id, "special"); });
  const level = h("select", { "aria-label": "Tier", onchange: () => { set([[id, "tier", +level.value]]); if (tierOf(t) !== t.tier) toast(`In tier ${tierOf(t)} now, with the stats of before.`, ["Auto balance", () => { location.hash = `#/tank/${id}/balance`; }]); } }, [...Array(10)].map((_, i) => h("option", { value: i + 1 }, `Tier ${i + 1}`)));
  watch(() => { level.value = tierOf(t); });
  const figures = h("div.figures", FIGURES.map(([label, of, better, digits = 0]) => {
    const v = h("b"), r = h("small");
    watch(() => { const mine = of(t), n = 1 + same.filter(o => o !== t && (of(o) - mine) * better > 1e-6).length; v.textContent = mine.toFixed(digits); r.textContent = same.length > 1 ? (n === 1 ? "best in tier" : `${n}. of ${same.length}`) : ""; r.className = n === 1 && same.length > 1 ? "top" : ""; });
    return h("div", h("span", label), v, r);
  }));
  page.append(h("div.lineup", same.map(o => h("a", { href: `#/tank/${o.id}/${tab}`, className: o === t ? "here" : "", title: get(o.id, "name") }, picture(o), h("span", get(o.id, "name"))))),
    h(tab === "armour" ? "section.hero.low" : "section.hero", picture(t), h("div.who", h("div.titles", name, chip(t)), h("div.sub", level, mark, kind, h("label", { title: "Plays only where the match rules allow special tanks. Class and stats stay." }, odd, " Special"), `${show(t.mass / 1000, 1)} t`), figures),
      h("div.do", h("button.main", { onclick: () => play(t) }, "▶ Play it"), h("a.button", { href: `/site/#${t.id}`, target: "_blank" }, "On the website"))),
    h("nav.tabs", Object.entries(TABS).map(([k, n]) => h("a", { href: `#/tank/${id}/${k}`, className: k === tab ? "on" : "" }, n))));
  const body = h("div.body"); page.append(body);
  ({ stats: statsTab, guns: gunsTab, armour: armourTab, battles: battlesTab, balance: balanceTab })[tab]?.(body, t);
  // Another tier has other tanks to compare with.
  const tabStale = stale, tier = tierOf(t); stale = () => tabStale?.() || tierOf(t) !== tier;
  document.onkeyup = e => { if (e.target.closest?.("input,select,textarea") || e.ctrlKey || e.altKey) return; const d = { "[": -1, "]": 1 }[e.key]; if (d) location.hash = `#/tank/${same[(at + d + same.length) % same.length].id}/${tab}`; };
}
// A new shell for a gun, from its first one, by the ratios of tools/balance_tables.json.
const FIRST = { ap: [1, 1, 1, 1], heat: [1, .9, .9, .8], apcr: [1.2, .8, 1.2, .65], aphe: [.85, 1.15, 1, 1], hesh: [0, 1.1, .85, .85] };
// Shells that burst go by the calibre: millimetres pierced and metres of blast for each of it.
const BURSTS = { he: [.3, .03], hesh: [.9, .02] };
function newShell(kind, gun, shells) {
  const from = shells.find(s => ["ap", "heat", "apcr", "aphe"].includes(s.kind)), r = Math.round, mm = gun.caliber, a = from || shells[0];
  const of = from ? FIRST[from.kind] : [1, 1.3, .9, .85], to = FIRST[kind] || [0, 1.3, .9, .85], x = to.map((v, i) => v / of[i]);
  const damage = Math.max(1, r(a.damage * x[1])), out = { kind, pen: [], damage, module_damage: Math.max(1, r(damage * .65)), velocity: r(a.velocity * x[2]), mass: +(a.mass * x[3]).toPrecision(3), radius: 0 };
  if (BURSTS[kind]) { const [pen, blast] = BURSTS[kind]; out.pen = Array(2).fill(Math.max(1, r(mm * pen))); out.radius = +(mm * blast).toFixed(1); }
  // Without a piercing shell to go by, the usual gun of the tier says how much it pierces.
  else { const pens = from ? from.pen.map(p => p * x[0]) : [1, .87].map(v => v * gun.usual * to[0]); out.pen = kind === "heat" ? [r(pens[0]), r(pens[0])] : pens.map(p => r(p)); }
  return out;
}
const MOST = 3;
function setShells(t, group, change) {
  set(group.flatMap(i => {
    const path = `guns.${i}.shells`, count = get(t.id, path).length;
    const now = Array.from({ length: count }, (_, k) => { const s = structuredClone(get(t.id, `${path}.${k}`)); for (const f of ["kind", "pen.0", "pen.1", "damage", "module_damage", "velocity", "radius"]) { const [a, b] = f.split("."), v = get(t.id, `${path}.${k}.${f}`); b ? s[a][b] = v : s[a] = v; } return s; });
    const single = [...draft.keys()].filter(k => k.startsWith(`${t.id}|${path}.`)).map(k => k.split("|")[1]);
    return [...single.map(p => [t.id, p, base(t.id, p)]), [t.id, path, change(now)]];
  }));
}
// What the rules say about a gun is of no use to one of another type.
const retyped = (t, path) => { const i = path.match(/^guns\.(\d+)\./)?.[1]; return i !== undefined && (`mounts.${i}.kind` in t.edits || draft.has(`${t.id}|mounts.${i}.kind`)); };
async function setType(t, group, kind) {
  const drop = [...draft.keys()].map(k => k.split("|")).filter(([id, p]) => id === t.id && /^(guns|mounts)\./.test(p) && group.includes(+p.split(".")[1])).map(([, p]) => [t.id, p, base(t.id, p)]);
  if (group.every(i => base(t.id, `mounts.${i}.kind`) === kind)) return set(drop);
  const changes = await api("/api/gun", { id: t.id, guns: group, kind });
  set([...drop, ...Object.entries(changes).map(([p, v]) => [t.id, p, v])]);
}
// What auto balance can leave alone: name, and which numbers it stands for.
const HELD = {
  hp: ["Health", ["hp"]], reload: ["Reload", ["guns.0.reload"]], damage: ["Damage", ["guns.0.shells.0.damage"]], pen: ["Piercing", ["guns.0.shells.0.pen.0"]],
  shells: ["Kinds of shells", ["guns.0.shells"]], magazine: ["Magazine", ["guns.0.burst", "guns.0.burst_gap"]], ammo: ["Shells carried", ["guns.0.ammo"]],
  aim_time: ["Aiming time", ["guns.0.aim_time"]], dispersion: ["Spread at 100 m", ["guns.0.dispersion"]], gun_turn: ["Raising and lowering", ["guns.0.gun_turn"]], other_guns: ["Other guns", []],
  speed: ["Speed", ["speed", "reverse"]], power: ["Engine power", ["power"]], hull_turn: ["Hull turning", ["hull_turn"]], turret_turn: ["Turret turning", ["turret_turn"]], moving_spread: ["Spread at top speed", ["moving_spread"]],
  view_range: ["View range", ["view_range"]], concealment: ["Hiding", ["concealment.still", "concealment.moving", "concealment.fired"]], modules: ["Health of the modules", []],
};
// What was chosen by hand for a tank, each with the values made by hand it was chosen for,
// and the numbers auto balance itself has set: those do not count as made by hand.
const holds = {}, ruled = {};
function heldNow(t, key) {
  const v = p => get(t.id, p);
  if (key === "shells") return Array.from({ length: v("guns.0.shells").length }, (_, i) => SHELLS[v(`guns.0.shells.${i}.kind`)]).join(", ");
  if (key === "magazine") return v("guns.0.burst") > 1 ? `${v("guns.0.burst")} shots, ${show(v("guns.0.burst_gap"))} s apart` : "single shots";
  if (key === "concealment") return HELD[key][1].map(p => `${Math.round(v(p) * 100)}%`).join(" / ");
  if (key === "other_guns") return [...new Set(t.guns.map((g, i) => i).filter(i => !mains(t).includes(i)).map(i => `${show(mount(t, i).caliber, 0)} mm ${GUNS[mount(t, i).kind]}`))].join(", ");
  const [first, second] = HELD[key][1]; if (!first) return "";
  const unit = FIELDS[first.replace(/^guns\.0\.(shells\.0\.)?/, "")][1]; return `${show(v(first))}${second ? ` / ${show(v(second))}` : ""} ${unit}`;
}
// The values of a stat that were made by hand, as one text; empty if there are none.
function byHand(t, key) {
  const all = [...Object.keys(t.edits), ...[...draft.keys()].filter(k => k.startsWith(`${t.id}|`)).map(k => k.slice(t.id.length + 1))], main = mains(t), auto = ruled[t.id] || {};
  const mine = [...new Set(all)].filter(p => !(p in auto && same(auto[p], get(t.id, p)))).sort();
  const gun = p => { const m = p.match(/^(?:guns|mounts)\.(\d+)\.(.+)$/); return m && [main.includes(+m[1]), m[2]]; };
  return mine.filter(p => {
    const g = gun(p);
    if (!g) return key === "modules" ? p.startsWith("modules.") : key === "concealment" ? p.startsWith("concealment.") : (HELD[key][1] || []).includes(p);
    if (!g[0]) return key === "other_guns";
    return { reload: /^reload$/, magazine: /^burst/, ammo: /^ammo$/, aim_time: /^aim_time$/, dispersion: /^dispersion$/, gun_turn: /^gun_turn$/, damage: /^shells\.\d+\.(module_)?damage$/, pen: /^shells\.\d+\.pen/, shells: /^shells$/ }[key]?.test(g[1]);
  }).map(p => `${p}=${JSON.stringify(get(t.id, p))}`).join();
}
function balanceTab(body, t) {
  const id = t.id, keys = Object.keys(HELD).filter(k => (k !== "other_guns" || mains(t).length < t.guns.length) && (k !== "turret_turn" || t.stats.turret_turn));
  const chosen = holds[id] ||= {}, out = h("p.outcome");
  // A choice holds until the stat is changed by hand again.
  const pick = k => { const hand = byHand(t, k); return chosen[k]?.hand === hand ? chosen[k].how : hand ? "keep" : "balance"; };
  const choose = (k, how) => { chosen[k] = { how, hand: byHand(t, k) }; };
  const state = () => JSON.stringify([...draft].filter(([k]) => k.startsWith(`${id}|`)));
  let told = "";
  watch(() => { if (state() !== told) out.textContent = ""; });
  const all = how => { keys.forEach(k => choose(k, how)); refresh(); };
  const row = k => {
    const now = h("span.now"), line = h("div.hold", h("span", HELD[k][0]), now, h("div.switch", [["balance", "Balance"], ["keep", "Keep"], ["ignore", "Ignore"]].map(([v, n]) => h("label", h("input", { type: "radio", name: `hold-${k}`, value: v, onchange: () => choose(k, v) }), h("span", n)))));
    watch(() => { now.textContent = heldNow(t, k); const how = pick(k); line.querySelectorAll("input").forEach(i => { i.checked = i.value === how; }); });
    return line;
  };
  const go = h("button.main", { onclick: async () => {
    go.disabled = true;
    try {
      const mine = [...draft].filter(([k]) => k.startsWith(`${id}|`)).map(([k, v]) => [k.slice(id.length + 1), v]), of = how => keys.filter(k => pick(k) === how);
      const { changes, worth, goal } = await api("/api/balance", { id, changes: Object.fromEntries(mine), keep: of("keep"), ignore: of("ignore") });
      // A new list of shells takes the place of changes to single ones.
      const lists = Object.keys(changes).filter(p => /shells$/.test(p)), single = mine.map(m => m[0]).filter(p => lists.some(l => p.startsWith(`${l}.`)));
      Object.assign(ruled[id] ||= {}, changes);
      set([...single.map(p => [id, p, base(id, p)]), ...Object.entries(changes).map(([p, v]) => [id, p, v])]);
      told = state();
      const off = Math.round(worth - goal), n = Object.keys(changes).length;
      out.className = Math.abs(off) > 3 ? "outcome off" : "outcome";
      out.textContent = Math.abs(off) > 3 ? `Still too ${off > 0 ? "strong" : "weak"} for tier ${tierOf(t)}, by ${Math.abs(off)} points: the stats left to change are at their limit. Keep fewer, or change what you keep.`
        : n ? `${plural(n, "number")} changed. Look them over, then save.` : "It is balanced already: nothing to change.";
    } catch (e) { oops(e); } finally { go.disabled = false; }
  } }, "Auto balance");
  body.append(h("section", h("p", h("b", "Balance"), ": the rules set it. ", h("b", "Keep"), ": it stays, and the other stats make up for it. ", h("b", "Ignore"), ": it stays, but the others are set as if the rules had balanced it, so it costs nothing. Stats you changed by hand start on Keep. Armour always stays and counts."),
    h("div.filters", go, h("button", { onclick: () => all("balance") }, "Balance all"), out), keys.map(row)));
}
const legend = () => h("p.legend", h("i"), "One mark for every other tank of the tier. Point at it for the name.");
function statsTab(body, t) {
  const f = k => field(t, [k], k);
  body.append(legend(), h("section", h("h2", "Staying alive"), f("hp")), h("section", h("h2", "Seeing and hiding"), ["view_range", "concealment.still", "concealment.moving", "concealment.fired"].map(f)), h("section", h("h2", "Driving"), ["speed", "reverse", "power", "hull_turn", t.stats.turret_turn ? "turret_turn" : null, "moving_spread"].filter(Boolean).map(f)),
    h("details", h("summary", "Health of the modules"), Object.keys(t.stats.modules).map(m => field(t, [`modules.${m}`], m))));
}
function gunsTab(body, t) {
  const seen = new Set(), groups = [];
  t.guns.forEach((g, i) => { if (seen.has(i)) return; const group = t.guns.map((o, k) => k).filter(k => !seen.has(k) && alike(t, i, k) && get(t.id, `guns.${k}.shells`).length === get(t.id, `guns.${i}.shells`).length); group.forEach(k => seen.add(k)); groups.push(group); });
  const types = () => t.guns.map((g, i) => [...Object.values(mount(t, i)), t.edits[`mounts.${i}.kind`]?.[0]]).join(), drawn = types(); stale = () => types() !== drawn;
  body.append(legend());
  groups.forEach((group, n) => {
    const g = mount(t, group[0]), i = group[0], paths = p => group.map(k => `guns.${k}.${p}`), sum = h("span.sum");
    watch(() => { const per = perMinute(t, i, group.length), b = get(t.id, `guns.${i}.burst`), d = get(t.id, `guns.${i}.shells.0.damage`); sum.textContent = `${Math.round(per)} damage a minute` + (b > 1 ? `, ${Math.round(b * d)} in a full magazine` : ""); });
    const columns = ["pen.0", "pen.1", "damage", "module_damage", "velocity", "radius"];
    const rows = h("tbody"), table = h("div.scroll", h("table.shells", h("thead", h("tr", h("th", "Shell"), columns.map(c => h("th", FIELDS[c][0], FIELDS[c][1] ? h("small", FIELDS[c][1]) : null)), group.includes(0) || g.kind === "cannon" ? h("th") : null)), rows));
    // A second cannon loads the kind the main gun loads, if it has it. Machine guns have one.
    const main = group.includes(0), choice = main || g.kind === "cannon", row = k => {
      const kind = h("select", { "aria-label": "Kind of shell", onchange: () => set(paths(`shells.${k}.kind`).map(p => [t.id, p, kind.value])) }, Object.entries(SHELLS).map(([v, w]) => h("option", { value: v }, w)));
      watch(() => { kind.value = get(t.id, `guns.${i}.shells.${k}.kind`); });
      return h("tr", h("td", kind, k === 0 ? h("small", "loaded first") : null), columns.map(c => h("td", numberBox(paths(`shells.${k}.${c}`).map(p => [t.id, p]), `guns.0.shells.0.${c}`, FIELDS[c][2], { label: FIELDS[c][0] }))),
        choice ? h("td", h("button.x", { title: "Remove this shell", "aria-label": `Remove shell ${k + 1}`, disabled: get(t.id, `guns.${i}.shells`).length < 2, onclick: () => setShells(t, group, l => l.filter((_, n) => n !== k)) }, "×")) : null);
    };
    const add = h("div.add"); let drawn = -1, own = [];
    const draw = () => {
      const count = get(t.id, `guns.${i}.shells`).length;
      if (count !== drawn) {
        // The boxes of rows that are gone need no more news.
        live = live.filter(f => !own.includes(f)); const from = live.length;
        rows.replaceChildren(...Array.from({ length: count }, (_, k) => row(k))); own = live.slice(from); drawn = count;
      }
      if (!choice) return;
      const rule = retyped(t, `guns.${i}.shells`) ? undefined : t.edits[`guns.${i}.shells`]?.[0];
      const has = Array.from({ length: count }, (_, k) => get(t.id, `guns.${i}.shells.${k}.kind`)), pens = ALIKE(t).map(o => base(o.id, "guns.0.shells.0")).filter(s => s.kind === "ap").map(s => s.pen[0]).sort((a, b) => a - b);
      add.replaceChildren(...(count >= MOST ? [h("small", main ? "Three shells are the most, on the keys 1 to 3." : "Three shells are the most.")] : ["Add", ...["ap", "apcr", "aphe", "heat", "he", "hesh"].filter(k => !has.includes(k)).map(k => h("button", { onclick: () => setShells(t, group, l => [...l, newShell(k, { caliber: g.caliber, usual: pens[pens.length >> 1] || g.caliber * 2 }, l)]) }, `+ ${SHELLS[k]}`))]),
        ...(rule && !same(rule, get(t.id, `guns.${i}.shells`)) ? [h("button.link.mine", { onclick: () => setShells(t, group, () => structuredClone(rule)) }, `✎ yours, rules say ${brief(rule)}`)] : []));
    };
    watch(draw);
    const type = h("select", { "aria-label": "Type of gun", onchange: () => { openGuns.add(i); setType(t, group, type.value).catch(oops); } }, Object.entries(GUNS).map(([k, v]) => h("option", { value: k, selected: k === g.kind }, v[0].toUpperCase() + v.slice(1))));
    const mine = t.edits[`mounts.${i}.kind`]?.[0];
    const inner = [h("label.type", "Type", type, mine && mine !== g.kind ? h("button.link.mine", { onclick: () => setType(t, group, mine).catch(oops) }, `✎ yours, was ${GUNS[mine]}`) : h("small", "Calibre, shells and firing change with it. The model stays.")), table, choice ? add : null, choice && !main ? h("p.hint", "In battle it loads the same kind of shell as the main gun if it has that kind, otherwise its first.") : null, ["reload", "burst", "burst_gap", "aim_time", "dispersion", "gun_turn", "ammo"].map(k => field(t, paths(k), k, n === 0))];
    const title = [`${group.length > 1 ? group.length + " × " : ""}${show(g.caliber, 0)} mm ${GUNS[g.kind]}${group.length > 1 && g.kind !== "rocket" ? "s" : ""}`, sum];
    body.append(n === 0 ? h("section", h("h2", title), inner) : h("details", { open: openGuns.has(i), ontoggle: e => e.target.open ? openGuns.add(i) : openGuns.delete(i) }, h("summary", title), inner));
  });
}

async function armourTab(body, t) {
  const alive = () => body.isConnected;
  if (!shapes[t.id]) { body.append(h("p.empty", "Loading the plates…")); try { shapes[t.id] = (await api(`/api/tank/${t.id}`)).shape; } catch (e) { return oops(e); } if (!alive()) return; body.replaceChildren(); }
  const shape = shapes[t.id], canvas = h("canvas", { tabIndex: 0, "aria-label": "The tank's armour in 3D" }), tip = h("div.tip", { hidden: true }), side = h("aside.side"), key = h("div.key");
  const guns = tanks.filter(o => Math.abs(tierOf(o) - tierOf(t)) <= 1 && o.stats.guns[0].shells[0].kind === "ap").sort((a, b) => tierOf(a) - tierOf(b) || a.name.localeCompare(b.name));
  const usual = [...guns.filter(o => tierOf(o) === tierOf(t))].sort((a, b) => get(a.id, "guns.0.shells.0.pen.0") - get(b.id, "guns.0.shells.0.pen.0")), median = usual[usual.length >> 1] || guns[0] || t;
  const gunOf = o => ({ pen: get(o.id, "guns.0.shells.0.pen.0"), caliber: mount(o, 0).caliber, name: get(o.id, "name") });
  let gun = gunOf(median), view = "thick", picked = [], editor;
  const opt = (name, value, label, on, hint) => h("label", { title: hint }, h("input", { type: "radio", name, checked: on, onchange: () => editor.set(name, value) }), h("span", label));
  const views = h("div.switch", ["corner", "front", "side", "back", "top"].map(v => h("button", { onclick: () => editor.look(v) }, v[0].toUpperCase() + v.slice(1))));
  const enemy = h("select", { "aria-label": "Gun to test against", hidden: true, onchange: () => { gun = gunOf(byId[enemy.value]); editor.set("gun", gun); legend2(); } }, guns.map(o => h("option", { value: o.id, selected: o === median }, `${get(o.id, "name")} (tier ${tierOf(o)}), ${get(o.id, "guns.0.shells.0.pen.0")} mm`)));
  const colour = h("div.switch", [["thick", "Thickness"], ["layer", "Base or spaced"], ["gun", "Against a gun"]].map(([v, n]) => h("label", h("input", { type: "radio", name: "view", checked: v === view, onchange: () => { view = v; enemy.hidden = v !== "gun"; editor.set("view", v); legend2(); } }), h("span", n))));
  body.classList.add("wide");
  body.append(h("div.armour", h("div.stage", canvas, h("div.over", colour, enemy, views), key, tip), side));

  function legend2() {
    if (view === "gun") return key.replaceChildren(h("span.bar.red", "pierced from here"), h("span.bar.blue", "holds or bounces"), h("span.bar.grey", "no base armour behind, does no harm"));
    if (view === "layer") return key.replaceChildren(h("span.bar.base", "Base: a shell through it hurts the tank"), h("span.bar.spaced", "Spaced: only slows the shell"));
    key.replaceChildren(...editor.thicknesses().filter((x, i, a) => a.length <= 14 || x.area > .15 || picked.length === 0 && i % Math.ceil(a.length / 14) === 0).slice(0, 18).map(x => { const c = editor.ramp(x.mm); return h("button", { style: { background: `rgb(${c.map(v => Math.round(v * 255))})`, color: c[1] > .55 ? "#1c211b" : "#fff" }, title: `Pick every plate of ${show(x.mm)} mm`, onclick: () => editor.choose(x.ids) }, show(x.mm, 0)); }));
  }
  const cells = () => editor.cells(picked), path = ([g, i]) => `armor.${g}.${i}`;
  const input = h("input", { type: "text", inputMode: "decimal", "aria-label": "Thickness in mm" });
  const put = (f, group) => set(cells().map(c => [t.id, path(c), Math.max(1, Math.min(2000, +f(get(t.id, path(c))).toFixed(1)))]), group);
  input.onfocus = () => input.select();
  input.oninput = () => { const v = Number(input.value.replace(",", ".")); if (v > 0 && input.value.trim()) put(() => v, "plates" + picked.join()); };
  input.onkeydown = e => { if (e.key === "Enter") input.blur(); if (e.key === "ArrowUp" || e.key === "ArrowDown") { e.preventDefault(); const d = (e.key === "ArrowUp" ? 1 : -1) * (e.shiftKey ? 10 : 1); put(v => v + d, "step" + picked.join()); state(); } };
  input.onblur = () => state();
  function where() {
    const parts = new Set(picked.map(id => { const p = editor.list[id], [n, k] = shape.armor[p.g].node.split("-"); return n === "hull" ? "Hull" : n === "turret" ? (t.guns.length && shape.turrets.length > 1 ? `Turret ${+k + 1}` : "Turret") : "Gun mantlet"; }));
    const faces = new Set(picked.map(id => { const n = editor.list[id].n, a = [Math.abs(n.x), Math.abs(n.y), Math.abs(n.z)]; return a[2] >= .42 && a[2] >= a[0] ? (n.z < 0 ? "front" : "rear") : a[1] > a[0] ? (n.y > 0 ? "top" : "bottom") : "side"; }));
    return [...parts].join(", ") + (faces.size === 1 ? `, ${[...faces][0]}` : "");
  }
  const size = h("input", { type: "text", inputMode: "decimal", value: "100", "aria-label": "Size in percent", style: { width: "74px" } });
  async function resize() {
    const f = Number(size.value.replace(",", ".")) / 100; if (f === 1) return toast("100% is the size it has now.");
    if (draft.size) return toast("Save or discard your changes first.");
    try { take(await api(`/api/tank/${t.id}/scale`, { factor: f })); delete shapes[t.id]; route(); toast(`${t.name} has ${show(f * 100)}% of its old size.`, ["Take back", takeBack]); } catch (e) { oops(e); }
  }
  const kinds = ["main", "spaced"].map(v => h("input", { type: "radio", name: "layer", onchange: () => set(cells().map(([g, i]) => [t.id, `layer.${g}.${i}`, v])) }));
  const kindOf = c => get(t.id, `layer.${c[0]}.${c[1]}`), room = h("p.small");
  const kind = h("div", h("h3", "Type"), h("div.switch", kinds.map((x, i) => h("label", x, h("span", ["Base", "Spaced"][i])))), room);
  const cm = m => m < 1 ? `${Math.round(m * 100)} cm` : `${show(m, 1)} m`;
  function space() {
    const biggest = picked.reduce((a, b) => editor.list[a].area > editor.list[b].area ? a : b), b = editor.behind(biggest);
    return b.wall ? `Behind ${picked.length > 1 ? "the largest" : "it"}: ${cm(b.wall.gap)} to the next wall, ${show(b.wall.mm, 0)} mm of base armour.` : b.room !== null ? `Behind ${picked.length > 1 ? "the largest" : "it"}: the inside, ${cm(b.room)} to the far side.` : "Behind it: no base armour.";
  }
  const info = h("div.picked");
  function state() {
    if (!editor) return;
    if (!picked.length) return info.replaceChildren(h("h2", "Pick a plate"), h("p", "Click a plate on the tank to change how thick it is. Shift+click adds another one."), h("p", "Or click a thickness below the tank to pick every plate that has it."));
    const all = cells().map(path), mm = all.map(p => get(t.id, p)), low = Math.min(...mm), high = Math.max(...mm), was = all.map(p => base(t.id, p)), changed = all.some(p => draft.has(`${t.id}|${p}`));
    if (document.activeElement !== input) input.value = low === high ? show(low, 1) : `${show(low, 0)}–${show(high, 0)}`;
    const own = all.map(p => { const [, g, i] = p.split("."), grp = shape.armor[g], e = t.edits[`armor/${grp.node}`]?.[Armour.plateKey(grp, grp.tris[i])]; return e ? [t.id, p, e[0]] : null; }).filter(Boolean);
    if (!info.contains(input)) info.replaceChildren(h("h2"), h("p.small"), h("div.thick", input, h("span", "mm")), h("div.steps", [-10, -5, -1, 1, 5, 10].map(d => h("button", { onclick: () => put(v => v + d, "step" + picked.join()) }, d > 0 ? `+${d}` : `−${-d}`))), h("div.after"), kind);
    const types = new Set(cells().map(kindOf)); kinds.forEach((x, i) => { x.checked = types.size === 1 && types.has(["main", "spaced"][i]); });
    room.textContent = types.size > 1 ? `Some are base, some spaced. ${space()}` : space();
    info.children[0].textContent = where();
    info.children[1].textContent = `${plural(picked.length, "plate")}`;
    info.children[4].replaceChildren(changed ? h("button.link", { onclick: () => set(all.map(p => [t.id, p, base(t.id, p)])) }, `↺ was ${show(Math.min(...was), 0)}${Math.min(...was) !== Math.max(...was) ? "–" + show(Math.max(...was), 0) : ""} mm`) : own.length ? h("button.link.mine", { onclick: () => set(own) }, "✎ yours, back to the blueprint") : "");
  }
  side.append(info, h("h3", "A click picks"), h("div.radios", opt("reach", "plate", "One flat plate", true), opt("reach", "round", "A rounded surface", false, "Goes on over gentle bends"), opt("reach", "part", "The whole part", false, "Hull, turret or mantlet")),
    h("label.check", h("input", { type: "checkbox", checked: true, onchange: e => editor.set("mirror", e.target.checked) }), "The same on the other side"),
    h("h3", "Show"), ...shape.armor.map((g, i) => { const [n, k] = g.node.split("-"); return h("label.check", h("input", { type: "checkbox", checked: true, onchange: e => { editor.set("hide", { group: i, on: !e.target.checked }); legend2(); } }), (n === "hull" ? "Hull" : n === "turret" ? `Turret${shape.turrets.length > 1 ? " " + (+k + 1) : ""}` : `Gun ${+k + 1}`) + (g.layer === "spaced" ? ", spaced" : "")); }),
    h("label.check", h("input", { type: "checkbox", onchange: e => editor.set("modules", e.target.checked) }), "Modules inside"),
    h("h3", "Size of the whole tank"), h("div.row", size, "%", h("button", { onclick: resize }, "Resize")), h("p.small", "Model, plates and calibre grow or shrink together. The stats stay as they are."));
  try {
    editor = Armour.mount(canvas, {
      shape, gun, thick: (g, i) => get(t.id, `armor.${g}.${i}`), layer: (g, i) => get(t.id, `layer.${g}.${i}`),
      picked: ids => { picked = ids; if (document.activeElement === input) input.blur(); state(); },
      told: x => {
        tip.hidden = !x; if (!x) return;
        const r = canvas.getBoundingClientRect(); tip.style.left = `${Math.min(r.width - 190, x.x - r.left + 16)}px`; tip.style.top = `${Math.max(4, x.y - r.top - 14)}px`;
        tip.replaceChildren(h("b", `${show(x.thick, 1)} mm ${x.base ? "base" : "spaced"}`), h("span", x.sum === null ? `Hit at ${x.angle}°: shells bounce` : !x.harm ? `No base armour behind it: does no harm` : `Hit at ${x.angle}°: worth ${Math.round(x.sum)} mm${x.layers > 1 ? ` in ${x.layers} layers` : ""}`), view === "gun" && (x.harm || x.sum === null) ? h("span", { className: x.sum !== null && x.sum < gun.pen ? "red" : "blue" }, x.sum !== null && x.sum < gun.pen ? `${gun.name} gets through` : `Stops ${gun.name}`) : "");
      },
    });
  } catch (e) { return body.replaceChildren(h("p.empty", `The 3D view did not start: ${e.message}`)); }
  closing = () => editor.close();
  state(); legend2(); live.push(() => { editor.paint(); state(); legend2(); });
}

const percent = v => v === null || v === undefined ? "–" : `${Math.round(v * 100)}%`;
function battlesTab(body, t) {
  const box = h("div"); body.append(arena(tierOf(t), t), box);
  const draw = async () => {
    const list = await api(`/api/history/${t.id}`).catch(e => { oops(e); return []; });
    if (!list.length) return box.replaceChildren(h("p.empty", "No battles with this tank yet. Let the bots fight some."));
    const versions = [...new Set(list.map(r => r.version))];
    box.replaceChildren(h("h2", "How it did"), h("p", "The line starts again whenever the tank's stats change, so you can see what a change did. 1.00 is the usual damage for the tier."),
      h("div.scroll", h("table.plain", h("thead", h("tr", ["Stats", "Driver", "Battles", "Damage", "", "Wins", "Hits", "Pierced", "Kills"].map(x => h("th", x)))), h("tbody", list.slice(0, 16).map(r => h("tr", { className: r.version === versions[0] ? "" : "old" },
        h("td", r.version === versions[0] ? "Newest" : `Until ${new Date(r.when * 1000).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })}`), h("td", r.driver === "bot" ? "Bots" : "You"), h("td.n", r.battles),
        h("td.n", h("b", show(r.impact)), r.impact_off ? h("small", ` ±${show(r.impact_off)}`) : ""), h("td.meter", meter(r.impact)), h("td.n", percent(r.win)), h("td.n", percent(r.hit)), h("td.n", percent(r.pierce)), h("td.n", show(r.kills, 1))))))));
  };
  draw(); finished = () => { if (box.isConnected) draw(); };
}
function meter(v) { const x = Math.max(0, Math.min(2, v || 0)) * 50; return h("div.bar1", h("i", { style: { left: `${Math.min(50, x)}%`, width: `${Math.abs(x - 50)}%` }, className: x > 57.5 ? "strong" : x < 42.5 ? "weak" : "" })); }

function arena(tier, t) {
  // So many on each of the four maps. The last choice is remembered.
  const often = +localStorage.getItem("battles") || 10;
  const count = h("select", { "aria-label": "Number of battles", onchange: () => localStorage.setItem("battles", count.value) }, [3, 10, 20, 50, 100, 250].map(v => h("option", { value: v, selected: v === often }, `${v * 4} battles`)));
  const level = h("select", { "aria-label": "How good the bots are" }, [["easy", "easy bots"], ["normal", "normal bots"], ["hard", "hard bots"]].map(([v, n]) => h("option", { value: v, selected: v === "normal" }, n)));
  const tiers = t ? null : h("select", { "aria-label": "Tier" }, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map(n => h("option", { value: n }, n ? `tier ${n}` : "all tiers")));
  return h("section.fight", h("div", h("h2", t ? "Let bots fight it out" : "Let bots fight"), h("p", t ? `Battles of tier ${tier}, with tanks drawn at random. The table below grows when they are done.` : "Every battle adds to the table below.")),
    count, tiers, level, h("button.main", { onclick: () => { if (draft.size) toast("Bots fight with what is saved. Save first to try your changes."); run("arena", { count: +count.value, tier: tiers ? +tiers.value : tier, skill: level.value, mixed: true }); } }, "Fight"));
}
let finished = () => {};

// Whether results from before the last archiving count, too.
const withOld = on => { if (on !== undefined) localStorage.setItem("archive", on ? "1" : "0"); return localStorage.getItem("archive") !== "0"; };
const COLUMNS = [["hp", "hp", 10], ["speed", "speed", 1], ["reload", "guns.0.reload", .1], ["damage", "guns.0.shells.0.damage", 1], ["pen.0", "guns.0.shells.0.pen.0", 1], ["aim_time", "guns.0.aim_time", .1], ["dispersion", "guns.0.dispersion", .01], ["moving_spread", "moving_spread", .1], ["hull_turn", "hull_turn", 1], ["view_range", "view_range", 5]];
const picks = { tier: 1, kind: "all", sort: "damage a minute", down: true };
function comparePage(page, tier) {
  if (tier) picks.tier = +tier;
  const wrap = h("div");
  const list = () => tanks.filter(t => (picks.tier === 0 || tierOf(t) === picks.tier) && (picks.kind === "all" || get(t.id, "class") === picks.kind));
  const stat = h("select", { "aria-label": "Stat to change" }, COLUMNS.map(([k, p]) => h("option", { value: p }, FIELDS[k][0])));
  const all = f => { const [, p, step] = COLUMNS.find(c => c[1] === stat.value), l = list(); set(l.flatMap(t => (p.startsWith("guns.0.") ? mains(t).map(i => p.replace("guns.0.", `guns.${i}.`)) : [p]).map(q => [t.id, q, Math.max(step, tidy(get(t.id, q) * f, step))]))); };
  const many = h("div.many", "Change", stat, "of all shown", [-10, -5, 5, 10].map(d => h("button", { onclick: () => all(1 + d / 100) }, d > 0 ? `+${d}%` : `−${-d}%`)));
  const choose = (name, options) => h("div.switch", options.map(([v, n]) => h("label", h("input", { type: "radio", name, checked: picks[name] === v, onchange: () => { picks[name] = v; if (name === "tier") return void (location.hash = `#/compare/${v}`); table(); } }), h("span", n))));
  page.append(h("div.filters", choose("tier", [...Array(10)].map((_, i) => [i + 1, i + 1]).concat([[0, "All"]])), choose("kind", [["all", "All classes"], ...Object.entries(CLASSES)])), h("p.tint", "Blue is better than the average of the tanks shown, orange is worse. Click a number to change it."), wrap, many);
  const first = live.length;
  function table() {
    live.length = first;
    const l = list(), value = { name: t => get(t.id, "name"), "damage a minute": t => perMinute(t, 0, mains(t).length), "power for weight": perTonne, battles: t => records[t.id]?.impact ?? -1, ...Object.fromEntries(COLUMNS.map(([k, p]) => [k, t => get(t.id, p)])) };
    const of = value[picks.sort] || value.name; l.sort((a, b) => (typeof of(a) === "string" ? of(a).localeCompare(of(b)) : of(a) - of(b)) * (picks.down ? -1 : 1));
    const head = (k, n, unit) => h("th", { "aria-sort": picks.sort === k ? (picks.down ? "descending" : "ascending") : "none" }, h("button", { onclick: () => { picks.down = picks.sort === k ? !picks.down : k !== "name"; picks.sort = k; table(); } }, n, unit ? h("small", unit) : null));
    const tint = (cell, of, better) => watch(() => { const mean = l.reduce((s, t) => s + of(t), 0) / l.length, x = Math.max(-1, Math.min(1, (of(cell.tank) / mean - 1) * better * 2.2)); cell.style.background = Math.abs(x) < .08 ? "" : x > 0 ? `rgba(94,160,214,${x * .5})` : `rgba(226,128,62,${-x * .5})`; });
    wrap.replaceChildren(l.length ? h("div.scroll", h("table.sheet", h("thead", h("tr", head("name", "Tank"), head("damage a minute", "Damage a minute"), COLUMNS.map(([k]) => head(k, FIELDS[k][0], FIELDS[k][1])), head("power for weight", "Power / weight", "kW/t"), head("battles", "In battle"))), h("tbody", l.map(t => {
      const dpm = Object.assign(h("td.n"), { tank: t }); watch(() => { dpm.textContent = Math.round(value["damage a minute"](t)); }); tint(dpm, value["damage a minute"], 1);
      const pull = Object.assign(h("td.n"), { tank: t }); watch(() => { pull.textContent = perTonne(t).toFixed(1); }); tint(pull, perTonne, 1);
      return h("tr", h("td.who", h("a", { href: `#/tank/${t.id}` }, picture(t), badge(get(t.id, "class")), get(t.id, "name"), picks.tier === 0 ? h("small", ` tier ${tierOf(t)}`) : "")), dpm,
        COLUMNS.map(([k, p, step]) => { const targets = p.startsWith("guns.0.") ? mains(t).map(i => [t.id, p.replace("guns.0.", `guns.${i}.`)]) : [[t.id, p]], c = Object.assign(h("td", numberBox(targets, p, step)), { tank: t }); tint(c, value[k], FIELDS[k][3]); return c; }),
        pull, h("td.n", records[t.id] ? [show(records[t.id].impact), " ", chip(t)] : "–"));
    })))) : h("p.empty", "No tank of this class in this tier."));
  }
  table();
}

function battlesPage(page) {
  const who = h("select", { "aria-label": "Driver", onchange: () => draw() }, [["all", "Everyone"], ["player", "Only you"], ["bot", "Only bots"]].map(([v, n]) => h("option", { value: v }, n))), old = h("input", { type: "checkbox", checked: withOld(), onchange: () => { withOld(old.checked); loadRecords(); draw(); } }), box = h("div");
  page.append(arena(0), h("div.filters", h("h2", "Results"), who, h("label.check", old, "With the archive"), h("a.button", { href: "/api/records.csv?include_archive=1" }, "Save as a table"), h("button", { onclick: putAway, title: "Puts all results so far away, to start afresh. Nothing is deleted." }, "Archive records")), h("p.tint", "Damage compared with the usual for the tier: the bar goes right for more, left for less. Only battles with the tank's newest stats count."), box);
  async function putAway() {
    try { const done = await api("/api/archive", {}); withOld(false); old.checked = false; await loadRecords(); draw(); toast(`${plural(done.battles, "battle")} archived. Tick "With the archive" to see them again.`); } catch (e) { oops(e); }
  }
  async function draw() {
    const data = await api(`/api/records?driver=${who.value}&include_archive=${old.checked ? 1 : 0}`).catch(e => { oops(e); return { rows: [] }; });
    const rows = data.rows.filter(r => byId[r.id]);
    if (!rows.length) return box.replaceChildren(h("p.empty", old.checked ? "No battles yet." : "No battles since the last archiving."));
    const tiers = [...new Set(rows.map(r => byId[r.id].tier))].sort((a, b) => a - b);
    box.replaceChildren(h("div.tiers", tiers.map(n => h("section", h("h3", `Tier ${n}`), h("table.plain", h("thead", h("tr", ["Tank", "", "Damage", "Wins", "Battles"].map(x => h("th", x)))), h("tbody", rows.filter(r => byId[r.id].tier === n).sort((a, b) => b.impact - a.impact).map(r => h("tr", { className: r.battles < 20 ? "old" : "", title: r.battles < 20 ? "Too few battles to say much" : "" }, h("td", h("a", { href: `#/tank/${r.id}/battles` }, r.tank)), h("td.meter", meter(r.impact)), h("td.n", show(r.impact)), h("td.n", percent(r.win)), h("td.n", r.battles)))))))));
  }
  draw(); finished = () => { if (box.isConnected) draw(); };
}

// ---- the tech tree: drag tanks between lines, link them, save

let tree = null, treeWas = null, treePast = [], treeBack = null, treeNation = null;
/** A line in words: its nation and its place among that nation's lines. */
const column = (l, t = tree) => { const all = (t.lines.includes(l) ? t : treeWas).lines.filter(k => k.nation === l.nation); return `${l.nation}, column ${all.indexOf(l) + 1}`; };
/** What differs from the saved tree, in words. */
function treeChanges() {
  if (!tree || !treeWas) return [];
  const spot = t => new Map(t.lines.flatMap(l => l.tanks.map(i => [i, l]))), was = spot(treeWas), now = spot(tree), out = [];
  const old = treeWas.lines, name = i => byId[i] ? get(i, "name") : i, called = l => l ? column(l) : "apart", key = l => l.join(">");
  const same = l => l && old.find(o => o.key === l.key);
  for (const l of tree.lines) { const o = same(l); if (!o) out.push(`New: ${column(l)}`); else if (o.nation !== l.nation) out.push(`${column(o, treeWas)} \u2192 ${l.nation}`); }
  for (const o of old) if (!tree.lines.some(l => l.key === o.key)) out.push(`${column(o, treeWas)} removed`);
  const order = (x, y) => x.filter(l => y.some(m => m.key === l.key)).map(l => l.key).join();
  if (order(tree.lines, old) !== order(old, tree.lines)) out.push("Lines in another order");
  for (const i of new Set([...was.keys(), ...now.keys()])) if (was.get(i)?.key !== now.get(i)?.key) out.push(`${name(i)}: ${called(was.get(i))} \u2192 ${called(now.get(i))}`);
  const before = new Set(treeWas.links.map(key)), after = new Set(tree.links.map(key));
  for (const l of tree.links) if (!before.has(key(l))) out.push(`Link ${name(l[0])} \u2013 ${name(l[1])} added`);
  for (const l of treeWas.links) if (!after.has(key(l))) out.push(`Link ${name(l[0])} \u2013 ${name(l[1])} cut`);
  return out;
}
const noteTree = () => keepSafe("tree", () => ({ words: treeChanges(), data: { lines: tree.lines, links: tree.links } }));
const treeOpen = () => treeChanges().length > 0;
/** Lines get a key, so that a renamed or moved one is still known. */
function treeLoaded(data) { data.lines.forEach((l, n) => { l.key = n + 1; }); tree = data; treeWas = structuredClone(data); treePast = []; }
async function treePage(page) {
  if (!treeOpen()) {
    try { treeLoaded(await api("/api/tree")); } catch (e) { oops(e); return; }
    if (!page.classList.contains("tree") || page.childElementCount) return;
    if (treeWanted) { treePast.push(structuredClone(tree)); bringTree(treeWanted); treeWanted = null; }
  }
  let linking = false, first = null, cells = {}, hold = null;
  /** All nations in the order of the lines; the numbers of the lines on show, those of a nation together. */
  const nations = () => [...new Set(tree.lines.map(l => l.nation))], ofNation = k => tree.lines.flatMap((l, n) => l.nation === k ? [n] : []);
  const onShow = () => treeNation === null ? nations().flatMap(ofNation) : ofNation(treeNation);
  const tabs = h("div.nations"), board = h("div.treeboard"), note = h("p.small"), list = h("details.treechanges"), oneBack = () => { if (treePast.length) { tree = treePast.pop(); first = null; draw(); noteTree(); } };
  const keep = h("button.main", { onclick: async () => {
    try { await flush(); treeLoaded(await api("/api/tree", { tree })); draw(); toast("The tech tree is saved. The game shows it the next time it starts.", ["Take back", async () => { try { await api("/api/undo", {}); tree = null; route(); } catch (e) { oops(e); } }]); } catch (e) { refused(e); }
  } }, "Save the tree");
  const drop = h("button.quiet", { onclick: () => step(() => { tree = structuredClone(treeWas); }) }, "Throw changes away"), undo = h("button", { title: "Ctrl+Z", onclick: oneBack }, "Undo");
  const links = h("button", { onclick: () => { linking = !linking; first = null; draw(); } });
  page.append(h("div.treebar", note, links, h("button", { onclick: () => { step(() => { const nation = treeNation ?? nations().pop() ?? "Other nations"; tree.lines.splice((ofNation(nation).pop() ?? tree.lines.length - 1) + 1, 0, { nation, tanks: [], key: Math.max(0, ...tree.lines.map(l => l.key), ...treeWas.lines.map(l => l.key)) + 1 }); }); board.scrollLeft = 1e5; } }, "Add a line"), undo, drop, keep), list, tabs, board);

  const step = change => { const old = structuredClone(tree), was = JSON.stringify(tree); change(); if (JSON.stringify(tree) !== was) { treePast.push(old); noteTree(); } draw(); };
  const tier = id => tierOf(byId[id]), at = (n, t) => tree.lines[n].tanks.find(i => byId[i] && tier(i) === t);
  /** The line a tank is seen in; -1 is apart. */
  const where = id => tree.lines.findIndex((l, n) => at(n, tier(id)) === id);
  const linked = (a, b) => tree.links.some(l => l[0] === a && l[1] === b), join = (a, b) => { if (a && b && !linked(a, b)) tree.links.push([a, b]); }, cut = (a, b) => { tree.links = tree.links.filter(l => !(l[0] === a && l[1] === b)); };
  const beside = (n, t) => { const seen = tree.lines[n].tanks.filter(i => byId[i] && at(n, tier(i)) === i).sort((a, b) => tier(a) - tier(b)); return [seen.filter(i => tier(i) < t).pop(), seen.find(i => tier(i) > t)]; };
  function put(id, n) {
    const t = tier(id), from = where(id), there = n < 0 ? null : at(n, t);
    if (from === n) return;
    if (from < 0) { tree.lines.forEach(l => { l.tanks = l.tanks.filter(i => i !== id); }); tree.links = tree.links.filter(l => !l.includes(id)); }
    if (there) {
      // They change places, and each takes over the other's links.
      const other = i => i === id ? there : i === there ? id : i;
      tree.lines[n].tanks = tree.lines[n].tanks.map(i => i === there ? id : i);
      if (from >= 0) tree.lines[from].tanks = tree.lines[from].tanks.map(i => i === id ? there : i);
      tree.links = tree.links.map(l => l.map(other));
      return;
    }
    if (from >= 0) {
      const [up, down] = beside(from, t), through = linked(up, id) && linked(id, down);
      tree.lines[from].tanks = tree.lines[from].tanks.filter(i => i !== id);
      tree.links = tree.links.filter(l => !l.includes(id));
      if (through) join(up, down);
    }
    if (n >= 0) {
      const [up, down] = beside(n, t);
      cut(up, down); join(up, id); join(id, down);
      tree.lines[n].tanks.push(id); tree.lines[n].tanks.sort((a, b) => (byId[a] ? tier(a) : 0) - (byId[b] ? tier(b) : 0));
    }
  }
  function link(id) {
    if (!first || first === id) { first = first ? null : id; return draw(); }
    const [a, b] = [first, id].sort((x, y) => tier(x) - tier(y));
    if (tier(a) === tier(b)) return toast("A link leads to a higher tier.", null, true);
    first = null; step(() => linked(a, b) ? cut(a, b) : join(a, b));
  }

  // Dragging: only the column counts, as the row is always the tank's tier.
  function grab(e, id) {
    if (e.button || linking || hold) return;
    e.preventDefault(); document.activeElement?.blur?.();
    const card = e.currentTarget, box = card.getBoundingClientRect(), start = [e.clientX, e.clientY], stop = new AbortController();
    let row = cells[tier(id)], last = start, ghost = null, goal = null, frame = 0;
    const mark = () => { row = cells[tier(id)]; document.getElementById(`tree-${id}`)?.classList.add("gone"); for (const n in row) row[n].classList.add("can"); };
    const look = () => {
      const [x, y] = last, tab = document.elementFromPoint(x, y)?.closest?.(".nations button");
      if (tab && !tab.classList.contains("on")) { tab.click(); mark(); }
      const seen = board.getBoundingClientRect();
      goal = y < seen.top - 20 || x < seen.left || x > seen.right ? null : Object.keys(row).find(n => { const r = row[n].getBoundingClientRect(); return x >= r.left - 4 && x < r.right + 4; }) ?? null;
      for (const n in row) row[n].classList.toggle("aim", n === goal);
      const n = goal === null ? null : +goal, there = n === null || n < 0 ? null : at(n, tier(id)), me = get(id, "name");
      note.textContent = n === null || n === where(id) ? `${me} stays where it is.` : n < 0 ? `${me} goes apart.` : there ? `${me} and ${get(there, "name")} change places.` : `${me} goes into ${column(tree.lines[n])}.`;
    };
    const slide = () => { const r = board.getBoundingClientRect(), [x] = last, by = x < r.left + 50 ? -14 : x > r.right - 50 ? 14 : 0; if (by) board.scrollLeft += by; look(); frame = requestAnimationFrame(slide); };
    const end = drops => { stop.abort(); cancelAnimationFrame(frame); hold = null; ghost?.remove(); if (!ghost) return; if (drops && goal !== null) step(() => put(id, +goal)); else draw(); };
    hold = () => end(false);
    const on = (what, f) => addEventListener(what, f, { signal: stop.signal, capture: true });
    on("pointermove", m => {
      last = [m.clientX, m.clientY];
      if (!ghost) {
        if (Math.hypot(last[0] - start[0], last[1] - start[1]) < 6) return;
        ghost = card.cloneNode(true); ghost.removeAttribute("id"); ghost.classList.add("ghost"); Object.assign(ghost.style, { width: box.width + "px", height: box.height + "px" });
        document.body.append(ghost); mark(); slide();
      }
      ghost.style.left = box.left + last[0] - start[0] + "px"; ghost.style.top = box.top + last[1] - start[1] + "px";
    });
    on("pointerup", u => { last = [u.clientX, u.clientY]; if (ghost) look(); end(true); }); on("pointercancel", () => end(false)); on("blur", () => end(false));
    on("keydown", k => { if (k.key === "Escape") { k.preventDefault(); k.stopPropagation(); end(false); } });
  }
  const card = (t, inside) => { const pic = picture(t); pic.draggable = false; pic.loading = "eager"; return h("div.card" + (first === t.id ? ".from" : ""), { id: `tree-${t.id}`, onpointerdown: e => grab(e, t.id), onclick: () => { if (linking && inside) link(t.id); } }, pic, h("span.title", get(t.id, "name"))); };
  const swap = (n, by) => { const mine = ofNation(tree.lines[n].nation), m = mine[mine.indexOf(n) + by]; if (m !== undefined) step(() => { [tree.lines[n], tree.lines[m]] = [tree.lines[m], tree.lines[n]]; }); };
  function draw() {
    if (treeNation !== null && !nations().includes(treeNation)) treeNation = null;
    tabs.replaceChildren(...[null, ...nations()].map(k => h("button" + (k === treeNation ? ".on" : ""), { onclick: () => { treeNation = k; first = null; board.scrollLeft = 0; draw(); } }, k ?? "All nations")));
    const shown = onShow(), x = board.scrollLeft, grid = h("div.treegrid" + (linking ? ".linking" : ""), { style: { gridTemplateColumns: `40px repeat(${shown.length}, 96px) 210px` } });
    grid.append(h("div"), ...shown.map(n => [tree.lines[n], n]).map(([l, n]) => h("div.linehead",
      h("select", { "aria-label": "Nation of the line", title: "The nation of this line", onchange: e => { const v = e.target.value === "new" ? prompt("Name of the new nation")?.trim().slice(0, 40) : nations()[e.target.value]; if (v) step(() => { l.nation = v; }); else draw(); } },
        nations().map((k, i) => h("option", { value: i, selected: k === l.nation }, k)), h("option", { value: "new" }, "New nation\u2026")),
      h("span", h("button.x", { title: "Move the line left", onclick: () => swap(n, -1) }, "\u2039"), h("button.x", { title: "Move the line right", onclick: () => swap(n, 1) }, "\u203a"), h("button.x", { title: "Remove the line; its tanks stand apart", onclick: () => step(() => { tree.links = tree.links.filter(k => !k.some(i => l.tanks.includes(i))); tree.lines.splice(n, 1); }) }, "\u00d7")))), h("div.linehead", h("b", "Apart and special")));
    const seen = new Set(), placed = new Set(tanks.map(k => k.id).filter(i => where(i) >= 0)); cells = {};
    for (let t = 1; t <= 10; t++) {
      const row = cells[t] = {};
      grid.append(h("div.tier", h("b", t)));
      shown.forEach(n => { const id = at(n, t); if (id) seen.add(id); grid.append(row[n] = h("div.slot", id ? card(byId[id], true) : null)); });
      grid.append(row[-1] = h("div.slot.apart", tanks.filter(k => tierOf(k) === t && !placed.has(k.id)).map(k => card(k, false))));
    }
    board.replaceChildren(grid); board.scrollLeft = x;
    const lines = document.createElementNS("http://www.w3.org/2000/svg", "svg"), from = grid.getBoundingClientRect(); lines.setAttribute("width", from.width); lines.setAttribute("height", from.height);
    // As in tree.rs: a line crosses over right below the first tank, or right above the
    // other if a tank stands in the way there. Lines that would meet lie beside each other.
    const col = id => shown.indexOf(where(id)), free = (c, x, y) => ![...seen].some(i => col(i) === c && tier(i) > x && tier(i) < y);
    const ways = tree.links.filter(([a, b]) => seen.has(a) && seen.has(b) && tier(a) < tier(b)).map(([a, b]) => {
      const late = !free(col(b), tier(a), tier(b)) && free(col(a), tier(a), tier(b));
      return { a, b, below: late ? tier(b) - 1 : tier(a), whose: late ? b : a, left: Math.min(col(a), col(b)), right: Math.max(col(a), col(b)) };
    });
    const groups = [];
    for (const w of ways) if (w.left !== w.right) { const g = groups.find(k => k.below === w.below && k.whose === w.whose); if (g) { g.left = Math.min(g.left, w.left); g.right = Math.max(g.right, w.right); } else groups.push({ ...w }); }
    groups.sort((x, y) => x.below - y.below || x.left - y.left);
    groups.forEach((g, k) => { const taken = groups.slice(0, k).filter(o => o.below === g.below && o.right >= g.left).map(o => o.lane); g.lane = 0; while (taken.includes(g.lane)) g.lane++; });
    lines.innerHTML = ways.map(({ a, b, below, whose }) => {
      const p = document.getElementById(`tree-${a}`).getBoundingClientRect(), q = document.getElementById(`tree-${b}`).getBoundingClientRect(), slot = cells[below][shown[0]].getBoundingClientRect();
      const lane = groups.find(g => g.below === below && g.whose === whose)?.lane ?? 0;
      const x1 = p.left + p.width / 2 - from.left, x2 = q.left + q.width / 2 - from.left, y1 = p.bottom - from.top, y2 = q.top - from.top, mid = slot.bottom - from.top + 2 + 4 * lane;
      return `<path d="M${x1} ${y1}V${mid}H${x2}V${y2}"/>`;
    }).join("");
    grid.prepend(lines);
    const changes = treeChanges(); keep.disabled = !changes.length; drop.hidden = !changes.length; undo.disabled = !treePast.length;
    links.textContent = linking ? "Stop linking" : "Link tanks"; links.classList.toggle("on", linking);
    list.classList.toggle("none", !changes.length); list.replaceChildren(h("summary", changes.length ? `${plural(changes.length, "change")} not saved yet: show` : "Everything is saved"), h("ul", changes.map(c => h("li", c))));
    note.textContent = !linking ? "Drag a tank to another line. It always stays in the row of its tier. If a tank stands there, the two change places." : first ? `Now click the tank that ${get(first, "name")} shall be linked with. If they are linked already, the link is cut.` : "Click two tanks to link them, or to cut their link.";
  }
  draw(); stale = () => true; treeBack = oneBack;
  closing = () => { hold?.(); treeBack = null; };
}

async function mapsPage(page) {
  const maps = await api("/api/maps").catch(e => { oops(e); return []; });
  page.append(h("div.maps", maps.map(m => {
    const name = h("input.bigname", { value: m.name, "aria-label": "Name" }), about = h("textarea", { value: m.about, rows: 3, "aria-label": "Description" }), go = h("button.main", { hidden: true, onclick: async () => { try { const d = await api(`/api/map/${m.id}`); await api(`/api/map/${m.id}`, { map: { ...d.map, name: name.value.trim() || m.name, about: about.value } }); go.hidden = true; toast(`${name.value} is saved.`); } catch (e) { oops(e); } } }, "Save");
    name.oninput = about.oninput = () => { go.hidden = false; };
    return h("section", h("img", { src: `/site/img/map-${m.id}.jpg`, alt: "" }), h("div", name, about, h("p.small", `${m.across} m across, ${plural(m.routes.length, "way")}: ${m.routes.join(", ")}`), h("div.row", go, h("button", { onclick: () => run("map-check", { map: m.id }) }, "Check this map"))));
  })), h("p.foot", "Hills, houses and roads come from the map generator in tools/maps and cannot be drawn here."));
}

// ---- the log: every change, saved or not, can be brought back

const LOG = "log", pending = {};
let treeWanted = null;
/** Kept in the browser, too: the program may be an old one, or not run at all. */
function keepHere(entry) {
  let all = []; try { all = JSON.parse(localStorage.getItem(LOG)) || []; } catch { /* Begin anew. */ }
  all.unshift(entry); all = all.slice(0, 60);
  while (all.length) try { localStorage.setItem(LOG, JSON.stringify(all)); return; } catch { all = all.slice(0, all.length >> 1); }
}
const here = () => { try { return JSON.parse(localStorage.getItem(LOG)) || []; } catch { return []; } };
async function note(about, make) {
  const { words, data } = make();
  keepHere({ at: new Date().toISOString(), what: "not saved yet", about, words, data });
  await fetch("/api/log", { method: "POST", keepalive: true, headers: { "Content-Type": "application/json" }, body: JSON.stringify({ about, words, data }) }).catch(() => null);
}
/** Notes a change a moment later, so that a slider does not fill the log. */
function keepSafe(about, make) {
  clearTimeout(pending[about]?.timer);
  pending[about] = { make, timer: setTimeout(() => { delete pending[about]; note(about, make); }, 700) };
}
const flush = () => Promise.all(Object.entries(pending).map(([about, p]) => { clearTimeout(p.timer); delete pending[about]; return note(about, p.make); }));
addEventListener("pagehide", flush);
const noteTanks = () => keepSafe("tanks", () => {
  const changes = {}, words = [];
  for (const [k, v] of draft) { const [id, path] = k.split("|"); (changes[id] ||= {})[path] = v; words.push(/^(armor|layer)\./.test(path) ? `${get(id, "name")}: armour` : `${get(id, "name")}: ${wording(path)} ${brief(base(id, path))} \u2192 ${brief(v)}`); }
  return { words: [...new Set(words)], data: changes };
});
const refused = e => { toast(`NOT SAVED: ${e.message.replace(/\.?$/, ".")} Your changes are kept in the log.`, ["Open the log", () => { location.hash = "#/log"; }], true); outdated(); };
/** A page and a program of different ages do not understand each other: say so before work is lost. */
let pageOf = null;
async function outdated() {
  const r = await fetch("/api/health").catch(() => null), state = r?.ok ? await r.json() : null, box = $("#old");
  if (state?.page !== undefined) pageOf ??= state.page;
  const text = !state ? "The workbench is not running any more, and nothing can be saved. Start it again." : !state.fresh ? "The workbench was changed since it was started, and saving may fail. Stop it, start it again and reload this page." : state.page !== pageOf ? "This page is older than the workbench. Reload it." : "";
  box.hidden = !text; box.textContent = text && `${text} Your changes are kept in the log.`;
}
setInterval(outdated, 15000); addEventListener("focus", outdated);
function bringTree(data) {
  const was = treeWas.lines, lines = data.lines.map(l => ({ nation: l.nation || "Other nations", tanks: l.tanks.filter(i => byId[i]) })), used = new Set();
  // The line of the saved tree that holds most of the same tanks is the same line.
  for (const l of lines) { const best = was.filter(o => !used.has(o.key)).map(o => [o.tanks.filter(i => l.tanks.includes(i)).length + (o.nation === l.nation ? .5 : 0), o.key]).sort((a, b) => b[0] - a[0])[0]; if (best && best[0] >= 1) { l.key = best[1]; used.add(l.key); } }
  let next = Math.max(0, ...was.map(l => l.key)); for (const l of lines) l.key ??= was.find(o => !used.has(o.key) && o.nation === l.nation && !o.tanks.length && used.add(o.key))?.key ?? ++next;
  tree = { lines, links: data.links.filter(l => l.every(i => byId[i])) };
}
async function bring(entry) {
  if (entry.about === "tree") {
    if (!tree) { treeWanted = entry.data; } else { treePast.push(structuredClone(tree)); bringTree(entry.data); noteTree(); }
    location.hash = "#/tree"; toast("Brought back, but not saved yet. Look at it, then press \u201cSave the tree\u201d.");
  } else {
    const all = Object.entries(entry.data).filter(([id]) => byId[id]);
    for (const [id, paths] of all) if (Object.keys(paths).some(p => /^(armor|layer)\./.test(p)) && !shapes[id]) shapes[id] = (await api(`/api/tank/${id}`)).shape;
    set(all.flatMap(([id, paths]) => Object.entries(paths).map(([p, v]) => [id, p, v]))); toast("Brought back, but not saved yet. The bar below lists the changes.");
  }
}
async function logPage(page) {
  await flush();
  const there = await api("/api/log").catch(() => []), told = new Set(there.map(e => JSON.stringify(e.data)));
  if (!page.classList.contains("log") || page.childElementCount) return;
  const all = [...there, ...here().filter(e => !told.has(JSON.stringify(e.data)))].sort((a, b) => new Date(b.at) - new Date(a.at)).slice(0, 200);
  const NAMES = { tree: "Tech tree", tanks: "Tanks", "take back": "Last save taken back", size: "Size of a tank", map: "Map", document: "Rules or texts" };
  page.append(h("p", "Every change, saved or not. \u201cBring back\u201d puts it on the page again, and nothing is written until you save."),
    all.length ? h("div.entries", all.map(e => h("section" + (e.what.startsWith("refused") ? ".bad" : ""), h("div", h("b", NAMES[e.about] || e.about), h("span", new Date(e.at).toLocaleString()), h("span.how", e.what === "not saved yet" && e.about === "tanks" && !e.words?.length ? "no open changes left" : e.what),
      ["tree", "tanks"].includes(e.about) && e.data && (e.about === "tree" || Object.keys(e.data).length) ? h("button", { onclick: () => bring(e).catch(oops) }, "Bring back") : null),
      e.words?.length ? h("details", h("summary", plural(e.words.length, "change")), h("ul", e.words.map(w => h("li", w)))) : null))) : h("p", "Nothing yet."));
}

function toolsPage(page) {
  const tool = (title, text, id, params = {}, sure) => h("div.tool", h("div", h("b", title), h("p", text)), h("button", { onclick: () => { if (!sure || confirm(sure)) run(id, { ...params, confirm: true }); } }, "Run"));
  const open = (title, text, name) => h("div.tool", h("div", h("b", title), h("p", text)), h("button", { onclick: () => api("/api/open", { name }).then(() => toast("It opens in your text editor.")).catch(oops) }, "Open"));
  const which = h("select", { "aria-label": "Tank" }, tanks.map(t => h("option", { value: t.id }, `${tierOf(t)}: ${t.name}`)));
  page.append(h("div.toolbox",
    h("section", h("h2", "Check"), tool("Balance", "Lets all tanks duel on paper and names those that beat most of their tier.", "balance-check"), tool("Tanks", "Looks for holes and mistakes in models and armour.", "asset-check"), tool("Maps", "Looks at ways, spawns and fairness.", "map-check"), tool("Game tests", "Runs all tests of the game. This takes a few minutes the first time.", "cargo-test")),
    h("section", h("h2", "Make anew"), tool("Tank stats", "Works out every tank by the balance rules. Your own values stay.", "balance-doc", {}, "Work out the stats of all tanks again? Your own values stay."), tool("Website", "Puts the newest stats on the website.", "website-build"),
      h("div.tool", h("div", h("b", "One tank from Sprocket"), h("p", "Fetches it from its blueprint again. Your armour and name stay."), which), h("button", { onclick: () => { if (confirm(`Fetch ${byId[which.value].name} from Sprocket again?`)) run("export", { filter: which.value, confirm: true }); } }, "Run"))),
    h("section", h("h2", "Files"), open("Balance rules", "The numbers behind every tier and class.", "balance_tables"), open("Website texts", "What the website says about each tank.", "about"), h("div.tool", h("div", h("b", "Tank guidelines"), h("p", "Why the rules are as they are.")), h("a.button", { href: "/docs/tank-guidelines.md", target: "_blank" }, "Read")))));
}

// ---- things that take a while

async function run(tool, params) { try { const j = await api("/api/jobs", { tool, params }); jobs.unshift({ ...j, open: false }); drawJobs(); poll(); } catch (e) { oops(e); } }
const play = t => { if (draft.size) toast("The game starts with what is saved, not with your open changes."); run("play", t ? { tank: t.id } : {}); };
$("#start").onclick = () => play();
let polling = null;
function poll() {
  clearTimeout(polling);
  polling = setTimeout(async () => {
    for (const j of jobs) if (["running", "stopping"].includes(j.status)) {
      const n = await api(`/api/jobs/${j.id}`).catch(() => null); if (!n) continue;
      const was = j.status; Object.assign(j, n);
      if (was !== j.status && !["running", "stopping"].includes(j.status)) { j.ended = Date.now() / 1000; if (j.tool === "arena") { await loadRecords(); finished(); toast(j.status === "finished" ? "The battles are fought." : "The battles were broken off."); } if (["balance-doc", "export"].includes(j.tool) && (j.status === "finished" || j.tool === "balance-doc")) { shapes = {}; await load(); if (!draft.size) route(); } }
    }
    drawJobs(); if (jobs.some(j => ["running", "stopping"].includes(j.status))) poll();
  }, 900);
}
function drawJobs() {
  const box = $("#jobs"), tail = box.querySelector("pre"), down = !tail || tail.scrollHeight - tail.scrollTop - tail.clientHeight < 30, at = tail?.scrollTop;
  box.replaceChildren(...jobs.slice(0, 4).map(j => {
    const busy = ["running", "stopping"].includes(j.status), secs = Math.round((j.ended || Date.now() / 1000) - j.started), told = { running: j.expected ? `${j.done} of ${j.expected} battles` : `${secs} s`, stopping: "stopping", finished: "done", failed: j.tool.startsWith("balance") ? "done, some tanks stand out" : "went wrong", stopped: "stopped" }[j.status];
    return h(`div.job.${j.status}`, h("div.row", busy ? h("i.spin") : h("i.dot"), h("b", j.name), h("span", told), h("button.quiet", { onclick: () => { j.open = !j.open; drawJobs(); } }, j.open ? "Hide text" : "Text"), busy ? h("button.quiet", { onclick: () => api(`/api/jobs/${j.id}/stop`, { stop: true }).catch(oops) }, "Stop") : h("button.x", { title: "Close", onclick: () => { jobs = jobs.filter(o => o !== j); drawJobs(); } }, "×")),
      j.expected && busy ? h("div.progress", h("i", { style: { width: `${100 * j.done / j.expected}%` } })) : null, j.open ? h("pre", j.output || "Nothing yet") : null);
  }));
  const pre = box.querySelector("pre"); if (pre) pre.scrollTop = down ? pre.scrollHeight : at;
}

// ---- start

const take = t => { const i = tanks.findIndex(o => o.id === t.id); if (i < 0) tanks.push(t); else Object.assign(tanks[i], t); byId[t.id] = tanks.find(o => o.id === t.id); };
async function load() { const list = await api("/api/all"); tanks = []; byId = {}; list.forEach(take); }
async function loadRecords() { try { records = Object.fromEntries((await api(`/api/records?driver=all&include_archive=${withOld() ? 1 : 0}`)).rows.map(r => [r.id, r])); } catch { records = {}; } }
// Tank files change outside of this page too: look again on coming back to it.
let looking = false;
async function lookAgain() {
  if (looking || document.hidden) return;
  looking = true;
  try {
    const list = await api("/api/all"), now = new Set(list.map(t => t.id)), there = tanks.length === list.length && tanks.every(t => now.has(t.id));
    const other = list.filter(t => JSON.stringify(byId[t.id]) !== JSON.stringify(t));
    if (!there) { tanks = []; byId = {}; list.forEach(take); } else other.forEach(take);
    if (!draft.size) other.forEach(t => { delete shapes[t.id]; });
    if (!there || other.length) { if (draft.size || document.activeElement?.matches("input,textarea,select")) refresh(); else { route(); bar(); } }
  } catch { /* The next request that matters says so. */ } finally { looking = false; }
}
addEventListener("focus", lookAgain);
document.addEventListener("visibilitychange", lookAgain);
let shown = "";
function route() {
  const [name = "tanks", a, b] = location.hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent), page = $("#page"), key = [name, a].join();
  closing?.(); closing = null; stale = null; live = []; finished = () => {}; document.onkeyup = null;
  const y = key === shown ? scrollY : 0; shown = key; page.replaceChildren(); page.className = name || "tanks";
  document.querySelectorAll("#top nav a").forEach(x => x.classList.toggle("on", x.hash === `#/${name || "tanks"}` || (name === "tank" && x.hash === "#/tanks")));
  document.title = name === "tank" && byId[a] ? `${byId[a].name} · Workbench` : "Tanks Workbench";
  ({ tank: () => tankPage(page, a, b || undefined), compare: () => comparePage(page, a), battles: () => battlesPage(page), maps: () => mapsPage(page), tree: () => treePage(page), tools: () => toolsPage(page), log: () => logPage(page) }[name] || (() => tanksPage(page)))();
  scrollTo(0, y);
}
const find = $("#find"), found = $("#found");
function search() {
  const q = find.value.trim().toLowerCase(), plain = s => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace("ı", "i");
  const list = q ? tanks.filter(t => plain(get(t.id, "name")).includes(plain(q)) || t.name.toLowerCase().includes(q)).slice(0, 8) : [];
  found.hidden = !q; found.replaceChildren(...(list.length ? list.map((t, i) => h("a", { href: `#/tank/${t.id}`, className: i ? "" : "first" }, picture(t), h("span", get(t.id, "name")), h("small", `tier ${tierOf(t)}`))) : [h("p", "No tank with this name")]));
}
find.oninput = find.onfocus = search;
find.onkeydown = e => { if (e.key === "Enter") found.querySelector("a")?.click(); if (e.key === "Escape") find.blur(); };
find.onblur = () => setTimeout(() => { found.hidden = true; }, 180);
found.onclick = () => { find.value = ""; found.hidden = true; find.blur(); };
addEventListener("keydown", e => {
  const k = e.key.toLowerCase(), typing = e.target.closest?.("input:not([type=range]):not([type=radio]):not([type=checkbox]),textarea,select");
  if (e.ctrlKey && k === "s") { e.preventDefault(); save(); }
  else if (e.ctrlKey && k === "z" && !e.target.closest?.("textarea")) { e.preventDefault(); document.activeElement?.blur(); if (treeBack) { if (!e.shiftKey) treeBack(); return; } e.shiftKey ? back(future, past) : back(past, future); }
  else if (e.ctrlKey && k === "y") { e.preventDefault(); back(future, past); }
  else if (k === "/" && !typing) { e.preventDefault(); find.focus(); }
});
addEventListener("beforeunload", e => { if (draft.size || treeOpen()) e.preventDefault(); });
addEventListener("hashchange", route);
outdated();
(async () => { try { await load(); route(); await loadRecords(); if (["tanks", ""].includes($("#page").className) || !location.hash) route(); jobs = (await api("/api/jobs")).filter(j => j.status === "running"); drawJobs(); if (jobs.length) poll(); } catch (e) { oops(e); } })();
