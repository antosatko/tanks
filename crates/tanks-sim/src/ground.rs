//! The map as the simulation sees it: heights, blocks and what a ray meets.

use glam::{Vec2, Vec3};
use tanks_core::{
    MapDef,
    map::{GroundKind, ObjectKind},
};

use crate::geom::{Block, turn};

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
    /// Bushes, hedges and the like, each as the box round all of it, with the
    /// share of the view it leaves.
    pub leaves: Vec<(Block, f32)>,
    /// The boxes that each of them really fills.
    pub sprays: Vec<Vec<Block>>,
    leaf_buckets: Vec<Vec<u32>>,
    buckets: Vec<Vec<u32>>,
    crush_buckets: Vec<Vec<u32>>,
    across: usize,
    /// The highest a ray must look for something.
    top: f32,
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
        let mut sprays = Vec::new();
        for (i, o) in map.objects.iter().enumerate() {
            let own = Vec2::from_angle(o.yaw.to_radians());
            let mut spray = Vec::new();
            for b in &o.boxes {
                let c = turn(Vec2::new(b.center.x, b.center.z), own) * o.scale;
                let block = Block {
                    center: o.pos + Vec3::new(c.x, b.center.y * o.scale, c.y),
                    half: b.half * o.scale,
                    turn: Vec2::from_angle((o.yaw + b.yaw).to_radians()),
                    object: i as u32,
                };
                spray.push(block);
                match o.kind {
                    ObjectKind::Solid => blocks.push(block),
                    ObjectKind::Crush => crush.push(block),
                    ObjectKind::Decor => {}
                }
            }
            if let Some(hide) = o.hide
                && let Some((low, high)) = o.span()
            {
                let c = (low + high) / 2.0 * o.scale;
                let flat = turn(Vec2::new(c.x, c.z), own);
                let whole = Block {
                    center: o.pos + Vec3::new(flat.x, c.y, flat.y),
                    half: (high - low) / 2.0 * o.scale,
                    turn: own,
                    object: i as u32,
                };
                leaves.push((whole, hide.share()));
                sprays.push(spray);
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
            sprays,
            leaf_buckets: Vec::new(),
            buckets: Vec::new(),
            crush_buckets: Vec::new(),
            across,
            top,
        };
        ground.buckets = ground.sort(&ground.blocks);
        ground.crush_buckets = ground.sort(&ground.crush);
        let leaves: Vec<Block> = ground.leaves.iter().map(|l| l.0).collect();
        ground.leaf_buckets = ground.sort(&leaves);
        ground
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

    /// Foliage near a place, with the share of the view it leaves. One may come
    /// more than once.
    pub fn near_leaves(&self, at: Vec2, reach: f32, mut f: impl FnMut(&Block, f32)) {
        self.over(at, reach, |k| {
            for i in &self.leaf_buckets[k] {
                let (block, share) = &self.leaves[*i as usize];
                f(block, *share);
            }
        });
    }

    /// What foliage between two places leaves of the distance from which one
    /// sees the other: 1 if there is none. What stands within `skip` metres of
    /// either place, in this order, does not count.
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
                let (block, share) = &self.leaves[*i as usize];
                if block.ray(a, dir).is_none() {
                    continue;
                }
                let parts = self.sprays[*i as usize].iter();
                let entered = parts.filter_map(|b| b.ray(a, dir)).map(|r| r.0);
                let Some(at) = entered.min_by(f32::total_cmp) else {
                    continue;
                };
                if at < skip[0]
                    || at > long - skip[1]
                    || met.contains(&block.object)
                    || crushed.contains(&block.object)
                {
                    continue;
                }
                if n < met.len() {
                    met[n] = block.object;
                    n += 1;
                    left *= share;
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
