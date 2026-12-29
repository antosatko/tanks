//! Finding ways for tanks: a grid that knows how much room each place leaves
//! between houses, and a search over it.

use std::{
    cmp::Reverse,
    collections::{BinaryHeap, HashMap},
};

use glam::{IVec2, Vec2, Vec3};

use crate::{geom::unturn, ground::Ground};

/// Metres between nodes. Fine enough to find the middle of a street.
const CELL: f32 = 1.5;
/// Room beyond this counts as open ground.
const OPEN: f32 = 9.0;
/// Steepest slope a path takes: the cosine of 30 degrees.
const STEEP: f32 = 0.866;
/// The same for a tank in the water, which has no run-up: 20 degrees.
const CLIMB: f32 = 0.94;
/// Water deeper than this is no way for a tank.
pub const DEEP: f32 = 1.0;
/// How far around deep water the room counts as less.
const SHORE: f32 = 6.0;
/// Further from it than from a wall, for a hull tips over an edge.
const EDGE: f32 = 1.2;

pub struct Nav {
    size: i32,
    half: f32,
    /// Metres to the nearest wall; 0 where no tank can stand.
    room: Vec<f32>,
    /// No tank climbs there, wet or dry.
    steep: Vec<bool>,
    /// Cost of a metre there.
    toil: Vec<f32>,
    /// Which connected area a node is in, for a wide tank.
    area: Vec<u32>,
}

/// Places to keep off, such as wrecks: centre and radius.
pub type Avoid = (Vec2, f32);

#[derive(PartialEq, PartialOrd)]
struct Cost(f32);
impl Eq for Cost {}
#[allow(clippy::derive_ord_xor_partial_ord)]
impl Ord for Cost {
    fn cmp(&self, other: &Self) -> std::cmp::Ordering {
        self.0.total_cmp(&other.0)
    }
}

const AROUND: [IVec2; 8] = [
    IVec2::new(1, 0),
    IVec2::new(-1, 0),
    IVec2::new(0, 1),
    IVec2::new(0, -1),
    IVec2::new(1, 1),
    IVec2::new(1, -1),
    IVec2::new(-1, 1),
    IVec2::new(-1, -1),
];

impl Nav {
    pub fn new(ground: &Ground) -> Self {
        let half = ground.map.half() - 7.0;
        let size = (half * 2.0 / CELL) as i32 + 1;
        let count = (size * size) as usize;
        let mut nav = Self {
            size,
            half,
            room: vec![OPEN; count],
            steep: vec![false; count],
            toil: vec![1.0; count],
            area: vec![0; count],
        };
        let mut deep = Vec::new();
        for i in 0..count {
            let at = nav.place(i);
            let normal = ground.normal(at);
            nav.steep[i] = normal.y < CLIMB;
            if normal.y < STEEP || ground.depth(at) > DEEP {
                nav.room[i] = 0.0;
            }
            if ground.depth(at) > DEEP {
                deep.push(i);
            }
            // Slopes and heavy going cost more than a detour on a road.
            let steep = (1.0 - normal.y) * 12.0;
            nav.toil[i] = 1.0 + (ground.kind(at).drag() - 0.035) * 9.0 + steep;
        }
        // Banks are kept off like walls: a tank that slides over one is lost.
        let reach = (SHORE / CELL) as i32;
        for i in deep {
            for (x, z) in (-reach..=reach).flat_map(|x| (-reach..=reach).map(move |z| (x, z))) {
                if let Some(j) = nav.beside(i, IVec2::new(x, z)) {
                    let away = Vec2::new(x as f32, z as f32).length() * CELL;
                    nav.room[j] = nav.room[j].min((away - EDGE).max(0.0));
                }
            }
        }
        for b in &ground.blocks {
            let center = Vec2::new(b.center.x, b.center.z);
            // What stands on a roof or hangs over the street is in nobody's way.
            let floor = ground.height(center);
            if b.center.y - b.half.y > floor + 3.5 || b.center.y + b.half.y < floor + 0.45 {
                continue;
            }
            let flat = Vec2::new(b.half.x, b.half.z);
            let reach = b.reach() + OPEN;
            let (low, high) = (nav.cell(center - reach), nav.cell(center + reach));
            for z in low.y..=high.y {
                for x in low.x..=high.x {
                    let i = (z * size + x) as usize;
                    let own = unturn(nav.place(i) - center, b.turn).abs() - flat;
                    let away = own.max(Vec2::ZERO).length();
                    nav.room[i] = nav.room[i].min(away);
                }
            }
        }
        nav.mark_areas();
        nav
    }

    fn mark_areas(&mut self) {
        let mut next = 0;
        let mut open = Vec::new();
        for start in 0..self.room.len() {
            if self.area[start] != 0 || self.room[start] < 2.0 {
                continue;
            }
            next += 1;
            self.area[start] = next;
            open.push(start);
            while let Some(i) = open.pop() {
                for step in &AROUND[..4] {
                    if let Some(j) = self.beside(i, *step)
                        && self.area[j] == 0
                        && self.room[j] >= 2.0
                    {
                        self.area[j] = next;
                        open.push(j);
                    }
                }
            }
        }
    }

    fn place(&self, i: usize) -> Vec2 {
        let (x, z) = (i as i32 % self.size, i as i32 / self.size);
        Vec2::new(x as f32, z as f32) * CELL - self.half
    }

    fn cell(&self, at: Vec2) -> IVec2 {
        let c = ((at + self.half) / CELL).round().as_ivec2();
        c.clamp(IVec2::ZERO, IVec2::splat(self.size - 1))
    }

    fn index(&self, at: Vec2) -> usize {
        let c = self.cell(at);
        (c.y * self.size + c.x) as usize
    }

    fn beside(&self, i: usize, step: IVec2) -> Option<usize> {
        let c = IVec2::new(i as i32 % self.size, i as i32 / self.size) + step;
        let within = c.min_element() >= 0 && c.max_element() < self.size;
        within.then_some((c.y * self.size + c.x) as usize)
    }

    /// Metres to the nearest wall.
    pub fn room(&self, at: Vec2) -> f32 {
        self.room[self.index(at)]
    }

    /// The nearest node to `at` with enough room, in the same area as `with`.
    fn nearest(&self, at: Vec2, wide: f32, with: Option<u32>) -> Option<usize> {
        let c = self.cell(at);
        let fits = |i: usize| {
            self.room[i] > wide && self.area[i] != 0 && with.is_none_or(|a| self.area[i] == a)
        };
        for ring in 0..40i32 {
            let mut best: Option<(f32, usize)> = None;
            for z in -ring..=ring {
                for x in -ring..=ring {
                    if i32::max(x.abs(), z.abs()) != ring {
                        continue;
                    }
                    let c = c + IVec2::new(x, z);
                    if c.min_element() < 0 || c.max_element() >= self.size {
                        continue;
                    }
                    let i = (c.y * self.size + c.x) as usize;
                    let d = self.place(i).distance(at);
                    if fits(i) && best.is_none_or(|b| d < b.0) {
                        best = Some((d, i));
                    }
                }
            }
            if let Some((_, i)) = best {
                return Some(i);
            }
        }
        None
    }

    /// Where to drive to get out of the water: a few metres along the shortest
    /// way that climbs no steep bank.
    pub fn way_out(&self, from: Vec2) -> Option<Vec2> {
        let start = self.index(from);
        let mut best = HashMap::from([(start, (0.0, start))]);
        let mut open = BinaryHeap::from([(Reverse(Cost(0.0)), start)]);
        while let Some((Reverse(Cost(cost)), i)) = open.pop() {
            if self.room[i] > 2.6 && self.area[i] != 0 {
                let mut way = vec![i];
                while way[way.len() - 1] != start {
                    way.push(best[&way[way.len() - 1]].1);
                }
                return Some(self.place(way[way.len().saturating_sub(5)]));
            }
            if cost > best[&i].0 {
                continue;
            }
            for step in AROUND {
                let Some(j) = self.beside(i, step) else {
                    continue;
                };
                let long = if step.x != 0 && step.y != 0 {
                    1.4142
                } else {
                    1.0
                };
                let total = cost + long * if self.steep[j] { 40.0 } else { 1.0 };
                if best.get(&j).is_none_or(|b| total < b.0) {
                    best.insert(j, (total, i));
                    open.push((Reverse(Cost(total)), j));
                }
            }
        }
        None
    }

    /// Whether a tank can go straight from one place to another.
    pub fn straight(&self, a: Vec2, b: Vec2, wide: f32) -> bool {
        let long = a.distance(b);
        let steps = (long / CELL).ceil().max(1.0) as usize;
        (0..=steps).all(|i| self.room(a.lerp(b, i as f32 / steps as f32)) > wide)
    }

    /// A way between two places for a tank `wide` metres from its middle to its
    /// side, as corners to drive to. Keeps to the middle of streets.
    pub fn path(&self, from: Vec2, to: Vec2, wide: f32, avoid: &[Avoid]) -> Option<Vec<Vec2>> {
        self.path_by(from, to, wide, avoid, 1.0, |_| 0.0)
    }

    /// The same where a metre costs `toll` more in some places. With more
    /// `greed` than 1 the search is quicker and the way not quite the best.
    pub fn path_by(
        &self,
        from: Vec2,
        to: Vec2,
        wide: f32,
        avoid: &[Avoid],
        greed: f32,
        toll: impl Fn(Vec2) -> f32,
    ) -> Option<Vec<Vec2>> {
        let need = wide + 0.2;
        let start = self.nearest(from, need, None)?;
        let goal = self.nearest(to, need, Some(self.area[start]))?;
        let end = self.place(goal);
        let mut cost = vec![f32::INFINITY; self.room.len()];
        let mut came = vec![u32::MAX; self.room.len()];
        let mut done = vec![false; self.room.len()];
        let mut open = BinaryHeap::new();
        cost[start] = 0.0;
        open.push((Reverse(Cost(0.0)), start));
        while let Some((_, i)) = open.pop() {
            if i == goal {
                break;
            }
            // Once each, or a greedy search comes back again and again.
            if std::mem::replace(&mut done[i], true) {
                continue;
            }
            for step in AROUND {
                let Some(j) = self.beside(i, step) else {
                    continue;
                };
                if self.room[j] <= need || done[j] {
                    continue;
                }
                let long = if step.x != 0 && step.y != 0 {
                    CELL * 1.4142
                } else {
                    CELL
                };
                let there = self.place(j);
                let tight = ((need + 1.8 - self.room[j]) / 1.8).clamp(0.0, 1.0) * 1.5;
                let mut toil = self.toil[j] + tight + toll(there);
                for (at, radius) in avoid {
                    if there.distance_squared(*at) < radius * radius {
                        toil += 25.0;
                    }
                }
                let total = cost[i] + long * toil;
                if total < cost[j] {
                    cost[j] = total;
                    came[j] = i as u32;
                    open.push((Reverse(Cost(total + there.distance(end) * greed)), j));
                }
            }
        }
        if !cost[goal].is_finite() {
            return None;
        }
        let mut nodes = vec![end];
        let mut i = goal;
        while i != start {
            i = came[i] as usize;
            nodes.push(self.place(i));
        }
        nodes.reverse();
        Some(self.straighten(&nodes, need, avoid, toll))
    }

    /// Leaves out the nodes between which a tank can go straight.
    fn straighten(
        &self,
        nodes: &[Vec2],
        need: f32,
        avoid: &[Avoid],
        toll: impl Fn(Vec2) -> f32,
    ) -> Vec<Vec2> {
        // Room to spare where the way has it, so corners are not cut close.
        let free = |a: Vec2, b: Vec2| {
            let along = b - a;
            // Not across a place that the way went round.
            let most = toll(a).max(toll(b)) + 0.01;
            self.straight(a, b, need + 0.3)
                && (1..6).all(|i| toll(a.lerp(b, i as f32 / 6.0)) <= most)
                && avoid.iter().all(|(p, r)| {
                    let t =
                        ((*p - a).dot(along) / along.length_squared().max(0.01)).clamp(0.0, 1.0);
                    (a + along * t).distance(*p) > *r
                })
        };
        let mut out = vec![nodes[0]];
        let mut at = 0;
        while at + 1 < nodes.len() {
            let mut far = at + 1;
            let mut leap = 32;
            while leap > 0 {
                while far + leap < nodes.len()
                    && nodes[at].distance(nodes[far + leap]) < 60.0
                    && free(nodes[at], nodes[far + leap])
                {
                    far += leap;
                }
                leap /= 2;
            }
            out.push(nodes[far]);
            at = far;
        }
        out
    }

    /// Whether two places are joined by ground a wide tank can use.
    pub fn joined(&self, a: Vec2, b: Vec2) -> bool {
        let node = |p| self.nearest(p, 2.0, None).map(|i| self.area[i]);
        node(a).is_some() && node(a) == node(b)
    }
}

/// A place on the ground at a height above it.
pub fn above(ground: &Ground, at: Vec2, height: f32) -> Vec3 {
    Vec3::new(at.x, ground.height(at) + height, at.y)
}
