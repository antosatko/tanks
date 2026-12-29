//! The map as the simulation sees it: heights, blocks and what a ray meets.

use std::f32::consts::FRAC_PI_2;

use glam::{Quat, Vec2, Vec3, Vec3Swizzles};
use tanks_core::{
    BoxDef, MapDef,
    map::{GroundKind, ObjectDef, ObjectKind},
};

use crate::geom::{Block, turn, unturn};

/// Metres across one bucket of blocks.
const BUCKET: f32 = 16.0;
/// Metres between the places at which a look through foliage asks for buckets.
const STRIDE: f32 = 4.0;
/// However much foliage there is, this share of the distance is left.
const THICKEST: f32 = 0.12;

pub struct Ground {
    pub map: MapDef,
    /// Solid blocks.
    pub blocks: Vec<Block>,
    /// What a tank flattens. `object` tells which are gone.
    pub crush: Vec<Block>,
    /// Bushes, hedges and the crowns of trees, these as they stand and as they lie.
    pub leaves: Vec<Foliage>,
    leaf_buckets: Vec<Vec<u32>>,
    buckets: Vec<Vec<u32>>,
    crush_buckets: Vec<Vec<u32>>,
    across: usize,
    /// The highest a ray must look for something.
    top: f32,
}

/// Something that hides tanks.
pub struct Foliage {
    /// The box round all of it.
    pub whole: Block,
    /// The boxes that it really fills.
    pub parts: Vec<Block>,
    /// The share of the view it leaves.
    pub share: f32,
    /// The crown of a tree, which hides on when the tree is felled.
    pub crown: bool,
    /// Whether this is how it lies once it is felled.
    pub lying: bool,
}

impl Foliage {
    fn new(parts: Vec<Block>, turn: Vec2, share: f32) -> Option<Self> {
        let ends = parts.iter().map(|b| {
            let c = unturn(Vec2::new(b.center.x, b.center.z), turn);
            let own = unturn(b.turn, turn).abs();
            let h = b.half;
            let reach = Vec3::new(h.x * own.x + h.z * own.y, h.y, h.x * own.y + h.z * own.x);
            let c = Vec3::new(c.x, b.center.y, c.y);
            (c - reach, c + reach)
        });
        let (low, high) = ends.reduce(|a, b| (a.0.min(b.0), a.1.max(b.1)))?;
        let c = (low + high) / 2.0;
        let flat = self::turn(Vec2::new(c.x, c.z), turn);
        let whole = Block {
            center: Vec3::new(flat.x, c.y, flat.y),
            half: (high - low) / 2.0,
            turn,
            object: parts[0].object,
        };
        Some(Self {
            whole,
            parts,
            share,
            crown: false,
            lying: false,
        })
    }
}

/// What a ray met first.
#[derive(Clone, Copy, Debug)]
pub struct Met {
    pub distance: f32,
    pub normal: Vec3,
    /// The object hit, or none for the ground.
    pub object: Option<u32>,
}

impl Ground {
    pub fn new(map: MapDef) -> Self {
        let (mut blocks, mut crush, mut leaves) = (Vec::new(), Vec::new(), Vec::new());
        for (i, o) in map.objects.iter().enumerate() {
            let own = Vec2::from_angle(o.yaw.to_radians());
            let place = |b: &BoxDef| {
                let c = turn(Vec2::new(b.center.x, b.center.z), own) * o.scale;
                Block {
                    center: o.pos + Vec3::new(c.x, b.center.y * o.scale, c.y),
                    half: b.half * o.scale,
                    turn: Vec2::from_angle((o.yaw + b.yaw).to_radians()),
                    object: i as u32,
                }
            };
            for block in o.boxes.iter().map(place) {
                match o.kind {
                    ObjectKind::Solid => blocks.push(block),
                    ObjectKind::Crush => crush.push(block),
                    ObjectKind::Decor => {}
                }
            }
            let crown = !o.crown.is_empty();
            let parts = if crown { &o.crown } else { &o.boxes };
            if let Some(hide) = o.hide
                && let Some(all) =
                    Foliage::new(parts.iter().map(place).collect(), own, hide.share())
            {
                leaves.push(Foliage { crown, ..all });
            }
        }
        let across = (map.half() * 2.0 / BUCKET).ceil() as usize + 1;
        let highest = map.heights.iter().copied().fold(f32::MIN, f32::max);
        let top = blocks
            .iter()
            .map(|b| b.center.y + b.half.y)
            .fold(highest, f32::max);
        let mut ground = Self {
            map,
            blocks,
            crush,
            leaves,
            leaf_buckets: Vec::new(),
            buckets: Vec::new(),
            crush_buckets: Vec::new(),
            across,
            top,
        };
        ground.buckets = ground.sort(&ground.blocks);
        ground.crush_buckets = ground.sort(&ground.crush);
        // Where a tree falls depends on what else is there.
        let felled = ground.leaves.iter().filter(|l| l.crown);
        let felled: Vec<Foliage> = felled.filter_map(|l| ground.lay(l)).collect();
        ground.leaves.extend(felled);
        let leaves: Vec<Block> = ground.leaves.iter().map(|l| l.whole).collect();
        ground.leaf_buckets = ground.sort(&leaves);
        ground
    }

    /// The crown of a tree as it lies when felled.
    fn lay(&self, standing: &Foliage) -> Option<Foliage> {
        let object = standing.whole.object;
        let pos = self.map.objects[object as usize].pos;
        let (axis, angle) = self.fall(object);
        let tip = Quat::from_axis_angle(axis, angle);
        // It falls along its own X or Z, so that its boxes stay as upright as they were.
        let own = standing.whole.turn;
        let over_x = unturn(Vec2::new(axis.x, axis.z), own).x.abs() < 0.5;
        let parts = standing.parts.iter().map(|b| Block {
            center: pos + tip * (b.center - pos),
            half: if over_x { b.half.yxz() } else { b.half.xzy() },
            ..*b
        });
        let down = Foliage::new(parts.collect(), own, standing.share)?;
        Some(Foliage {
            crown: true,
            lying: true,
            ..down
        })
    }

    /// How a felled thing lies down: about which axis it tips and how far. The same for
    /// everyone who knows the map, so that nobody has to be told.
    pub fn fall(&self, object: u32) -> (Vec3, f32) {
        let o = &self.map.objects[object as usize];
        let Some((low, high)) = ObjectDef::around(&o.crown) else {
            let axis = Quat::from_rotation_y(object as f32) * Vec3::X;
            return (axis, FRAC_PI_2 * 0.96);
        };
        let middle = (low + high) / 2.0 * o.scale;
        let thick = (high - low).xz().min_element() / 2.0 * o.scale;
        let base = Vec2::new(o.pos.x, o.pos.z);
        let own = Vec2::from_angle(o.yaw.to_radians());
        let ways = [Vec2::X, Vec2::Y, -Vec2::X, -Vec2::Y].map(|w| turn(w, own));
        let tried = (0..4).map(|k| {
            let way = ways[(object as usize + k) % 4];
            // The crown is pressed flat a little, and holds up the stem.
            let rise = self.height(base + way * middle.y) + thick * 0.4 - o.pos.y;
            let up = (rise / middle.y).clamp(-0.7, 0.7).asin();
            let mut bad = (up.abs() - 0.45).max(0.0);
            for at in [middle.y, middle.y * 0.5].map(|far| base + way * far) {
                self.near(at, 1.0, |b| {
                    let off = unturn(at - Vec2::new(b.center.x, b.center.z), b.turn).abs();
                    let inside = off.cmplt(Vec2::new(b.half.x, b.half.z) + 1.0).all();
                    if inside && b.center.y + b.half.y > self.height(at) + 1.0 {
                        bad += 1.0;
                    }
                });
            }
            (bad, Vec3::new(way.y, 0.0, -way.x), FRAC_PI_2 - up)
        });
        let best = tried.min_by(|a, b| a.0.total_cmp(&b.0));
        best.map_or((Vec3::X, FRAC_PI_2), |(_, axis, angle)| (axis, angle))
    }

    fn sort(&self, blocks: &[Block]) -> Vec<Vec<u32>> {
        let mut buckets = vec![Vec::new(); self.across * self.across];
        for (i, b) in blocks.iter().enumerate() {
            let at = Vec2::new(b.center.x, b.center.z);
            self.over(at, b.reach(), |k| buckets[k].push(i as u32));
        }
        buckets
    }

    /// Calls `f` with each bucket within `reach` of a place.
    fn over(&self, at: Vec2, reach: f32, mut f: impl FnMut(usize)) {
        let last = self.across as i32 - 1;
        let cell = |v: f32| (((v + self.map.half()) / BUCKET).floor() as i32).clamp(0, last);
        for z in cell(at.y - reach)..=cell(at.y + reach) {
            for x in cell(at.x - reach)..=cell(at.x + reach) {
                f(z as usize * self.across + x as usize);
            }
        }
    }

    /// Solid blocks near a place. One may come more than once.
    pub fn near(&self, at: Vec2, reach: f32, mut f: impl FnMut(&Block)) {
        self.over(at, reach, |k| {
            self.buckets[k]
                .iter()
                .for_each(|i| f(&self.blocks[*i as usize]));
        });
    }

    pub fn near_crush(&self, at: Vec2, reach: f32, mut f: impl FnMut(&Block)) {
        self.over(at, reach, |k| {
            self.crush_buckets[k]
                .iter()
                .for_each(|i| f(&self.crush[*i as usize]));
        });
    }

    fn sample(&self, at: Vec2) -> (usize, usize, f32, f32) {
        let last = (self.map.size - 1) as f32;
        let p = ((at + self.map.half()) / self.map.cell).clamp(Vec2::ZERO, Vec2::splat(last));
        let (x, z) = (
            (p.x as usize).min(self.map.size - 2),
            (p.y as usize).min(self.map.size - 2),
        );
        (x, z, p.x - x as f32, p.y - z as f32)
    }

    /// The land's height. Each cell is split from its -X+Z to its +X-Z corner,
    /// as the drawn ground is.
    pub fn height(&self, at: Vec2) -> f32 {
        let (x, z, u, v) = self.sample(at);
        let n = self.map.size;
        let h = |x: usize, z: usize| self.map.heights[z * n + x];
        let (b, c) = (h(x + 1, z), h(x, z + 1));
        if u + v <= 1.0 {
            let a = h(x, z);
            a + (b - a) * u + (c - a) * v
        } else {
            let d = h(x + 1, z + 1);
            d + (c - d) * (1.0 - u) + (b - d) * (1.0 - v)
        }
    }

    pub fn normal(&self, at: Vec2) -> Vec3 {
        let e = self.map.cell;
        let dx = self.height(at + Vec2::X * e) - self.height(at - Vec2::X * e);
        let dz = self.height(at + Vec2::Y * e) - self.height(at - Vec2::Y * e);
        Vec3::new(-dx, 2.0 * e, -dz).normalize()
    }

    pub fn kind(&self, at: Vec2) -> GroundKind {
        let (x, z, u, v) = self.sample(at);
        let n = self.map.size;
        let i = (z + (v > 0.5) as usize) * n + x + (u > 0.5) as usize;
        self.map.ground.kinds[self.map.kinds[i] as usize]
    }

    /// How deep the water is there.
    pub fn depth(&self, at: Vec2) -> f32 {
        self.map
            .water
            .map_or(0.0, |w| (w - self.height(at)).max(0.0))
    }

    /// The first thing a ray meets within `reach`. `dir` has length 1.
    pub fn ray(&self, from: Vec3, dir: Vec3, reach: f32) -> Option<Met> {
        let mut met = self.ray_blocks((&self.buckets, &self.blocks), from, dir, reach, |_| true);
        let limit = met.map_or(reach, |m| m.distance);
        if let Some(distance) = self.ray_land(from, dir, limit) {
            let p = from + dir * distance;
            let normal = self.normal(Vec2::new(p.x, p.z));
            met = Some(Met {
                distance,
                normal,
                object: None,
            });
        }
        met
    }

    /// Whether nothing solid lies between two places.
    pub fn clear(&self, a: Vec3, b: Vec3) -> bool {
        let d = b - a;
        let long = d.length();
        long < 0.01 || self.ray(a, d / long, long).is_none()
    }

    /// Bushes and hedges near a place, but no trees. One may come more than once.
    pub fn near_bushes(&self, at: Vec2, reach: f32, mut f: impl FnMut(&Block)) {
        self.over(at, reach, |k| {
            let leaves = self.leaf_buckets[k]
                .iter()
                .map(|i| &self.leaves[*i as usize]);
            leaves.filter(|l| !l.crown).for_each(|l| f(&l.whole));
        });
    }

    /// What foliage between two places leaves of the distance from which one
    /// sees the other: 1 if there is none. What stands within `skip` metres of
    /// either place, in this order, does not count. `crushed` things are gone, but
    /// felled trees hide where they lie.
    pub fn veil(&self, a: Vec3, b: Vec3, skip: [f32; 2], crushed: &[u32]) -> f32 {
        let d = b - a;
        let long = d.length();
        if long < 0.01 || self.leaves.is_empty() {
            return 1.0;
        }
        let dir = d / long;
        let half = self.map.half();
        let last = self.across as i32 - 1;
        let mut met = [u32::MAX; 8];
        let (mut n, mut left, mut before) = (0, 1.0, usize::MAX);
        for i in 0..=(long / STRIDE) as i32 + 1 {
            let p = a + dir * (i as f32 * STRIDE).min(long);
            let cell = |v: f32| (((v + half) / BUCKET).floor() as i32).clamp(0, last) as usize;
            let k = cell(p.z) * self.across + cell(p.x);
            if k == before {
                continue;
            }
            before = k;
            for i in &self.leaf_buckets[k] {
                let leaves = &self.leaves[*i as usize];
                let block = &leaves.whole;
                if block.ray(a, dir).is_none() {
                    continue;
                }
                let parts = leaves.parts.iter();
                let entered = parts.filter_map(|b| b.ray(a, dir)).map(|r| r.0);
                let Some(at) = entered.min_by(f32::total_cmp) else {
                    continue;
                };
                if at < skip[0]
                    || at > long - skip[1]
                    || met.contains(&block.object)
                    || crushed.contains(&block.object) != leaves.lying
                {
                    continue;
                }
                if n < met.len() {
                    met[n] = block.object;
                    n += 1;
                    left *= leaves.share;
                }
            }
        }
        left.max(THICKEST)
    }

    fn ray_land(&self, from: Vec3, dir: Vec3, reach: f32) -> Option<f32> {
        let over = |t: f32| {
            let p = from + dir * t;
            p.y - self.height(Vec2::new(p.x, p.z))
        };
        let step = self.map.cell * 0.75;
        let (mut last, mut t) = (0.0, 0.0);
        if over(0.0) < 0.0 {
            return Some(0.0);
        }
        while t < reach {
            // Far above the land, longer steps cannot miss any.
            if dir.y >= 0.0 && from.y + dir.y * t > self.top {
                return None;
            }
            t = (t + step).min(reach);
            if over(t) < 0.0 {
                let (mut a, mut b) = (last, t);
                for _ in 0..8 {
                    let m = (a + b) / 2.0;
                    if over(m) < 0.0 { b = m } else { a = m }
                }
                return Some(b);
            }
            last = t;
        }
        None
    }

    fn ray_blocks(
        &self,
        (buckets, blocks): (&[Vec<u32>], &[Block]),
        from: Vec3,
        dir: Vec3,
        reach: f32,
        counts: impl Fn(u32) -> bool,
    ) -> Option<Met> {
        // Walks the buckets the ray crosses, nearest first.
        let half = self.map.half();
        let flat = Vec2::new(dir.x, dir.z);
        let start = (Vec2::new(from.x, from.z) + half) / BUCKET;
        let last = self.across as i32 - 1;
        let mut cell = start.floor().as_ivec2();
        let mut best: Option<Met> = None;
        let sign = flat.signum().as_ivec2();
        let per = (BUCKET / flat.abs()).max(Vec2::splat(1e-6));
        let into = start - start.floor();
        let first = |i: f32, d: f32, per: f32| if d > 0.0 { (1.0 - i) * per } else { i * per };
        let mut next = Vec2::new(first(into.x, flat.x, per.x), first(into.y, flat.y, per.y));
        if flat.x == 0.0 {
            next.x = f32::INFINITY;
        }
        if flat.y == 0.0 {
            next.y = f32::INFINITY;
        }
        let mut entered = 0.0;
        while entered <= reach && best.is_none_or(|b| b.distance >= entered) {
            if cell.cmpge(glam::IVec2::ZERO).all() && cell.max_element() <= last {
                for i in &buckets[cell.y as usize * self.across + cell.x as usize] {
                    let block = &blocks[*i as usize];
                    if let Some((distance, normal)) = block.ray(from, dir)
                        && distance <= best.map_or(reach, |b| b.distance)
                        && counts(block.object)
                    {
                        best = Some(Met {
                            distance,
                            normal,
                            object: Some(block.object),
                        });
                    }
                }
            }
            if next.x < next.y {
                entered = next.x;
                next.x += per.x;
                cell.x += sign.x;
            } else {
                entered = next.y;
                next.y += per.y;
                cell.y += sign.y;
            }
            if !entered.is_finite() {
                break;
            }
        }
        best
    }
}
