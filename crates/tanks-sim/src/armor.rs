//! What a shell does to armour: which plates a ray meets, and whether a shell
//! gets through them. The simplified model is described in
//! `docs/design/combat.md`.

use glam::{Affine3A, Vec3};
use tanks_core::{Layer, ModuleKind, ShellKind, TankShape, tank::ShellStats};

use crate::geom::{into_frame, ray_box, ray_tri};

/// What a track takes off a shell's penetration, in mm: light tanks run on thin ones,
/// or their sides would be stronger than their fronts.
fn track(tier: u8) -> f32 {
    2.0 + f32::from(tier)
}

/// What a spaced plate counts for against a squash head, as a share of its thickness.
const SQUASH: f32 = 0.75;

/// Which moving part something is fixed to.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Node {
    Hull,
    Turret(usize),
    Gun(usize),
}

impl Node {
    pub fn parse(name: &str) -> Self {
        let number = |s: &str| s.parse().unwrap_or(0);
        if let Some(n) = name.strip_prefix("turret-") {
            Self::Turret(number(n))
        } else if let Some(n) = name.strip_prefix("gun-") {
            Self::Gun(number(n))
        } else {
            Self::Hull
        }
    }
}

struct Plate {
    corners: [Vec3; 3],
    thick: f32,
}

struct Group {
    node: Node,
    main: bool,
    min: Vec3,
    max: Vec3,
    plates: Vec<Plate>,
    /// Boxes around every few plates in turn: most rays miss most of them.
    boxes: Vec<(Vec3, Vec3)>,
}

/// Plates in such a box.
const FEW: usize = 6;

/// A tank's armour, made ready for rays.
pub struct Armor {
    groups: Vec<Group>,
    pub modules: Vec<(ModuleKind, Node, Vec3, Vec3)>,
    /// Middles of main plates with their normals: what a gunner may aim at.
    pub marks: Vec<(Node, Vec3, Vec3)>,
    /// What each of its tracks takes off a shell's penetration.
    track: f32,
}

/// Where the parts of one tank stand in the world.
#[derive(Clone, Debug, Default)]
pub struct Places {
    pub hull: Affine3A,
    pub turrets: Vec<Affine3A>,
    pub guns: Vec<Affine3A>,
}

impl Places {
    pub fn of(&self, node: Node) -> &Affine3A {
        match node {
            Node::Hull => &self.hull,
            Node::Turret(i) => self.turrets.get(i).unwrap_or(&self.hull),
            Node::Gun(i) => self.guns.get(i).unwrap_or(&self.hull),
        }
    }
}

/// One thing a ray meets on its way through a tank.
#[derive(Clone, Copy, Debug)]
pub struct Meet {
    pub distance: f32,
    pub what: Thing,
}

#[derive(Clone, Copy, Debug)]
pub enum Thing {
    Plate {
        thick: f32,
        main: bool,
        normal: Vec3,
    },
    Module {
        kind: ModuleKind,
        until: f32,
        /// What it takes off a shell's penetration.
        thick: f32,
    },
    /// The inner side of a main plate, behind spaced ones: the ray is inside.
    Inside,
}

impl Armor {
    pub fn new(shape: &TankShape) -> Self {
        let mut groups = Vec::new();
        let mut marks = Vec::new();
        for p in &shape.armor {
            let node = Node::parse(&p.node);
            let main = p.layer == Layer::Main;
            let (mut min, mut max) = (Vec3::MAX, Vec3::MIN);
            let mut plates = Vec::with_capacity(p.tris.len());
            for (a, b, c, thick) in &p.tris {
                let at = |i: &u32| p.points.get(*i as usize).copied().unwrap_or_default();
                let corners = [at(a), at(b), at(c)];
                let cross = (corners[1] - corners[0]).cross(corners[2] - corners[0]);
                if cross.length_squared() < 1e-10 {
                    continue;
                }
                for q in corners {
                    min = min.min(q);
                    max = max.max(q);
                }
                // Only plates large enough to be worth aiming at.
                if main && cross.length() > 0.03 {
                    let middle = (corners[0] + corners[1] + corners[2]) / 3.0;
                    marks.push((node, middle, cross.normalize()));
                }
                plates.push(Plate {
                    corners,
                    thick: *thick,
                });
            }
            let boxes = plates
                .chunks(FEW)
                .map(|few| {
                    let all = few.iter().flat_map(|p| p.corners);
                    let (low, high) =
                        all.fold((Vec3::MAX, Vec3::MIN), |(l, h), q| (l.min(q), h.max(q)));
                    (low - 0.01, high + 0.01)
                })
                .collect();
            groups.push(Group {
                boxes,
                node,
                main,
                min: min - 0.01,
                max: max + 0.01,
                plates,
            });
        }
        let modules = shape
            .modules
            .iter()
            .map(|m| {
                (
                    m.kind,
                    Node::parse(&m.node),
                    m.min.min(m.max),
                    m.max.max(m.min),
                )
            })
            .collect();
        Self {
            groups,
            modules,
            marks,
            track: track(shape.tier),
        }
    }

    /// Everything on a ray's way within `reach`, nearest first.
    pub fn trace(&self, places: &Places, from: Vec3, dir: Vec3, reach: f32) -> Vec<Meet> {
        let mut met = Vec::new();
        for g in &self.groups {
            let place = places.of(g.node);
            let (p, d) = into_frame(place, from, dir);
            if ray_box(p, d, g.min, g.max).is_none_or(|(near, _)| near > reach) {
                continue;
            }
            let near =
                g.plates.chunks(FEW).zip(&g.boxes).filter(|(_, b)| {
                    ray_box(p, d, b.0, b.1).is_some_and(|(near, _)| near <= reach)
                });
            for plate in near.flat_map(|(few, _)| few) {
                let [a, b, c] = plate.corners;
                let front = ray_tri(p, d, a, b, c);
                // Skirts and mudguards are single sheets, met from both sides.
                let back = if front.is_some() {
                    None
                } else {
                    ray_tri(p, d, a, c, b)
                };
                if g.main
                    && let Some(distance) = back
                {
                    if distance <= reach {
                        met.push(Meet {
                            distance,
                            what: Thing::Inside,
                        });
                    }
                    continue;
                }
                if let Some(distance) = front.or(back)
                    && distance <= reach
                {
                    let normal = place.transform_vector3((b - a).cross(c - a)).normalize();
                    let normal = if front.is_some() { normal } else { -normal };
                    let what = Thing::Plate {
                        thick: plate.thick,
                        main: g.main,
                        normal,
                    };
                    met.push(Meet { distance, what });
                }
            }
        }
        for (kind, node, min, max) in &self.modules {
            let (p, d) = into_frame(places.of(*node), from, dir);
            if let Some((near, until)) = ray_box(p, d, *min, *max)
                && near <= reach
            {
                let what = Thing::Module {
                    kind: *kind,
                    until,
                    thick: if kind.is_track() { self.track } else { 0.0 },
                };
                met.push(Meet {
                    distance: near.max(0.0),
                    what,
                });
            }
        }
        met.sort_by(|a, b| a.distance.total_cmp(&b.distance));
        // Two triangles sharing an edge the ray runs through count once.
        met.dedup_by(|b, a| match (a.what, b.what) {
            (
                Thing::Plate {
                    thick: t,
                    main: m,
                    normal: n,
                },
                Thing::Plate {
                    thick: u,
                    main: o,
                    normal: q,
                },
            ) => (b.distance - a.distance).abs() < 1e-4 && t == u && m == o && n.dot(q) > 0.99,
            _ => false,
        });
        // An inner side tells something only to what came through spaced
        // plates alone; past a main plate it is known.
        let (mut spaced, mut known) = (false, false);
        met.retain(|m| match m.what {
            Thing::Plate { main, .. } => {
                known |= main;
                spaced |= !main;
                true
            }
            Thing::Inside => {
                let tells = spaced && !known;
                known |= tells;
                tells
            }
            Thing::Module { .. } => true,
        });
        met
    }
}

/// How a shell fared.
#[derive(Clone, Debug)]
pub struct Outcome {
    pub verdict: Verdict,
    /// Where it ended or went in, along the ray.
    pub distance: f32,
    pub normal: Vec3,
    /// The thickness it had to beat in all, at the angle it struck.
    pub armor: f32,
    /// Nominal thickness of the plate that decided.
    pub thick: f32,
    /// Modules it reached, outside ones first.
    pub modules: Vec<ModuleKind>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Verdict {
    Pierced,
    Stopped,
    Bounced,
    /// It went by, or through parts that hurt nothing.
    Missed,
}

/// Thickness of a plate at the angle a shell meets it, or none if it bounces.
/// `cos` is that of the angle to the plate's normal.
pub fn effective(thick: f32, cos: f32, kind: ShellKind, caliber: f32) -> Option<f32> {
    if kind == ShellKind::Flame {
        return Some(thick);
    }
    let angle = cos.clamp(0.0, 1.0).acos();
    let (turn_in, limit) = match kind {
        ShellKind::Ap => (5.0_f32, 70.0_f32),
        ShellKind::Apcr => (2.0, 70.0),
        ShellKind::Heat => (0.0, 85.0),
        ShellKind::Aphe => (0.0, 65.0),
        ShellKind::He | ShellKind::Hesh | ShellKind::Flame => (0.0, 90.0),
    };
    let solid = matches!(kind, ShellKind::Ap | ShellKind::Apcr | ShellKind::Aphe);
    // A shell over three times as wide as the plate is thick cannot bounce.
    let overmatch = solid && caliber > 3.0 * thick;
    if angle > limit.to_radians() && !overmatch {
        return None;
    }
    let mut turn_in = turn_in;
    if solid && caliber > 2.0 * thick {
        turn_in *= 1.4 * caliber / (2.0 * thick.max(1.0));
    }
    let angle = (angle - turn_in.to_radians()).max(0.0);
    Some(thick / angle.cos().max(0.05))
}

/// Penetration at a distance, from the values at 100 m and at 500 m.
pub fn pen_at(shell: &ShellStats, distance: f32) -> f32 {
    let t = ((distance - 100.0) / 400.0).clamp(0.0, 1.5);
    (shell.pen[0] + (shell.pen[1] - shell.pen[0]) * t).max(1.0)
}

/// Follows a shell with `pen` mm of penetration through what its ray met.
pub fn resolve(met: &[Meet], dir: Vec3, kind: ShellKind, caliber: f32, pen: f32) -> Outcome {
    let mut out = Outcome {
        verdict: Verdict::Missed,
        distance: 0.0,
        normal: -dir,
        armor: 0.0,
        thick: 0.0,
        modules: Vec::new(),
    };
    let outside = matches!(kind, ShellKind::He | ShellKind::Flame);
    let mut left = pen;
    let mut jet_from: Option<f32> = None;
    // A shell goes on inside for ten calibres, and at least a metre.
    let inside = (caliber * 0.01).max(1.0);
    for m in met {
        // A jet fades on its way behind the plate that set it off.
        if let Some(since) = jet_from {
            left -= pen * 0.5 * (m.distance - since).max(0.0);
            jet_from = Some(m.distance);
        }
        match m.what {
            Thing::Module {
                kind: module,
                thick,
                ..
            } => {
                if module.is_track() && !out.modules.contains(&module) {
                    out.modules.push(module);
                    out.armor += thick;
                    left -= thick;
                    out.distance = m.distance;
                    if left <= 0.0 || outside {
                        out.verdict = Verdict::Stopped;
                        return out;
                    }
                    if kind == ShellKind::Heat {
                        jet_from = Some(m.distance);
                    }
                }
            }
            Thing::Plate {
                thick,
                main,
                normal,
            } => {
                out.distance = m.distance;
                out.normal = normal;
                out.thick = thick;
                let Some(need) = effective(thick, -dir.dot(normal), kind, caliber) else {
                    out.verdict = Verdict::Bounced;
                    return out;
                };
                let need = if kind == ShellKind::Hesh && !main {
                    need * SQUASH
                } else {
                    need
                };
                out.armor += need;
                if need > left {
                    out.verdict = Verdict::Stopped;
                    return out;
                }
                left -= need;
                if !main {
                    // These go off on the first thing they break.
                    if outside {
                        out.verdict = Verdict::Stopped;
                        return out;
                    }
                    if kind == ShellKind::Heat {
                        jet_from = Some(m.distance);
                    }
                    continue;
                }
                pierced(&mut out, met, inside);
                return out;
            }
            // The last spaced plate closed the tank here.
            Thing::Inside => {
                pierced(&mut out, met, inside);
                return out;
            }
        }
    }
    out
}

/// A shell came in at `out.distance`: it hurts what stands within `inside`.
fn pierced(out: &mut Outcome, met: &[Meet], inside: f32) {
    out.verdict = Verdict::Pierced;
    for m in met {
        if let Thing::Module { kind, until, .. } = m.what
            && !kind.is_track()
            && m.distance < out.distance + inside
            && until > out.distance
        {
            out.modules.push(kind);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn slopes_help_and_wide_shells_do_not_bounce() {
        let cos = |deg: f32| deg.to_radians().cos();
        let flat = effective(100.0, 1.0, ShellKind::Ap, 75.0).unwrap();
        let sloped = effective(100.0, cos(60.0), ShellKind::Ap, 75.0).unwrap();
        assert!((flat - 100.0).abs() < 0.1 && (170.0..200.0).contains(&sloped));
        assert!(effective(50.0, cos(75.0), ShellKind::Ap, 75.0).is_none());
        assert!(effective(20.0, cos(75.0), ShellKind::Ap, 75.0).is_some());
    }

    #[test]
    fn a_filled_shell_is_worse_against_slopes() {
        let cos = |deg: f32| deg.to_radians().cos();
        let need = |deg, kind| effective(100.0, cos(deg), kind, 75.0);
        assert!(need(50.0, ShellKind::Aphe) > need(50.0, ShellKind::Ap));
        assert!(need(67.0, ShellKind::Aphe).is_none() && need(67.0, ShellKind::Ap).is_some());
        assert!(need(85.0, ShellKind::Hesh).is_some());
    }

    #[test]
    fn skirts_cost_penetration_and_set_off_jets() {
        let plate = |distance, thick, main| Meet {
            distance,
            what: Thing::Plate {
                thick,
                main,
                normal: Vec3::Z,
            },
        };
        let met = [plate(1.0, 10.0, false), plate(1.6, 60.0, true)];
        let shoot = |kind, pen| resolve(&met, -Vec3::Z, kind, 75.0, pen).verdict;
        assert_eq!(shoot(ShellKind::Ap, 80.0), Verdict::Pierced);
        assert_eq!(shoot(ShellKind::Ap, 65.0), Verdict::Stopped);
        assert_eq!(shoot(ShellKind::Heat, 90.0), Verdict::Stopped);
        assert_eq!(shoot(ShellKind::He, 200.0), Verdict::Stopped);
        // A squash head goes on through the skirt, which costs it less.
        assert_eq!(shoot(ShellKind::Hesh, 69.0), Verdict::Pierced);
        assert_eq!(shoot(ShellKind::Ap, 69.0), Verdict::Stopped);
        assert_eq!(shoot(ShellKind::Hesh, 66.0), Verdict::Stopped);
    }

    #[test]
    fn spaced_plates_alone_let_a_shell_in() {
        let plate = |distance, main| Meet {
            distance,
            what: Thing::Plate {
                thick: 30.0,
                main,
                normal: Vec3::Z,
            },
        };
        let end = Meet {
            distance: 3.0,
            what: Thing::Inside,
        };
        let shoot = |met: &[Meet], pen| resolve(met, -Vec3::Z, ShellKind::Ap, 75.0, pen).verdict;
        assert_eq!(
            shoot(&[plate(1.0, false), plate(1.2, false), end], 70.0),
            Verdict::Pierced
        );
        assert_eq!(
            shoot(&[plate(1.0, false), plate(1.2, false), end], 50.0),
            Verdict::Stopped
        );
        assert_eq!(shoot(&[plate(1.0, false)], 70.0), Verdict::Missed);
    }
}
