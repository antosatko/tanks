//! What tanks run over: which way it falls and how it lies. Whoever knows the map
//! and the way works out the rest alike.

use std::f32::consts::{FRAC_PI_2, PI, TAU};

use glam::{Quat, Vec2, Vec3, Vec3Swizzles};
use serde::{Deserialize, Serialize};
use tanks_core::map::ObjectDef;

use crate::{
    geom::{Block, turn, unturn},
    ground::{Foliage, Ground},
};

/// The steepest land that a felled thing lies along: sine of its slope.
const STEEP: f32 = 0.7;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Felled {
    /// The map object.
    pub object: u32,
    /// The way it fell, in 256ths of a turn.
    way: u8,
}

/// How a thing goes down: it tips over an edge.
#[derive(Clone, Copy, Debug)]
pub struct Fall {
    pub pivot: Vec3,
    pub axis: Vec3,
    /// How far it tips until it lies.
    pub angle: f32,
    /// Metres from the edge to its top.
    pub tall: f32,
}

impl Fall {
    /// Where it is once it has tipped by `angle`.
    pub fn at(&self, pos: Vec3, rest: Quat, angle: f32) -> (Vec3, Quat) {
        let tip = Quat::from_axis_angle(self.axis, angle);
        (self.pivot + tip * (pos - self.pivot), tip * rest)
    }
}

fn flat(v: Vec3) -> Vec2 {
    v.xz()
}

fn deep(v: Vec2) -> Vec3 {
    Vec3::new(v.x, 0.0, v.y)
}

impl Felled {
    fn new(object: u32, way: Vec2) -> Self {
        let share = way.to_angle().rem_euclid(TAU) / TAU;
        Self {
            object,
            way: (share * 256.0).round() as u32 as u8,
        }
    }

    pub fn way(&self) -> Vec2 {
        Vec2::from_angle(self.way as f32 / 256.0 * TAU)
    }

    /// How something falls that is pushed along `push`. Trees and posts fall that way, or
    /// beside what stands there. What is longer than thick tips over its long side.
    pub fn pushed(ground: &Ground, object: u32, push: Vec2) -> Self {
        let o = &ground.map.objects[object as usize];
        let push = push.normalize_or(Vec2::X);
        if o.crown.is_empty()
            && let Some(b) = o.boxes.first()
        {
            let slim = b.half.xz().max_element() * 2.0 < b.half.y;
            if slim {
                return Self::new(object, push);
            }
            let own = Vec2::from_angle((o.yaw + b.yaw).to_radians());
            let thin = if b.half.x < b.half.z {
                Vec2::X
            } else {
                Vec2::Y
            };
            let across = turn(thin, own);
            let side = if across.dot(push) < 0.0 { -1.0 } else { 1.0 };
            return Self::new(object, across * side);
        }
        let Some((low, high)) = ObjectDef::around(&o.crown) else {
            return Self::new(object, push);
        };
        let middle = (low.y + high.y) / 2.0 * o.scale;
        let base = flat(o.pos);
        let tried = [0.0, 0.5, -0.5, 1.0, -1.0, 1.5, -1.5].map(|by: f32| {
            let way = Vec2::from_angle(by).rotate(push);
            let rise = ground.height(base + way * middle) - o.pos.y;
            let mut bad = by.abs() * 0.4 + (rise / middle).abs().max(0.45) - 0.45;
            for at in [middle, middle * 0.5].map(|far| base + way * far) {
                ground.near(at, 1.0, |b| {
                    let off = unturn(at - flat(b.center), b.turn).abs();
                    let inside = off.cmplt(b.half.xz() + 1.0).all();
                    if inside && b.center.y + b.half.y > ground.height(at) + 1.0 {
                        bad += 1.0;
                    }
                });
            }
            (bad, way)
        });
        let best = tried.into_iter().min_by(|a, b| a.0.total_cmp(&b.0));
        Self::new(object, best.map_or(push, |b| b.1))
    }

    pub fn fall(&self, ground: &Ground) -> Fall {
        let o = &ground.map.objects[self.object as usize];
        let way = self.way();
        let axis = Vec3::new(way.y, 0.0, -way.x);
        if let Some((low, high)) = ObjectDef::around(&o.crown) {
            let middle = (low.y + high.y) / 2.0 * o.scale;
            let thick = (high - low).xz().min_element() / 2.0 * o.scale;
            // The crown is pressed flat a little, and holds up the stem.
            let rise = ground.height(flat(o.pos) + way * middle) + thick * 0.4 - o.pos.y;
            let up = (rise / middle).clamp(-STEEP, STEEP).asin();
            return Fall {
                pivot: o.pos,
                axis,
                angle: FRAC_PI_2 - up,
                tall: high.y * o.scale,
            };
        }
        let Some(b) = o.boxes.first() else {
            let (pivot, angle) = (o.pos, FRAC_PI_2);
            return Fall {
                pivot,
                axis,
                angle,
                tall: 1.0,
            };
        };
        let own = Vec2::from_angle(o.yaw.to_radians());
        let center = flat(o.pos) + turn(b.center.xz(), own) * o.scale;
        let half = b.half * o.scale;
        let across = unturn(way, Vec2::from_angle((o.yaw + b.yaw).to_radians())).abs();
        let edge = center + way * across.dot(half.xz());
        let y = ground.height(edge);
        let tall = (o.pos.y + b.center.y * o.scale + half.y - y).max(0.2);
        let rise = ground.height(edge + way * tall) - y;
        let up = (rise / tall).clamp(-STEEP, STEEP).asin();
        Fall {
            pivot: deep(edge).with_y(y),
            axis,
            angle: (FRAC_PI_2 - up).min(PI * 0.75),
            tall,
        }
    }

    /// The crown of a tree as it lies.
    pub fn crown(&self, ground: &Ground) -> Option<Foliage> {
        let mut all = ground.leaves.iter();
        let standing = all.find(|l| l.crown && l.whole.object == self.object)?;
        let (fall, way) = (self.fall(ground), self.way());
        let tip = Quat::from_axis_angle(fall.axis, fall.angle);
        let own = Vec2::new(way.x, -way.y);
        let parts = standing.parts.iter().map(|b| {
            let reach = |v: Vec2| unturn(v, b.turn).abs().dot(b.half.xz());
            Block {
                center: fall.pivot + tip * (b.center - fall.pivot),
                half: Vec3::new(b.half.y, reach(way), reach(way.perp())),
                turn: own,
                object: b.object,
            }
        });
        let down = Foliage::new(parts.collect(), own, standing.share)?;
        Some(Foliage {
            crown: true,
            ..down
        })
    }
}

/// All that has been run over in a battle.
#[derive(Default)]
pub struct Down {
    pub list: Vec<Felled>,
    /// The crowns that lie about.
    pub crowns: Vec<Foliage>,
}

impl Down {
    pub fn has(&self, object: u32) -> bool {
        self.list.iter().any(|f| f.object == object)
    }

    pub fn add(&mut self, ground: &Ground, felled: Felled) {
        self.list.push(felled);
        self.crowns.extend(felled.crown(ground));
    }
}
