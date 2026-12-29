// The armour editor: plates in 3D, coloured by thickness. Click one to pick it.
const Armour = (() => {
  const BASE = [.88, .64, .27], SPACED = [.33, .66, .8];
  const rad = Math.PI / 180;
  const RAMP = [[1, .95, .74], [.97, .74, .3], [.87, .41, .24], [.68, .25, .45], [.45, .3, .68], [.27, .36, .75]];
  const PARTS = { engine: 0xe8705f, ammo: 0xf2b134, fuel: 0xd98a3d, gun: 0xcfd8c4, optics: 0x7fb7e6, "turret-ring": 0xa9b79c, "track-l": 0x6b7363, "track-r": 0x6b7363 };

  // What a plate is worth to an AP shell, as in crates/tanks-sim/src/armor.rs. null: it bounces.
  function effective(thick, cos, caliber) {
    const angle = Math.acos(Math.min(1, Math.max(0, cos)));
    let turn = 5;
    if (angle > 70 * rad && caliber <= 3 * thick) return null;
    if (caliber > 2 * thick) turn *= 1.4 * caliber / (2 * Math.max(thick, 1));
    return thick / Math.max(.05, Math.cos(Math.max(0, angle - turn * rad)));
  }

  // The same name for a triangle as plate_key in tools/edits.py.
  function plateKey(group, tri) {
    const [a, b, c] = tri.slice(0, 3).map(k => group.points[k]), u = b.map((v, i) => v - a[i]), v = c.map((x, i) => x - a[i]);
    const n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]].map(x => x);
    let k = 0; for (const i of [1, 2]) if (Math.abs(n[i]) > Math.abs(n[k])) k = i;
    return [0, 1, 2].map(i => Math.round((a[i] + b[i] + c[i]) * 1000)).join() + "xyz"[k] + (n[k] > 0 ? "+" : "-");
  }

  // Where every node stands and the way it faces: a turret that cannot look ahead rests
  // in the middle of its reach, as TurretShape::rest in the game.
  function offsets(shape) {
    const T = THREE, up = new T.Vector3(0, 1, 0), out = { hull: { at: new T.Vector3(), yaw: 0 } };
    const on = (parent, pos, yaw) => { const p = out[parent]; return { at: new T.Vector3(...pos).applyAxisAngle(up, p.yaw).add(p.at), yaw: p.yaw + yaw }; };
    const rest = ([low, high]) => low <= 0 && high >= 0 ? 0 : (low + high) / 2 * rad;
    shape.turrets.forEach((t, i) => { out[`turret-${i}`] = on(t.parent < 0 ? "hull" : `turret-${t.parent}`, t.pos, rest(t.yaw)); });
    shape.guns.forEach((g, i) => { out[`gun-${i}`] = on(g.turret < 0 ? "hull" : `turret-${g.turret}`, g.pos, 0); });
    return out;
  }

  // Triangles that lie in one plane and touch are one plate; plates that touch
  // at a gentle angle make a rounded surface.
  function plates(shape) {
    const T = THREE, at = offsets(shape), tris = [], list = [], v = () => new T.Vector3();
    shape.armor.forEach((group, g) => {
      const { at: off, yaw } = at[group.node], up = new T.Vector3(0, 1, 0), edges = new Map(), first = tris.length;
      group.tris.forEach((t, i) => {
        const p = t.slice(0, 3).map(k => new T.Vector3(...group.points[k]).applyAxisAngle(up, yaw));
        const n = v().subVectors(p[1], p[0]).cross(v().subVectors(p[2], p[0])), area = n.length() / 2;
        const tri = { g, i, p: p.map(q => q.clone().add(off)), local: p, n: n.normalize(), area, near: [], plate: -1, thick: t[3] };
        const id = tris.push(tri) - 1;
        for (let k = 0; k < 3; k++) {
          const a = t[k], b = t[(k + 1) % 3], key = a < b ? `${a}-${b}` : `${b}-${a}`;
          for (const other of edges.get(key) || []) { tri.near.push(other); tris[other].near.push(id); }
          edges.set(key, [...(edges.get(key) || []), id]);
        }
      });
      for (let start = first; start < tris.length; start++) {
        if (tris[start].plate >= 0) continue;
        const plate = { g, tris: [], near: new Set(), n: v(), mid: v(), area: 0 }, id = list.push(plate) - 1, open = [start];
        tris[start].plate = id;
        while (open.length) {
          const k = open.pop(), t = tris[k];
          plate.tris.push(k); plate.area += t.area; plate.n.addScaledVector(t.n, t.area);
          for (const q of t.local) plate.mid.addScaledVector(q, t.area / 3);
          for (const o of t.near) if (tris[o].plate < 0 && tris[o].thick === t.thick && tris[o].n.dot(tris[start].n) > .9994) { tris[o].plate = id; open.push(o); }
        }
        plate.n.normalize(); plate.mid.divideScalar(plate.area || 1);
      }
    });
    for (const t of tris) for (const o of t.near) if (tris[o].plate !== t.plate) list[t.plate].near.add(tris[o].plate);
    return { tris, list };
  }

  function twin(list, id) {
    const a = list[id];
    let best = null, least = .08;
    list.forEach((b, k) => {
      if (k === id || b.g !== a.g || Math.abs(b.area - a.area) > a.area * .08 + 1e-4) return;
      const d = Math.hypot(b.mid.x + a.mid.x, b.mid.y - a.mid.y, b.mid.z - a.mid.z);
      if (d < least && b.n.x * -a.n.x + b.n.y * a.n.y + b.n.z * a.n.z > .98) { least = d; best = k; }
    });
    return best;
  }

  // config: { shape, thick(g, i), picked(plates), told(text or null), gun: {pen, caliber} }
  function mount(canvas, config) {
    const T = THREE, { shape } = config, { tris, list } = plates(shape);
    const renderer = new T.WebGLRenderer({ canvas, antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(2, devicePixelRatio));
    const scene = new T.Scene(), camera = new T.PerspectiveCamera(32, 1, .05, 200);
    scene.add(new T.HemisphereLight(0xffffff, 0x6d7466, .82));
    const sun = new T.DirectionalLight(0xffffff, .45); sun.position.set(-4, 8, -6); scene.add(sun);
    const orbit = new T.OrbitControls(camera, canvas); orbit.enableDamping = true; orbit.dampingFactor = .12;
    const box = new T.Box3(); tris.forEach(t => t.p.forEach(p => box.expandByPoint(p)));
    const mid = box.getCenter(new T.Vector3()), size = box.getSize(new T.Vector3()).length();
    const floor = new T.GridHelper(Math.ceil(size * 1.6), Math.ceil(size * 1.6), 0x4a5244, 0x333a2f); scene.add(floor);
    let painting = 0, picked = new Set(), reach = "plate", mirror = true, view = "thick", hidden = new Set(), asked = 0, closed = false;

    // A shell may find armour behind one end of a long plate and none behind the other.
    function pieces(p, depth = 0) {
      const long = [0, 1, 2].map(i => p[i].distanceTo(p[(i + 1) % 3])), i = long.indexOf(Math.max(...long)); if (long[i] < .35 || depth > 7) return [p];
      const a = p[i], b = p[(i + 1) % 3], c = p[(i + 2) % 3], m = a.clone().add(b).multiplyScalar(.5);
      return [...pieces([a, m, c], depth + 1), ...pieces([m, b, c], depth + 1)];
    }
    const meshes = shape.armor.map((group, g) => {
      const pos = [], nor = [], keys = [], mids = [];
      tris.forEach((t, k) => { if (t.g === g) pieces(t.p).forEach(q => { keys.push(k); mids.push(q[0].clone().add(q[1]).add(q[2]).divideScalar(3)); q.forEach(p => { pos.push(p.x, p.y, p.z); nor.push(t.n.x, t.n.y, t.n.z); }); }); });
      const geometry = new T.BufferGeometry();
      geometry.setAttribute("position", new T.Float32BufferAttribute(pos, 3));
      geometry.setAttribute("normal", new T.Float32BufferAttribute(nor, 3));
      geometry.setAttribute("color", new T.Float32BufferAttribute(new Float32Array(pos.length), 3));
      const mesh = new T.Mesh(geometry, new T.MeshLambertMaterial({ vertexColors: true, side: group.layer === "main" ? T.FrontSide : T.DoubleSide, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 }));
      mesh.userData = { keys, mids, group }; scene.add(mesh); return mesh;
    });
    const boxes = new T.Group(); boxes.visible = false; scene.add(boxes);
    const at = offsets(shape);
    shape.modules.forEach(m => {
      const s = m.max.map((v, i) => Math.max(.01, v - m.min[i])), c = new T.Vector3(...m.max.map((v, i) => (v + m.min[i]) / 2)).applyAxisAngle(new T.Vector3(0, 1, 0), at[m.node].yaw).add(at[m.node].at);
      const g = new T.BoxGeometry(...s), o = new T.Mesh(g, new T.MeshBasicMaterial({ color: PARTS[m.kind] || 0xffffff, transparent: true, opacity: .35, depthTest: false }));
      o.add(new T.LineSegments(new T.EdgesGeometry(g), new T.LineBasicMaterial({ color: PARTS[m.kind] || 0xffffff, depthTest: false }))); o.position.copy(c); o.rotation.y = at[m.node].yaw; boxes.add(o);
    });
    const glow = new T.Mesh(new T.BufferGeometry(), new T.MeshBasicMaterial({ color: 0x5ff0d0, transparent: true, opacity: .45, side: T.DoubleSide, depthWrite: false }));
    const rim = new T.LineSegments(new T.BufferGeometry(), new T.LineBasicMaterial({ color: 0xeafff9 })); scene.add(glow, rim);

    const thick = k => config.thick(tris[k].g, tris[k].i);
    let low = 1, high = 100;
    const ramp = mm => {
      const x = Math.max(0, Math.min(1, Math.log(mm / low) / Math.max(.01, Math.log(high / low)))) * (RAMP.length - 1), i = Math.min(RAMP.length - 2, Math.floor(x));
      return RAMP[i].map((c, j) => c + (RAMP[i + 1][j] - c) * (x - i));
    };
    const isBase = k => config.layer(tris[k].g, tris[k].i) === "main";
    const flat = new Float64Array(tris.length * 12);
    tris.forEach((t, k) => { const [a, b, c] = t.p; flat.set([a.x, a.y, a.z, b.x - a.x, b.y - a.y, b.z - a.z, c.x - a.x, c.y - a.y, c.z - a.z, t.n.x, t.n.y, t.n.z], k * 12); });
    // Every plate on a line, nearest first: [distance, plate, cosine], the inner sides of base armour left out.
    function along(o, d, inner) {
      const out = [], f = flat;
      for (let k = 0, i = 0; k < tris.length; k++, i += 12) {
        const px = d.y * f[i + 8] - d.z * f[i + 7], py = d.z * f[i + 6] - d.x * f[i + 8], pz = d.x * f[i + 7] - d.y * f[i + 6];
        const det = f[i + 3] * px + f[i + 4] * py + f[i + 5] * pz; if (Math.abs(det) < 1e-12) continue;
        const tx = o.x - f[i], ty = o.y - f[i + 1], tz = o.z - f[i + 2], u = (tx * px + ty * py + tz * pz) / det; if (u < 0 || u > 1) continue;
        const qx = ty * f[i + 5] - tz * f[i + 4], qy = tz * f[i + 3] - tx * f[i + 5], qz = tx * f[i + 4] - ty * f[i + 3], v = (d.x * qx + d.y * qy + d.z * qz) / det; if (v < 0 || u + v > 1) continue;
        const s = (f[i + 6] * qx + f[i + 7] * qy + f[i + 8] * qz) / det; if (s < 0) continue;
        const cos = -(d.x * f[i + 9] + d.y * f[i + 10] + d.z * f[i + 11]);
        if (cos > 0 || inner || !isBase(k)) out.push([s, k, cos]);
      }
      return out.sort((a, b) => a[0] - b[0]);
    }
    // What a shell from the eye through a point has to get through before it does harm.
    function worth(k, eye, point) {
      const t = tris[k], at = point || t.p[0].clone().add(t.p[1]).add(t.p[2]).divideScalar(3), dir = at.clone().sub(eye).normalize();
      const out = { cos: Math.abs(dir.dot(t.n)), sum: 0, base: false, layers: 0 };
      let last = null;
      for (const hit of along(at.clone().addScaledVector(dir, -.002), dir, true)) {
        // Behind spaced plates alone, the inner side of the base says that the shell is inside.
        if (hit[2] < 0 && isBase(hit[1])) { if (out.layers) { out.base = true; return out; } continue; }
        if (last && hit[0] - last[0] < 1e-4 && thick(hit[1]) === thick(last[1]) && isBase(hit[1]) === isBase(last[1])) continue;
        last = hit; out.layers++;
        const more = effective(thick(hit[1]), Math.abs(hit[2]), config.gun.caliber); if (more === null) { out.sum = null; return out; }
        out.sum += more; if (isBase(hit[1])) { out.base = true; return out; }
      }
      return out;
    }
    // The room behind a plate: up to the next wall, or to the far side of what it closes.
    function behind(id) {
      const k = list[id].tris.reduce((a, b) => tris[a].area > tris[b].area ? a : b), t = tris[k], mid = t.p[0].clone().add(t.p[1]).add(t.p[2]).divideScalar(3), d = t.n.clone().negate();
      const hits = along(mid.addScaledVector(d, .002), d, true).filter(h => isBase(h[1])), wall = hits.find(h => h[2] > 0);
      return { wall: wall ? { gap: wall[0], mm: thick(wall[1]) } : null, room: hits.length ? hits[0][0] : null };
    }
    function paint() {
      const every = tris.map((_, k) => thick(k)); low = Math.max(1, Math.min(...every)); high = Math.max(low * 1.5, ...every);
      const work = ++painting, jobs = [];
      for (const mesh of meshes) {
        const c = mesh.geometry.attributes.color;
        mesh.userData.keys.forEach((k, n) => {
          if (view === "gun") return jobs.push([mesh, k, n]);
          fill(c, n, view === "thick" ? ramp(thick(k)) : isBase(k) ? BASE : SPACED);
        });
        c.needsUpdate = true;
      }
      // Following a shell to every plate takes a while: some at a time, so that the page stays quick.
      let next = 0;
      const some = () => {
        if (closed || work !== painting) return;
        const until = performance.now() + 14;
        for (; next < jobs.length && performance.now() < until; next++) against(...jobs[next]);
        for (const mesh of meshes) mesh.geometry.attributes.color.needsUpdate = true;
        ask(); if (next < jobs.length) setTimeout(some, 0);
      };
      if (jobs.length) some(); else ask();
    }
    const fill = (c, n, rgb) => { for (let v = 0; v < 3; v++) c.setXYZ(n * 3 + v, ...rgb); };
    const mix = (a, b, x) => a.map((v, i) => v + (b[i] - v) * Math.max(0, Math.min(1, x)));
    function against(mesh, k, n) {
      const mid = mesh.userData.mids[n]; if (mesh.userData.group.layer === "main" && mid.clone().sub(camera.position).dot(tris[k].n) > 0) return;
      const w = worth(k, camera.position, mid), r = w.sum === null ? 9 : w.sum / config.gun.pen;
      fill(mesh.geometry.attributes.color, n, w.sum !== null && !w.base ? [.55, .57, .52] : r < 1 ? mix([.86, .25, .18], [1, 1, 1], (r - .75) / .25) : mix([1, 1, 1], [.2, .42, .78], (r - 1) / .25));
    }
    function mark() {
      const pos = [], line = [], edges = new Map();
      for (const id of picked) for (const k of list[id].tris) {
        const t = tris[k];
        t.p.forEach((p, j) => {
          pos.push(p.x, p.y, p.z);
          const q = t.p[(j + 1) % 3], a = p.toArray().map(x => x.toFixed(3)).join(), b = q.toArray().map(x => x.toFixed(3)).join(), key = a < b ? a + "|" + b : b + "|" + a;
          edges.has(key) ? edges.set(key, null) : edges.set(key, [p, q]);
        });
      }
      for (const e of edges.values()) if (e) line.push(...e[0].toArray(), ...e[1].toArray());
      for (const [o, data] of [[glow, pos], [rim, line]]) { o.geometry.dispose(); o.geometry = new T.BufferGeometry(); o.geometry.setAttribute("position", new T.Float32BufferAttribute(data, 3)); }
      config.picked([...picked]); ask();
    }

    function take(id) {
      const out = new Set([id]);
      if (reach === "round") for (const open = [id]; open.length;) { const a = open.pop(); for (const b of list[a].near) if (!out.has(b) && list[a].n.dot(list[b].n) > .86) { out.add(b); open.push(b); } }
      if (reach === "part") list.forEach((p, k) => { if (p.g === list[id].g) out.add(k); });
      if (mirror) for (const a of [...out]) { const b = twin(list, a); if (b !== null) out.add(b); }
      return out;
    }

    const ray = new T.Raycaster();
    function under(e) {
      const r = canvas.getBoundingClientRect();
      ray.setFromCamera(new T.Vector2((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2), camera);
      const hit = ray.intersectObjects(meshes.filter(m => m.visible), false)[0];
      return hit ? { k: hit.object.userData.keys[hit.faceIndex], point: hit.point } : null;
    }
    let down = null;
    const on = (name, f) => canvas.addEventListener(name, f);
    on("pointerdown", e => { down = [e.clientX, e.clientY]; });
    on("pointermove", e => {
      if (e.buttons) return config.told(null);
      const hit = under(e), k = hit && hit.k; canvas.style.cursor = k === null ? "grab" : "pointer";
      if (k === null) return config.told(null);
      const w = worth(k, camera.position, hit.point);
      config.told({ x: e.clientX, y: e.clientY, thick: thick(k), base: isBase(k), harm: w.base, layers: w.layers, angle: Math.round(Math.acos(Math.min(1, Math.max(0, w.cos))) / rad), sum: w.sum });
    });
    on("pointerleave", () => config.told(null));
    on("pointerup", e => {
      if (!down || e.button || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 4) return;
      const hit = under(e), k = hit && hit.k, more = e.shiftKey || e.ctrlKey;
      if (k === null) { if (!more) picked = new Set(); return mark(); }
      const id = tris[k].plate, all = take(id);
      if (more && picked.has(id)) all.forEach(x => picked.delete(x)); else picked = more ? new Set([...picked, ...all]) : all;
      mark();
    });

    function look(name) {
      const [x, y, z] = { front: [0, .18, -1], side: [-1, .18, 0], back: [0, .18, 1], top: [0, 1, -.01], corner: [-.75, .5, -1] }[name], v = new T.Vector3(x, y, z).normalize();
      const wide = Math.max(1, 1.25 / camera.aspect);
      camera.position.copy(mid).addScaledVector(v, size * 1.5 * wide); orbit.target.copy(mid); orbit.update(); turned();
    }
    let calm;
    const turned = () => { ask(); if (view === "gun") { clearTimeout(calm); calm = setTimeout(() => { if (!closed) paint(); }, 160); } };
    orbit.addEventListener("change", turned);
    function draw() {
      asked = 0; if (closed) return;
      const w = canvas.clientWidth, h = canvas.clientHeight; if (!w || !h) return;
      const px = renderer.getSize(new T.Vector2());
      if (px.x !== w || px.y !== h) { renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); }
      renderer.render(scene, camera);
      orbit.update();
    }
    const ask = () => { asked = asked || requestAnimationFrame(draw); };
    const watcher = new ResizeObserver(() => { camera.aspect = canvas.clientWidth / Math.max(1, canvas.clientHeight); ask(); }); watcher.observe(canvas);
    camera.aspect = canvas.clientWidth / Math.max(1, canvas.clientHeight); look("corner"); paint();

    return {
      list, tris, look, paint, ramp, behind,
      cells: ids => ids.flatMap(id => list[id].tris.map(k => [tris[k].g, tris[k].i])),
      set: (what, value) => {
        if (what === "reach") reach = value;
        if (what === "mirror") mirror = value;
        if (what === "view") { view = value; paint(); }
        if (what === "gun") { config.gun = value; paint(); }
        if (what === "modules") { boxes.visible = value; ask(); }
        if (what === "hide") { value.on ? hidden.add(value.group) : hidden.delete(value.group); meshes.forEach((m, g) => { m.visible = !hidden.has(g); }); picked = new Set([...picked].filter(id => !hidden.has(list[id].g))); mark(); }
      },
      choose: ids => { picked = new Set(ids); mark(); },
      thicknesses: () => {
        const sum = new Map(); tris.forEach((t, k) => { if (!hidden.has(t.g)) { const mm = thick(k), e = sum.get(mm) || { mm, area: 0, ids: new Set() }; e.area += t.area; e.ids.add(t.plate); sum.set(mm, e); } });
        return [...sum.values()].sort((a, b) => a.mm - b.mm);
      },
      close() {
        closed = true; cancelAnimationFrame(asked); watcher.disconnect(); orbit.dispose();
        scene.traverse(o => { o.geometry?.dispose(); o.material?.dispose(); }); renderer.dispose(); renderer.forceContextLoss();
      },
    };
  }
  return { mount, effective, plateKey };
})();
