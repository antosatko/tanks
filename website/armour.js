// The 3D armour viewer. It adds up, for every pixel, what a shell flying along
// the line of sight has to beat, by the same rules as the game
// (crates/tanks-sim/src/armor.rs), and colours it by the shell's penetration.
const Armour = (() => {
  const RULES = { ap: [5, 70], apcr: [2, 70], aphe: [0, 65], heat: [0, 85] };
  const rad = Math.PI / 180;

  function effective(thick, cos, kind, caliber) {
    const solid = kind !== "heat", angle = Math.acos(Math.min(1, Math.max(0, cos)));
    let [turn, limit] = RULES[kind];
    if (angle > limit * rad && !(solid && caliber > 3 * thick)) return null;
    if (solid && caliber > 2 * thick) turn *= 1.4 * caliber / (2 * Math.max(thick, 1));
    return thick / Math.max(0.05, Math.cos(Math.max(0, angle - turn * rad)));
  }

  // Every plate in front of the first main plate counts, that plate included. The inner
  // side of one, behind spaced plates alone, means that the shell is inside.
  // Skirts and mudguards are single sheets, met from both sides.
  function follow(plates, from, dir, shell, caliber) {
    const met = [];
    for (const p of plates) {
      if (p.box) { const t = hitBox(p, from, dir); if (t !== null) met.push({ t, track: p }); continue; }
      const face = -(dir[0] * p.n[0] + dir[1] * p.n[1] + dir[2] * p.n[2]), det = Math.abs(face);
      if (det <= 1e-6) continue;
      const t = hitTri(p, from, dir); if (t !== null) met.push({ t, thick: p.thick, main: p.main, inside: p.main && face < 0, cos: det });
    }
    met.sort((a, b) => a.t - b.t);
    let left = shell.pen, sum = 0, jet = null, last = null; const parts = [];
    let spaced = false;
    for (const m of met) {
      if (m.inside) { if (spaced) return { result: "through", sum, parts }; continue; }
      if (last && !m.track && !last.track && m.t - last.t < 1e-4 && m.thick === last.thick) continue;
      last = m;
      if (jet !== null) { left -= shell.pen * .5 * (m.t - jet); jet = m.t; }
      const need = m.track ? m.track.mm : effective(m.thick, m.cos, shell.kind, caliber);
      if (need === null) return { result: "bounce", thick: m.thick, angle: Math.acos(Math.min(1, m.cos)) / rad, parts };
      sum += need; left -= need; parts.push(m.track ? "track" : m.thick);
      if (left < 0) return { result: "stop", sum, parts };
      if (m.main) return { result: "through", sum, parts };
      spaced = spaced || !m.track;
      if (shell.kind === "heat" && jet === null) jet = m.t;
    }
    return parts.length ? { result: "past", sum, parts } : null;
  }
  function hitTri(p, o, d) {
    const { a, ab, ac } = p, h = cross(d, ac), k = dot(ab, h); if (Math.abs(k) < 1e-12) return null;
    const s = sub(o, a), u = dot(s, h) / k, q = cross(s, ab), v = dot(d, q) / k;
    if (u < -1e-4 || v < -1e-4 || u + v > 1.0002) return null;
    const t = dot(ac, q) / k; return t > 0 ? t : null;
  }
  function hitBox({ box: b }, o, d) {
    let near = 0, far = Infinity;
    for (let i = 0; i < 3; i++) {
      const x = (b[i] - o[i]) / d[i], y = (b[i + 3] - o[i]) / d[i];
      near = Math.max(near, Math.min(x, y)); far = Math.min(far, Math.max(x, y));
    }
    return near <= far ? near : null;
  }
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];

  function read(groups) {
    const out = [];
    for (const g of groups) {
      // Data from before tracks went by tier says nothing: they cost 15 mm then.
      if (g.box) { out.push({ box: g.box.map(x => x / 1000), mm: g.mm ?? 15 }); continue; }
      const at = i => g.points.slice(i * 3, i * 3 + 3).map(x => x / 1000);
      g.thick.forEach((thick, k) => {
        const [a, b, c] = [0, 1, 2].map(j => at(g.tris[k * 3 + j])), ab = sub(b, a), ac = sub(c, a), n = cross(ab, ac), long = Math.hypot(...n);
        if (long > 1e-5) out.push({ a, ab, ac, b, c, thick, main: g.layer === "main", n: n.map(x => x / long) });
      });
    }
    return out;
  }

  const SUM = `precision highp float;varying vec3 N,P;varying float T;uniform float pen,cal,solid,turn,limit,both;
void main(){if(T<0.){gl_FragColor=vec4(-T/pen*.5,0.,0.,1.);return;}
float c=dot(normalize(cameraPosition-P),normalize(N));if(both>.5)c=abs(c);if(c<=0.)discard;float a=acos(clamp(c,0.,1.)),t=turn;
if(a>limit&&!(solid>.5&&cal>3.*T)){gl_FragColor=vec4(1.);return;}
if(solid>.5&&cal>2.*T)t*=1.4*cal/(2.*max(T,1.));
gl_FragColor=vec4(T/max(.05,cos(max(0.,a-t)))/pen*.5,0.,0.,1.);}`;
  const VERT = `attribute float thick;varying vec3 N,P;varying float T;void main(){T=thick;N=normal;P=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`;
  const SHADE = `precision highp float;varying vec3 N,P;varying float T;void main(){float l=.62+.38*max(0.,dot(normalize(N),normalize(vec3(-.5,.8,-.45))));gl_FragColor=vec4(vec3(l),1.);}`;
  const MIX = `precision highp float;varying vec2 U;uniform sampler2D sum,shade;void main(){vec4 s=texture2D(shade,U);if(s.a<.5)discard;
vec4 m=texture2D(sum,U);float e=m.r*2.;vec3 r=vec3(.835,.19,.12),w=vec3(1.),b=vec3(.14,.34,.65);
vec3 c=e<1.?mix(r,w,smoothstep(.72,1.,e)):mix(w,b,smoothstep(1.,1.28,e));if(m.g<.5)c=vec3(.55,.53,.5);gl_FragColor=vec4(c*s.r,1.);}`;

  // Shows the plates of a tank in a canvas. Returns { shell(shell, caliber), close() }.
  function show(canvas, groups, tell) {
    const plates = read(groups), T = window.THREE;
    let shell = { kind: "ap", pen: 100 }, caliber = 75;
    let yaw = -.65, tilt = .22, far = 1, asked = 0;
    const renderer = new T.WebGLRenderer({ canvas, alpha: true, antialias: false });
    renderer.setPixelRatio(Math.min(2, devicePixelRatio)); renderer.autoClear = false;
    const make = list => {
      const pos = [], nor = [], thick = [];
      for (const p of list) for (const v of [p.a, p.b, p.c]) { pos.push(...v); nor.push(...p.n); thick.push(p.thick); }
      const g = new T.BufferGeometry();
      g.setAttribute("position", new T.Float32BufferAttribute(pos, 3)); g.setAttribute("normal", new T.Float32BufferAttribute(nor, 3)); g.setAttribute("thick", new T.Float32BufferAttribute(thick, 1));
      return g;
    };
    const main = make(plates.filter(p => p.main)), spaced = make(plates.filter(p => !p.main && !p.box));
    const boxes = plates.filter(p => p.box).map(({ box: b, mm }) => {
      const g = new T.BoxGeometry(b[3] - b[0], b[4] - b[1], b[5] - b[2]).toNonIndexed(); g.translate((b[0] + b[3]) / 2, (b[1] + b[4]) / 2, (b[2] + b[5]) / 2);
      g.setAttribute("thick", new T.Float32BufferAttribute(new Float32Array(g.attributes.position.count).fill(-mm), 1)); return g;
    });
    const uniforms = { pen: { value: 1 }, cal: { value: 1 }, solid: { value: 1 }, turn: { value: 0 }, limit: { value: 1 }, both: { value: 0 } };
    // Green marks where there is a main plate at all; elsewhere a hit does no damage.
    const depthOnly = new T.MeshBasicMaterial({ color: 0x00ff00, side: T.DoubleSide });
    const add = new T.ShaderMaterial({ vertexShader: VERT, fragmentShader: SUM, uniforms, transparent: true, depthWrite: false, blending: T.CustomBlending, blendSrc: T.OneFactor, blendDst: T.OneFactor, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -2 });
    const addBoth = add.clone(); addBoth.uniforms = { ...uniforms, both: { value: 1 } }; addBoth.side = T.DoubleSide;
    const shadeMat = new T.ShaderMaterial({ vertexShader: VERT, fragmentShader: SHADE }), shadeBoth = shadeMat.clone(); shadeBoth.side = T.DoubleSide;
    const scene = list => { const s = new T.Scene(); list.forEach(([g, m]) => { const o = new T.Mesh(g, m); o.frustumCulled = false; s.add(o); }); return s; };
    const all = [main, spaced, ...boxes];
    const deep = scene([[main, depthOnly]]), sum = scene(all.map(g => [g, g === spaced ? addBoth : add])), shade = scene(all.map(g => [g, g === spaced ? shadeBoth : shadeMat]));
    const A = new T.WebGLRenderTarget(4, 4), B = new T.WebGLRenderTarget(4, 4);
    const flat = new T.Scene(), eye = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    flat.add(new T.Mesh(new T.PlaneGeometry(2, 2), new T.ShaderMaterial({ uniforms: { sum: { value: A.texture }, shade: { value: B.texture } }, depthTest: false, vertexShader: "varying vec2 U;void main(){U=uv;gl_Position=vec4(position.xy,0.,1.);}", fragmentShader: MIX })));
    const camera = new T.PerspectiveCamera(24, 1, 1, 100), span = new T.Box3();
    all.forEach(g => { if (g.attributes.position.count) { g.computeBoundingBox(); span.union(g.boundingBox); } });
    const mid = span.getCenter(new T.Vector3()), size = span.getSize(new T.Vector3()).length();

    function draw() {
      asked = 0;
      const w = canvas.clientWidth, h = canvas.clientHeight; if (!w || !h) return;
      renderer.setSize(w, h, false);
      const px = renderer.getDrawingBufferSize(new T.Vector2()); A.setSize(px.x, px.y); B.setSize(px.x, px.y);
      camera.aspect = w / h; camera.updateProjectionMatrix();
      const d = size * far * (2.05 + Math.max(0, 1.5 - camera.aspect) * 1.7);
      camera.position.set(mid.x + d * Math.cos(tilt) * Math.sin(yaw), mid.y + d * Math.sin(tilt), mid.z - d * Math.cos(tilt) * Math.cos(yaw)); camera.lookAt(mid); camera.updateMatrixWorld();
      const [turn, limit] = RULES[shell.kind];
      uniforms.pen.value = shell.pen; uniforms.cal.value = caliber; uniforms.solid.value = shell.kind === "heat" ? 0 : 1; uniforms.turn.value = turn * rad; uniforms.limit.value = limit * rad;
      renderer.setClearColor(0, 0);
      renderer.setRenderTarget(A); renderer.clear(); renderer.render(deep, camera); renderer.render(sum, camera);
      renderer.setRenderTarget(B); renderer.clear(); renderer.render(shade, camera);
      renderer.setRenderTarget(null); renderer.clear(); renderer.render(flat, eye);
    }
    const ask = () => { asked = asked || requestAnimationFrame(draw); };
    function point(e) {
      const r = canvas.getBoundingClientRect(), v = new T.Vector3((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2, .5).unproject(camera).sub(camera.position).normalize();
      tell(follow(plates, camera.position.toArray(), v.toArray(), shell, caliber), shell);
    }
    let held = null;
    canvas.onpointerdown = e => { held = [e.clientX, e.clientY]; canvas.setPointerCapture(e.pointerId); point(e); };
    canvas.onpointermove = e => {
      if (!held) return point(e);
      yaw += (e.clientX - held[0]) * .008; tilt = Math.max(-.15, Math.min(1.45, tilt + (e.clientY - held[1]) * .006)); held = [e.clientX, e.clientY]; ask();
    };
    canvas.onpointerup = canvas.onpointercancel = () => { held = null; };
    canvas.onkeydown = e => {
      const k = { ArrowLeft: [-.15, 0], ArrowRight: [.15, 0], ArrowUp: [0, .1], ArrowDown: [0, -.1] }[e.key]; if (!k) return;
      e.preventDefault(); yaw += k[0]; tilt = Math.max(-.15, Math.min(1.45, tilt + k[1])); ask();
    };
    const watcher = new ResizeObserver(ask); watcher.observe(canvas); ask();
    return {
      shell(s, c) { shell = s; caliber = c; ask(); },
      look(y) { yaw = y; tilt = .16; ask(); },
      zoom(k) { far = Math.max(.4, Math.min(1.5, far * k)); ask(); },
      close() { watcher.disconnect(); cancelAnimationFrame(asked); [A, B, renderer, ...all].forEach(x => x.dispose()); renderer.forceContextLoss(); },
    };
  }
  return { show, effective };
})();
