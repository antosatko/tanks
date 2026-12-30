"""Test renders of what is in `assets/tanks/`.

Usage:
  python tools/sprocket/render.py sheet          every tank from two sides, contact-sheet.png
  python tools/sprocket/render.py some file id ..  the same for some tanks, larger
  python tools/sprocket/render.py armour [id ..] armour by thickness, armour-sheet.png
  python tools/sprocket/render.py look id [folder] one tank from four sides, large
"""

import json
import sys
from pathlib import Path

import moderngl
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from glb import Model
from shapes import flat

TANKS = Path(__file__).resolve().parents[2] / "assets/tanks"
FRONT, REAR = (38, 18), (218, 24)  # Turn about the tank from its front, and height, in degrees.
ARMOURED = ("t1-ah-iv-r1", "t3-pz-39-mod-1941", "t4-tatra-tt-vz-35", "t4-ptbk", "t7-50-mm-shplk-2-12-1020-lp", "t7-skoda-t-40", "t9-skoda-t-28", "t10-tnh-ta-skarab")

VERTEX = """#version 330
in vec3 at; in vec3 normal; in vec3 colour; in vec2 uv;
uniform mat4 eye; uniform mat4 sun;
out vec3 n; out vec3 c; out vec2 t; out vec3 s; out vec3 p;
void main() { n = normal; c = colour; t = uv; p = at; s = (sun * vec4(at, 1)).xyz * 0.5 + 0.5; gl_Position = eye * vec4(at, 1); }"""
FRAGMENT = """#version 330
in vec3 n; in vec3 c; in vec2 t; in vec3 s; in vec3 p;
uniform sampler2D skin; uniform sampler2D bump; uniform sampler2D about; uniform sampler2D masks; uniform sampler2D shadow;
uniform vec3 way; uniform vec3 look; uniform float rough; uniform bool textured; uniform bool sheet;
out vec4 o;
vec3 sky(vec3 d, float blur) {  // A plain sky over plain ground, for what mirrors them.
  float up = smoothstep(-0.12 - blur, 0.12 + blur, d.y);
  return mix(vec3(0.16, 0.15, 0.13), mix(vec3(0.95, 0.98, 1.0), vec3(0.42, 0.55, 0.75), clamp(d.y, 0.0, 1.0)), up);
}
void main() {
  vec3 m = normalize(n);
  if (!gl_FrontFacing) {
    if (!sheet) { o = vec4(1.0, 0.0, 1.0, 1.0); return; }  // A fault: only paint may show its back.
    m = -m;
  }
  vec3 g = m, base = c;
  float r = rough, metal = 0.0, open = 1.0;
  if (textured) {
    vec3 dp = dFdx(p), dq = dFdy(p);
    vec2 du = dFdx(t), dv = dFdy(t);
    float turn = du.x * dv.y - du.y * dv.x;
    vec3 right = dp * dv.y - dq * du.y, down = dq * du.x - dp * dv.x;
    right *= sign(turn); down *= sign(turn);
    right -= g * dot(g, right); down -= g * dot(g, down);
    vec3 b = texture(bump, t).xyz * 2.0 - 1.0;
    if (dot(right, right) > 0.0 && dot(down, down) > 0.0) m = normalize(normalize(right) * b.x - normalize(down) * b.y + g * b.z);
    base *= pow(texture(skin, t).rgb, vec3(2.2));
    vec3 a = texture(about, t).rgb;
    r = max(a.g, 0.08); metal = a.b;
    open = texture(masks, t).r;
  }
  float lit = 0.0;
  for (int i = 0; i < 9; i++) {
    vec2 d = vec2(i % 3 - 1, i / 3 - 1) / 2048.0;
    vec2 q = s.xy + d;
    lit += any(lessThan(q, vec2(0))) || any(greaterThan(q, vec2(1))) || texture(shadow, q).r + 0.0015 > s.z ? 1.0 / 9.0 : 0.0;
  }
  vec3 v = -look, h = normalize(way + v);
  float nl = max(dot(m, way), 0.0), nv = max(dot(m, v), 0.02), nh = max(dot(m, h), 0.0), vh = max(dot(v, h), 0.0);
  vec3 f0 = mix(vec3(0.035), base, metal);
  float a2 = pow(r, 4.0), k = nh * nh * (a2 - 1.0) + 1.0;
  float d = a2 / (3.1416 * k * k), w = (r + 1.0) * (r + 1.0) / 8.0;
  float mask = 1.0 / ((nl * (1.0 - w) + w) * (nv * (1.0 - w) + w) * 4.0);
  vec3 f = f0 + (1.0 - f0) * pow(1.0 - vh, 5.0);
  vec3 sun = vec3(2.5, 2.3, 2.0) * nl * lit;
  vec3 light = sun * (base * (1.0 - metal) * (1.0 - f) + f * d * mask * 3.1416);
  light += base * (1.0 - metal) * mix(vec3(0.17, 0.155, 0.13), vec3(0.50, 0.57, 0.66), 0.5 + 0.5 * m.y) * open;
  light += sky(reflect(look, m), r) * (f0 + (max(vec3(1.0 - r), f0) - f0) * pow(1.0 - nv, 5.0)) * mix(1.0, 0.45, r) * open;
  o = vec4(pow(light / (1.0 + light * 0.35), vec3(1 / 2.2)), 1);
}"""


class Studio:
    def __init__(self, wide, high):
        try:
            self.gl = moderngl.create_context(standalone=True)
        except Exception:  # Without a screen.
            self.gl = moderngl.create_context(standalone=True, backend="egl")
        self.gl.enable(moderngl.DEPTH_TEST)
        self.size, self.kept = (wide, high), {}
        self.program = self.gl.program(vertex_shader=VERTEX, fragment_shader=FRAGMENT)
        self.dark = self.gl.program(vertex_shader="#version 330\nin vec3 at; uniform mat4 sun; void main() { gl_Position = sun * vec4(at, 1); }", fragment_shader="#version 330\nvoid main() {}")
        self.depth = self.gl.depth_texture((2048, 2048))
        self.depth.compare_func = ""
        self.shadow = self.gl.framebuffer(depth_attachment=self.depth)
        samples = min(8, self.gl.max_samples)
        self.many = self.gl.framebuffer([self.gl.renderbuffer(self.size, samples=samples)], self.gl.depth_renderbuffer(self.size, samples=samples))
        self.plain = self.gl.framebuffer([self.gl.renderbuffer(self.size)])

    def shoot(self, scene, turn, high, flat_view=False):
        """`scene` is a list of (points, normals, colours, uvs, roughness, images)."""
        if len(self.kept) > 12:  # Not later: a part uses four at once.
            for texture, _ in self.kept.values():
                texture.release()
            self.kept.clear()
        points = np.concatenate([s[0].reshape(-1, 3) for s in scene])
        floor = _floor(points)
        way = np.array([0.45, 0.8, -0.55])
        way = way @ _about(turn - 38).T
        way /= np.linalg.norm(way)
        sun = _view(points, way, 1.0)
        a, b = np.radians(turn), np.radians(high)
        towards = np.array([-np.sin(a) * np.cos(b), np.sin(b), -np.cos(a) * np.cos(b)])  # From the tank to the eye.
        eye = _view(points, towards, self.size[0] / self.size[1])
        arrays = []
        for p, n, c, uv, rough, images in [*scene, floor]:
            raw = np.concatenate([x.reshape(-1, k) for x, k in ((p, 3), (n, 3), (c, 3), (uv, 2))], axis=1).astype("f4").tobytes()
            arrays.append((self.gl.buffer(raw), rough, images))
        self.shadow.use()
        self.shadow.clear()
        self.dark["sun"].write(sun.T.astype("f4").tobytes())
        for buffer, *_ in arrays:
            self.gl.vertex_array(self.dark, [(buffer, "3f 32x", "at")]).render()
        self.many.use()
        self.many.clear(0.70, 0.75, 0.80)
        program = self.program
        program["eye"].write(eye.T.astype("f4").tobytes())
        program["sun"].write(sun.T.astype("f4").tobytes())
        program["way"].value, program["look"].value = tuple(way), tuple(-towards)
        for i, name in enumerate(("skin", "bump", "about", "masks", "shadow")):
            program[name].value = i
        self.depth.use(4)
        for buffer, rough, images in arrays:
            program["rough"].value, program["textured"].value, program["sheet"].value = rough, bool(images), bool(images)
            for i, picture in enumerate(images or ()):
                self._texture(picture).use(i)
            self.gl.vertex_array(program, [(buffer, "3f 3f 3f 2f", "at", "normal", "colour", "uv")]).render()
        self.gl.copy_framebuffer(self.plain, self.many)
        return Image.frombytes("RGB", self.size, self.plain.read()).transpose(Image.FLIP_TOP_BOTTOM)

    def _texture(self, picture):
        if id(picture) not in self.kept:
            texture = self.gl.texture(picture.size, 3, picture.tobytes())
            texture.build_mipmaps()
            texture.anisotropy = 8.0
            self.kept[id(picture)] = texture, picture  # The picture too, lest its number is used again.
        return self.kept[id(picture)][0]


def _about(degrees):
    c, s = np.cos(np.radians(degrees)), np.sin(np.radians(degrees))
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def _view(points, towards, aspect):
    """A flat projection that just holds the points, looking against `towards`."""
    right = np.cross([0, 1, 0], towards)
    right /= np.linalg.norm(right)
    axes = np.stack([right, np.cross(towards, right), towards])
    seen = points @ axes.T
    low, high = seen.min(axis=0), seen.max(axis=0)
    half = max((high[0] - low[0]) / 2 / aspect, (high[1] - low[1]) / 2) * 1.05
    out = np.eye(4)
    out[:3, :3] = axes / np.array([[half * aspect], [half], [-(high[2] - low[2] + 30) / 2]])
    out[:3, 3] = -((low + high) / 2) / [half * aspect, half, -(high[2] - low[2] + 30) / 2]
    return out


def _floor(points):
    low, high = points.min(axis=0) - 6, points.max(axis=0) + 6
    corners = np.array([[low[0], -0.003, low[2]], [low[0], -0.003, high[2]], [high[0], -0.003, high[2]], [high[0], -0.003, low[2]]])
    tris = corners[[0, 1, 2, 0, 2, 3]]
    return tris, np.tile([0, 1.0, 0], (6, 1)), np.tile([0.30, 0.30, 0.27], (6, 1)), np.zeros((6, 2)), 0.9, None


def drawn(id_):
    model, scene = Model(TANKS / f"{id_}.glb"), []
    images = {m: model.textures(m) for m in ("paint", "metal")}
    for s in model.surfaces:
        points, normals = model.world(s)
        pick = s.index.ravel()
        scene.append((points[pick], normals[pick], s.colours[pick], s.uvs[pick], 0.08, images.get(s.material)))
    return scene


def armoured(id_):
    """The plates coloured from blue, thin, to red at 100 mm and white above;
    spaced armour is pale and stands a little out where it covers the body."""
    model, scene = Model(TANKS / f"{id_}.glb"), []
    stops = np.array([[0.02, 0.05, 0.35], [0.02, 0.35, 0.50], [0.05, 0.45, 0.08], [0.65, 0.55, 0.03], [0.60, 0.05, 0.02], [0.8, 0.8, 0.8]])
    for group in json.loads((TANKS / f"{id_}.json").read_text(encoding="utf-8"))["armor"]:
        at = model.at[group["node"]]
        points = np.array(group["points"]) @ at[:3, :3].T + at[:3, 3]
        index = np.array([t[:3] for t in group["tris"]])
        thick = np.array([t[3] for t in group["tris"]])
        tris, normals = points[index], None
        tris, normals = flat(tris) if len(flat(tris)[0]) == len(tris) else (tris, np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])[:, None].repeat(3, 1))
        where = np.interp(thick, [0, 10, 25, 50, 100, 160], range(6))
        colour = np.stack([np.interp(where, range(6), stops[:, k]) for k in range(3)], axis=1)
        if group["layer"] == "spaced":
            colour = colour * 0.35 + 0.45
        scene.append((tris, normals, colour[:, None].repeat(3, 1), np.zeros((*tris.shape[:2], 2)), 0.9, None))
    return scene


def _font():
    for name in ("arial.ttf", "LiberationSans-Regular.ttf"):
        try:
            return ImageFont.truetype(name, 14)
        except OSError:
            pass
    return ImageFont.load_default(14)


def sheet(ids, scene_of, path, across, note, cell=(440, 270)):
    """Two pictures for each tank, with its id over them."""
    studio, font = Studio(cell[0] * 2, cell[1] * 2), _font()
    rows = -(-len(ids) // across)
    out = Image.new("RGB", (across * (2 * cell[0] + 8), rows * (cell[1] + 26) + 24), (32, 34, 36))
    pen = ImageDraw.Draw(out)
    for i, id_ in enumerate(ids):
        x, y = i % across * (2 * cell[0] + 8), i // across * (cell[1] + 26)
        about = json.loads((TANKS / f"{id_}.json").read_text(encoding="utf-8"))
        pen.text((x + 6, y + 4), f"{id_}   {about['name']}, {about['mass'] / 1000:.1f} t, {about['guns'][0]['caliber']} mm", (235, 235, 230), font)
        scene = scene_of(id_)
        for k, view in enumerate((FRONT, REAR)):
            out.paste(studio.shoot(scene, *view).resize(cell, Image.LANCZOS), (x + k * cell[0], y + 24))
    pen.text((6, out.height - 20), note, (235, 235, 230), font)
    if len(ids) > 20:  # Else the file is very large.
        out = out.quantize(256, dither=Image.Dither.FLOYDSTEINBERG)
    out.save(path, optimize=True)
    print(path)


def main():
    what, names = (sys.argv[1] if len(sys.argv) > 1 else "sheet"), sys.argv[2:]
    every = sorted(json.loads((TANKS / "index.json").read_text(encoding="utf-8")), key=lambda i: int(i[1:].split("-")[0]))
    if what == "sheet":
        sheet(every, drawn, TANKS / "contact-sheet.png", 3, "Magenta would be the back of a surface that has none.")
    elif what == "some" and names[1:]:
        sheet(names[1:], drawn, Path(names[0]), 3, "", (440, 270))
    elif what == "armour":
        sheet(names or ARMOURED, armoured, TANKS / "armour-sheet.png", 2, "Dark blue 0 mm, light blue 10, green 25, yellow 50, red 100, white 160 and up. Pale: spaced armour. Magenta: the back of a plate.")
    elif what == "look" and names:
        folder, studio = Path(names[1] if len(names) > 1 else "."), Studio(1400, 860)
        scene, out = drawn(names[0]), Image.new("RGB", (2800, 1720))
        for i, view in enumerate((FRONT, REAR, (90, 0), (-38, 45))):
            out.paste(studio.shoot(scene, *view), (i % 2 * 1400, i // 2 * 860))
        out.save(folder / f"{names[0]}.png")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
