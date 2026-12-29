//! A map as its files describe it.

use glam::{Vec2, Vec3};
use serde::Deserialize;

#[derive(Clone, Debug, Deserialize)]
pub struct MapDef {
    pub id: String,
    pub name: String,
    #[serde(default)]
    pub about: String,
    /// Height samples along one side.
    pub size: usize,
    /// Metres between them.
    pub cell: f32,
    #[serde(default)]
    pub water: Option<f32>,
    pub sun: Sun,
    #[serde(default)]
    pub look: String,
    pub ground: GroundFile,
    pub teams: Vec<TeamDef>,
    pub objects: Vec<ObjectDef>,
    #[serde(default)]
    pub routes: Vec<Route>,
    /// Row by row from -Z, each from -X. Read from `<id>.height`.
    #[serde(skip)]
    pub heights: Vec<f32>,
    /// Indices into `ground.kinds`, in the same order.
    #[serde(skip)]
    pub kinds: Vec<u8>,
}

impl MapDef {
    /// Metres from the middle to the edge.
    pub fn half(&self) -> f32 {
        (self.size - 1) as f32 * self.cell / 2.0
    }
}

#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Sun {
    pub yaw: f32,
    pub pitch: f32,
}

#[derive(Clone, Debug, Deserialize)]
pub struct GroundFile {
    pub file: String,
    pub kinds: Vec<GroundKind>,
}

#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "lowercase")]
pub enum GroundKind {
    Grass,
    Dirt,
    Road,
    Cobble,
    Field,
    Rock,
}

impl GroundKind {
    /// Rolling resistance, as a share of the tank's weight.
    pub fn drag(self) -> f32 {
        match self {
            Self::Road | Self::Cobble => 0.035,
            Self::Rock => 0.05,
            Self::Dirt => 0.055,
            Self::Grass => 0.07,
            Self::Field => 0.095,
        }
    }
}

#[derive(Clone, Debug, Deserialize)]
pub struct TeamDef {
    pub base: BaseDef,
    pub spawns: Vec<SpawnDef>,
}

#[derive(Clone, Copy, Debug, Deserialize)]
pub struct BaseDef {
    pub pos: Vec2,
    pub radius: f32,
}

#[derive(Clone, Copy, Debug, Deserialize)]
pub struct SpawnDef {
    pub pos: Vec2,
    /// Degrees; 0 faces -Z, positive turns left.
    pub yaw: f32,
}

#[derive(Clone, Debug, Deserialize)]
pub struct ObjectDef {
    pub model: String,
    pub pos: Vec3,
    pub yaw: f32,
    #[serde(default = "one")]
    pub scale: f32,
    pub kind: ObjectKind,
    /// What hides tanks behind it, and how well.
    #[serde(default)]
    pub hide: Option<Hide>,
    #[serde(default)]
    pub boxes: Vec<BoxDef>,
}

impl ObjectDef {
    /// The corners of all its boxes together, in its own frame before `scale`.
    pub fn span(&self) -> Option<(Vec3, Vec3)> {
        let ends = self.boxes.iter().map(|b| {
            let (sin, cos) = b.yaw.to_radians().sin_cos();
            let (sin, cos) = (sin.abs(), cos.abs());
            let h = b.half;
            let reach = Vec3::new(h.x * cos + h.z * sin, h.y, h.x * sin + h.z * cos);
            (b.center - reach, b.center + reach)
        });
        ends.reduce(|a, b| (a.0.min(b.0), a.1.max(b.1)))
    }
}

fn one() -> f32 {
    1.0
}

#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "lowercase")]
pub enum ObjectKind {
    Solid,
    Crush,
    /// Stops nothing. Its boxes, if any, are what hides tanks.
    Decor,
}

/// How well foliage hides what is behind it.
#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "lowercase")]
pub enum Hide {
    Light,
    Medium,
    Dense,
}

impl Hide {
    /// The share that is left of the distance from which one sees through it.
    pub fn share(self) -> f32 {
        match self {
            Self::Light => 0.7,
            Self::Medium => 0.5,
            Self::Dense => 0.35,
        }
    }
}

#[derive(Clone, Copy, Debug, Deserialize)]
pub struct BoxDef {
    pub center: Vec3,
    pub half: Vec3,
    #[serde(default)]
    pub yaw: f32,
}

#[derive(Clone, Debug, Deserialize)]
pub struct Route {
    pub name: String,
    /// How much bots like it for what it is worth, or, below 0, avoid it.
    #[serde(default)]
    pub draw: f32,
    pub points: Vec<Vec2>,
}
