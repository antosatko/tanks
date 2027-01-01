{
  const $ = id => document.getElementById(id);
  const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
  const CLASS = { light: ["Light tank", "Light tanks"], medium: ["Medium tank", "Medium tanks"], heavy: ["Heavy tank", "Heavy tanks"], td: ["Tank destroyer", "Tank destroyers"], spg: ["Artillery", "Artillery"] };
  const JOB = { light: "Fast, sees far, hides well. Thin armour.", medium: "A bit of everything. Good at changing places.", heavy: "Thick armour and hard hits. Slow.", td: "The best guns of a tier, often without a turret.", spg: "Large, slow shells that fall from above. Weak when found." };
  const SHELL = { ap: "Armour-piercing", apcr: "Hard core", heat: "Shaped charge", he: "High explosive", aphe: "Armour-piercing with a filling", hesh: "Squash head" };
  const BURSTS = ["he", "hesh"]; // What the armour viewer does not show.
  const GUN = { cannon: "gun", autocannon: "autocannon", hmg: "heavy machine gun", mmg: "machine gun", lmg: "machine gun" };
  const PART = { engine: "Engine", ammo: "Ammunition", fuel: "Fuel tank", "turret-ring": "Turret ring", gun: "Gun", optics: "Optics", "track-l": "Left track", "track-r": "Right track" };
  const num = (x, d = 0) => Number(x).toLocaleString("en", { minimumFractionDigits: d, maximumFractionDigits: d });
  const tonnes = t => t.mass / 1000, kw = t => t.power / tonnes(t);
  // A reload is the whole cycle, bursts included. Guns of the main gun's kind and calibre fire with it.
  const dpm = g => 60 / g.reload * g.burst * g.shells[0].damage;
  const mains = t => t.guns.filter((g, i) => t.mounts[i].kind === t.mounts[0].kind && t.mounts[i].caliber === t.mounts[0].caliber);
  const volley = t => mains(t).reduce((n, g) => n + g.burst * g.shells[0].damage, 0);
  const gunName = (t, i) => `${num(t.mounts[i].caliber, t.mounts[i].caliber % 1 ? 2 : 0)} mm ${t.guns[i].burst > 1 && t.mounts[i].kind === "cannon" ? GUN.autocannon : GUN[t.mounts[i].kind] || "gun"}`;
  let tanks = [], shown = "all", viewer = null, order = ["tier", 1], ticket = 0;

  // Roster
  $("filters").innerHTML = [["all", "All"], ...Object.entries(CLASS).map(([k, v]) => [k, v[1]])].map(([k, v]) => `<button data-class="${k}" aria-pressed="${k === "all"}">${v}</button>`).join("")
    + `<input id="find" type="search" placeholder="Find a tank" aria-label="Find a tank"><button id="mode" aria-pressed="false">Compare numbers</button>`;
  $("filters").onclick = e => {
    const b = e.target.closest("button"); if (!b) return;
    if (b.id === "mode") { const on = b.getAttribute("aria-pressed") !== "true"; b.setAttribute("aria-pressed", on); $("numbers").hidden = !on; $("roster").hidden = on; return; }
    shown = b.dataset.class; document.querySelectorAll("[data-class]").forEach(x => x.setAttribute("aria-pressed", x === b)); roster();
  };
  $("find").oninput = roster;
  const plain = s => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const COLS = [["name", "Tank", t => t.name], ["tier", "Tier", t => t.tier], ["class", "Class", t => CLASS[t.class][0]], ["hp", "Health", t => t.hp], ["dmg", "Damage", volley], ["pen", "Penetration, mm", t => t.guns[0].shells[0].pen[0]], ["dpm", "Damage a minute", t => Math.round(mains(t).reduce((n, g) => n + dpm(g), 0))], ["reload", "Reload, s", t => t.guns[0].reload], ["speed", "Speed, km/h", t => t.speed], ["kw", "kW per tonne", t => Math.round(kw(t))], ["mass", "Weight, t", t => +tonnes(t).toFixed(1)], ["view", "View, m", t => t.view_range], ["hide", "Hiding, %", t => Math.round(t.concealment.still * 100)]];
  function roster() {
    const want = plain($("find").value.trim()), list = tanks.filter(t => (shown === "all" || t.class === shown) && plain(t.name).includes(want));
    const tiers = [...new Set(list.map(t => t.tier))];
    $("roster").innerHTML = tiers.map(n => `<div class="tier"><div class="big">${n}<small>Tier</small></div><div class="cards">${list.filter(t => t.tier === n).map(t => `<a class="card" href="#${esc(t.id)}"><img src="img/${esc(t.id)}.webp" alt="" loading="lazy"><b>${esc(t.name)}</b><span>${CLASS[t.class][0]}</span></a>`).join("")}</div></div>`).join("") || "<p>No tank matches. Try another class or name.</p>";
    const [key, way] = order, get = COLS.find(c => c[0] === key)[2];
    list.sort((a, b) => way * (typeof get(a) === "string" ? get(a).localeCompare(get(b)) : get(a) - get(b)));
    $("numbers").innerHTML = `<table><thead><tr>${COLS.map(([k, v]) => `<th${k === "name" ? ' class="name"' : ""} aria-sort="${k === key ? (way > 0 ? "ascending" : "descending") : "none"}"><button data-key="${k}">${v}${k === key ? (way > 0 ? " ↑" : " ↓") : ""}</button></th>`).join("")}</tr></thead><tbody>${list.map(t => `<tr>${COLS.map(([k, , f]) => k === "name" ? `<td class="name"><a href="#${esc(t.id)}">${esc(t.name)}</a></td>` : `<td>${typeof f(t) === "number" ? num(f(t), Number.isInteger(f(t)) ? 0 : 1) : esc(f(t))}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
  }
  $("numbers").onclick = e => { const k = e.target.dataset?.key; if (k) { order = [k, order[0] === k ? -order[1] : ["name", "tier", "class", "reload", "mass"].includes(k) ? 1 : -1]; roster(); } };

  // One tank
  const best = (t, f, high = true) => { const all = tanks.filter(o => o.tier === t.tier).map(f), x = f(t); return all.length > 1 && x === (high ? Math.max(...all) : Math.min(...all)) && all.filter(y => y === x).length === 1; };
  function gunBlock(t, g, i) {
    const m = t.mounts[i], ring = t.turrets[m.turret], part = ring && ring[1] - ring[0] < 360;
    const facts = [["Reload", `${num(g.reload, 1)} s`], ...(g.burst > 1 ? [["Shots in a burst", g.burst]] : []), ["Damage a minute", num(dpm(g))], ["Aiming time", `${num(g.aim_time, 1)} s`], ["Spread at 100 m", `${num(g.dispersion, 2)} m`], ["Shots carried", num(g.ammo)], ["Lowers and raises", `${num(Math.abs(m.pitch[0]), m.pitch[0] % 1 ? 1 : 0)}° and ${num(m.pitch[1])}°`], ["Swings", m.yaw[0] || m.yaw[1] ? `${num(m.yaw[1])}° left, ${num(Math.abs(m.yaw[0]))}° right` : !ring ? "Fixed in the hull" : part ? `With the turret, over ${num(ring[1] - ring[0])}°` : "With the turret"]];
    return `<div style="margin-top:30px"><h3>${esc(gunName(t, i))}</h3><div class="two" style="margin-top:10px"><table><tbody>${facts.map(([a, b]) => `<tr><th>${a}</th><td>${b}</td></tr>`).join("")}</tbody></table>
<div class="scroll"><table><thead><tr><th class="name">Shell</th><th>Gets through at 100 m</th><th>At 500 m</th><th>Damage</th><th>Speed</th></tr></thead><tbody>${g.shells.map(s => `<tr><td class="name">${SHELL[s.kind]}</td><td>${s.pen[0]} mm</td><td>${s.pen[1]} mm</td><td>${s.damage}</td><td>${num(s.velocity)} m/s</td></tr>`).join("")}</tbody></table></div></div></div>`;
  }
  async function tankPage(t) {
    const mine = ++ticket, g = t.guns[0], k = tanks.indexOf(t), prev = tanks[k - 1], next = tanks[k + 1];
    const keys = [["Health", num(t.hp), t => t.hp], [g.burst > 1 ? `Damage, ${g.burst} shots` : mains(t).length > 1 ? "Damage, both guns" : "Damage a shot", num(volley(t)), volley], ["Penetration", `${g.shells[0].pen[0]} mm`, t => t.guns[0].shells[0].pen[0]], ["Reload", `${num(g.reload, 1)} s`], ["Top speed", `${t.speed} km/h`, t => t.speed], ["Weight", `${num(tonnes(t), 1)} t`]];
    const drive = [["Forwards and back", `${t.speed} and ${t.reverse} km/h`], ["Engine", `${num(t.power)} kW, ${num(t.engine.litres, 1)} litres, ${t.engine.cylinders} cylinders`], ["Power for its weight", `${num(kw(t), 1)} kW per tonne`], ["Hull turns", `${t.hull_turn}° a second`], ...(t.turning ? [["Turret turns", `${t.turret_turn}° a second`]] : [["Turret", t.turrets[t.mounts[0].turret] ? `Turns over ${num(t.turrets[t.mounts[0].turret][1] - t.turrets[t.mounts[0].turret][0])}° only, ${t.turret_turn}° a second` : "None, the gun sits in the hull"]]), ["View range", `${t.view_range} m`], ["Hiding, share of the enemy's view", `${Math.round(t.concealment.still * 100)}% still, ${Math.round(t.concealment.moving * 100)}% moving, ${Math.round(t.concealment.fired * 100)}% after a shot`], ["Length, width, height", `${t.size.map(x => num(x, 1)).join(" × ")} m`]];
    const foes = tanks.filter(o => Math.abs(o.tier - t.tier) <= 1).sort((a, b) => Math.abs(a.tier - t.tier) - Math.abs(b.tier - t.tier));
    const long = Math.max(...t.duels.flatMap(d => [d.front, d.back]), 1);
    const byId = Object.fromEntries(tanks.map(o => [o.id, o]));
    $("tank").innerHTML = `<section class="band"><p style="margin-top:0"><a href="#tanks">All tanks</a></p><div class="top"><div><h1>${esc(t.name)}</h1><p class="lead" style="font-weight:600">Tier ${t.tier} ${CLASS[t.class][0].toLowerCase()}</p><p class="lead">${esc(t.about)}</p>${t.why ? `<p class="soft">Class: ${esc(t.why)}</p>` : ""}</div><img src="img/${esc(t.id)}.webp" alt="${esc(t.name)} from the front left"></div></section>
<section class="band field"><h2>In numbers</h2><div class="keys">${keys.map(([a, b, f]) => `<div><b class="big">${b}</b>${a}${f && best(t, f) ? "<br><span>Best of its tier</span>" : ""}</div>`).join("")}</div></section>
<section class="band"><h2>Where a shell gets through</h2><p>Drag to turn the tank, point at a plate to test it. Every colour is for a shell coming straight from where you look, at 100 m. Grey parts have no hull or turret behind them, so a hit there takes no health.</p>
<div class="tools"><select id="foe" aria-label="Gun that fires">${foes.flatMap(o => o.guns.map((x, i) => [o, x, i])).filter(([, x, i]) => i === 0 && x.shells.some(s => !BURSTS.includes(s.kind))).map(([o]) => `<option value="${esc(o.id)}">${esc(o.name)}, tier ${o.tier}</option>`).join("")}</select><select id="round" aria-label="Shell"></select><button data-look="0">Front</button><button data-look="-1.5708">Side</button><button data-look="3.1416">Rear</button><button data-zoom=".8" aria-label="Closer">+</button><button data-zoom="1.25" aria-label="Farther">−</button></div>
<canvas id="stage" tabindex="0" aria-label="Armour of the tank in 3D; arrow keys turn it"></canvas><div class="scale"></div><div class="ends"><span>Red: gets through</span><span>Blue: stopped or bounces</span></div><p class="out" id="spot" aria-live="polite">Loading the armour…</p>
<p class="soft">Main plates of the hull: front ${num(t.plates.front)} mm, side ${num(t.plates.side)} mm, rear ${num(t.plates.rear)} mm. The usual gun of its tier gets through ${Math.round(t.open.front * 100)}% of the front and ${Math.round(t.open.side * 100)}% of the side. A shaped charge also fades in the gap behind skirts; pointing at a plate counts that, the colours do not.</p></section>
<section class="band field"><h2>${t.guns.length > 1 ? "Guns" : "Gun"}</h2>${t.guns.map((g, i) => gunBlock(t, g, i)).join("")}</section>
<section class="band"><div class="two"><div><h2>Driving and seeing</h2><table style="margin-top:14px"><tbody>${drive.map(([a, b]) => `<tr><th>${a}</th><td>${b}</td></tr>`).join("")}</tbody></table></div><div><h2>What each part takes</h2><table style="margin-top:14px"><tbody>${Object.entries(t.modules).map(([a, b]) => `<tr><th>${PART[a] || esc(a)}</th><td>${b} points of damage</td></tr>`).join("")}</tbody></table></div></div>
<h2 style="margin-top:48px">Duels in its tier</h2>${t.duels.length ? `<p>Seconds until one destroys the other, face to face at 150 m. The shorter bar wins.</p>${t.duels.map(d => `<div class="duel"><a href="#${esc(d.id)}">${esc(byId[d.id].name)}</a><div><div class="bar"><i style="width:${d.front / long * 62}%"></i>${d.front} s for this tank</div><div class="bar"><i class="b" style="width:${d.back / long * 62}%"></i>${d.back} s for the other</div></div></div>`).join("")}<p class="soft">Calculated from guns and armour alone, without driving, cover or broken parts.</p>` : `<p>It is the only tank of its tier so far.</p>`}
<div class="pager" style="margin-top:40px">${prev ? `<a href="#${esc(prev.id)}">Previous: ${esc(prev.name)}</a>` : "<span></span>"}${next ? `<a href="#${esc(next.id)}">Next: ${esc(next.name)}</a>` : ""}</div></section>`;
    const foe = $("foe"), round = $("round"), other = foes.find(o => o.tier === t.tier && o !== t && o.guns[0].shells[0].kind === "ap") || foes.find(o => o !== t && o.guns[0].shells[0].kind === "ap");
    if (other) foe.value = other.id;
    const rounds = () => { const o = byId[foe.value]; round.innerHTML = o.guns[0].shells.map((s, i) => BURSTS.includes(s.kind) ? "" : `<option value="${i}">${SHELL[s.kind]}, ${s.pen[0]} mm</option>`).join(""); aim(); };
    const aim = () => { const o = byId[foe.value], s = o.guns[0].shells[round.value]; viewer?.shell({ kind: s.kind, pen: s.pen[0] }, o.mounts[0].caliber); };
    foe.onchange = rounds; round.onchange = aim; rounds();
    const say = (r, s) => {
      const parts = r && r.parts.map(p => p === "track" ? "track" : `${num(p, p % 1 ? 1 : 0)} mm`).join(" + ");
      $("spot").textContent = !r ? "Point at the tank" : r.result === "bounce" ? `Bounces: ${num(r.thick)} mm at ${num(r.angle)}°` : r.result === "past" ? `Hits only ${parts}, no damage to the tank` : `${r.result === "through" ? "Gets through" : "Stopped"}: ${parts} count as ${num(r.sum)} mm against ${s.pen}`;
    };
    try {
      const plates = await (await fetch(`armour/${t.id}.json`)).json();
      if (mine !== ticket) return;
      viewer = Armour.show($("stage"), plates, say); aim(); say(null);
      document.querySelectorAll("[data-look]").forEach(b => b.onclick = () => viewer.look(+b.dataset.look));
      document.querySelectorAll("[data-zoom]").forEach(b => b.onclick = () => viewer.zoom(+b.dataset.zoom));
    } catch (err) { if (mine === ticket) $("spot").textContent = "The 3D view could not start in this browser. The numbers below still hold."; }
  }

  // Addresses: #<tank id> shows a tank, everything else a place on the start page.
  function route() {
    const name = location.hash.slice(1), t = tanks.find(o => o.id === name);
    viewer?.close(); viewer = null; ticket++;
    $("start").hidden = !!t; $("tank").hidden = !t;
    if (t) { tankPage(t); scrollTo({ top: 0, behavior: "instant" }); }
    else { $("tank").innerHTML = ""; if (name) $(name)?.scrollIntoView({ behavior: "instant" }); }
  }

  // The plate that shows the armour rule
  function plate() {
    const thick = +$("thick").value, angle = +$("angle").value, cal = +$("cal").value, e = Armour.effective(thick, Math.cos(angle * Math.PI / 180), "ap", cal);
    $("thickv").textContent = `${thick} mm`; $("anglev").textContent = `${angle}°`; $("calv").textContent = `${cal} mm`;
    const w = 14 + thick * .5, h = 6 + cal * .16;
    $("plate").innerHTML = `<rect width="520" height="300" rx="8" fill="#d9a56e"/><path d="M0 250Q260 236 520 250V300H0Z" fill="#8c7a3f"/>
<path d="M20 150H${e === null ? 300 : 500}" stroke="#2a1c12" stroke-width="2" stroke-dasharray="6 7"/>${e === null ? `<path d="M300 150L${300 + 170 * Math.cos((180 - 2 * angle) * Math.PI / 180) * -1} ${150 - 170 * Math.sin((180 - 2 * angle) * Math.PI / 180)}" stroke="#b4231a" stroke-width="4"/>` : ""}
<g transform="translate(300 150) rotate(${angle})"><rect x="0" y="-120" width="${w}" height="240" fill="#4f5a2c"/><rect x="0" y="-120" width="5" height="240" fill="#7d8a49"/></g>
<path d="M60 ${150 - h}H130Q165 ${150 - h} 190 150Q165 ${150 + h} 130 ${150 + h}H60Z" fill="#5a4630"/><path d="M60 ${150 - h}H130Q165 ${150 - h} 190 150H60Z" fill="#8a6a45"/><rect x="72" y="${150 - h}" width="9" height="${2 * h}" fill="#c07a3a"/>`;
    $("plateout").textContent = e === null ? "The shell bounces off." : `Counts as ${num(e)} mm.`;
  }
  ["thick", "angle", "cal"].forEach(i => { $(i).oninput = plate; }); plate();

  Promise.all(["tanks.json", "maps.json"].map(f => fetch(f).then(r => r.json()))).then(([list, maps]) => {
    tanks = list.sort((a, b) => a.tier - b.tier || Object.keys(CLASS).indexOf(a.class) - Object.keys(CLASS).indexOf(b.class) || a.name.localeCompare(b.name));
    $("classes").innerHTML = Object.entries(CLASS).map(([k, v]) => `<tr><th>${v[1]}</th><td>${JOB[k]}</td><td>${tanks.filter(t => t.class === k).length}</td></tr>`).join("");
    $("maplist").innerHTML = maps.map(m => `<article><img src="img/map-${esc(m.id)}.jpg" alt="Map of ${esc(m.name)}" loading="lazy" width="1100" height="1100"><h3 style="margin-top:14px">${esc(m.name)}</h3><p>${esc(m.about)}</p><p class="soft">${num(m.across)} m across. ${esc(m.look[0].toUpperCase() + m.look.slice(1))}. Ways: ${esc(m.routes.join(", ").toLowerCase())}.</p></article>`).join("");
    roster(); addEventListener("hashchange", route); route();
  }).catch(() => { $("roster").innerHTML = "<p>The tank list did not load. Reload the page to try again.</p>"; });
}
