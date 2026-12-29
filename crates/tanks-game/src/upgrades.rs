//! STAND-IN for `tanks_core::upgrades`, with the same names, until that and
//! `assets/upgrades.json` are here. Then this file goes: [`list`] becomes
//! `files.upgrades` and [`equip`] `files.equip`. Only `ui/garage/mine/loadout.rs`
//! uses it.

use std::sync::Arc;

use tanks_core::{Assets, Tank, setup::SLOTS};

pub struct Upgrade {
    pub id: String,
    pub name: String,
    pub about: String,
    pub kind: Kind,
    pub needs: Needs,
    effect: Effect,
    by: f32,
    price: (Effect, f32),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Kind {
    Gun,
    Engine,
    Hull,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Needs {
    Nothing,
    Turret,
    Tracks,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Effect {
    Reload,
    Aiming,
    Speed,
    Health,
    TurretTurn,
}

pub struct Change {
    pub name: String,
    pub amount: String,
    pub good: bool,
}

pub struct Figure {
    pub name: String,
    pub before: String,
    pub after: String,
    pub better: bool,
}

impl Kind {
    pub fn name(self) -> &'static str {
        match self {
            Self::Gun => "Gun",
            Self::Engine => "Engine",
            Self::Hull => "Hull",
        }
    }
}

impl Effect {
    const ALL: [Self; 5] = [
        Self::Reload,
        Self::Aiming,
        Self::Speed,
        Self::Health,
        Self::TurretTurn,
    ];

    fn name(self) -> &'static str {
        match self {
            Self::Reload => "Reload",
            Self::Aiming => "Aiming",
            Self::Speed => "Speed",
            Self::Health => "Health",
            Self::TurretTurn => "Turret turning",
        }
    }

    fn less_is_better(self) -> bool {
        matches!(self, Self::Reload | Self::Aiming)
    }

    fn of(self, tank: &mut Tank) -> &mut f32 {
        let stats = &mut tank.stats;
        match self {
            Self::Reload => &mut stats.guns[0].reload,
            Self::Aiming => &mut stats.guns[0].aim_time,
            Self::Speed => &mut stats.speed,
            Self::Health => &mut stats.hp,
            Self::TurretTurn => &mut stats.turret_turn,
        }
    }
}

impl Upgrade {
    pub fn fits(&self, tank: &Tank) -> bool {
        match self.needs {
            Needs::Nothing => true,
            Needs::Turret => !tank.shape.turrets.is_empty(),
            Needs::Tracks => !tank.shape.tracks.wheeled(),
        }
    }

    pub fn gains(&self) -> Vec<Change> {
        self.changes().into_iter().filter(|c| c.good).collect()
    }

    pub fn costs(&self) -> Vec<Change> {
        self.changes().into_iter().filter(|c| !c.good).collect()
    }

    pub fn changes(&self) -> Vec<Change> {
        [(self.effect, self.by), self.price]
            .map(|(effect, by)| Change {
                name: effect.name().into(),
                amount: format!("{:+.0}%", (by - 1.0) * 100.0),
                good: (by > 1.0) != effect.less_is_better(),
            })
            .into()
    }
}

pub fn list(_files: &Assets) -> Vec<Upgrade> {
    let make = |id: &str, name: &str, about: &str, kind, needs, (effect, by), price| Upgrade {
        id: id.into(),
        name: name.into(),
        about: about.into(),
        kind,
        needs,
        effect,
        by,
        price,
    };
    use Effect::{Aiming, Health, Reload, Speed, TurretTurn};
    vec![
        make(
            "rammer",
            "Loading rammer",
            "Pushes the shells in for the loader.",
            Kind::Gun,
            Needs::Nothing,
            (Reload, 0.9),
            (Aiming, 1.08),
        ),
        make(
            "steady-mount",
            "Steady gun mount",
            "Heavier, but the gun comes to rest sooner.",
            Kind::Gun,
            Needs::Turret,
            (Aiming, 0.85),
            (TurretTurn, 0.9),
        ),
        make(
            "tuned-engine",
            "Tuned engine",
            "More speed from an engine that takes room from the crew.",
            Kind::Engine,
            Needs::Nothing,
            (Speed, 1.08),
            (Reload, 1.04),
        ),
        make(
            "spare-tracks",
            "Spare tracks as armour",
            "Hung on the hull, they take some of the harm.",
            Kind::Hull,
            Needs::Tracks,
            (Health, 1.08),
            (Speed, 0.93),
        ),
    ]
}

/// What remains of a choice without what is unknown, does not fit, or is too
/// much: one of each kind, and no more than there are places.
pub fn choose<'a>(all: &'a [Upgrade], tank: &Tank, ids: &[String]) -> Vec<&'a Upgrade> {
    let mut chosen: Vec<&Upgrade> = Vec::new();
    for id in ids {
        if let Some(u) = all.iter().find(|u| u.id == *id)
            && u.fits(tank)
            && chosen.len() < SLOTS
            && chosen.iter().all(|c| c.kind != u.kind)
        {
            chosen.push(u);
        }
    }
    chosen
}

/// The tank changed by its upgrades.
pub fn equip(files: &Assets, tank: &Arc<Tank>, ids: &[String]) -> Arc<Tank> {
    let mut changed = Tank::clone(tank);
    for u in choose(&list(files), tank, ids) {
        for (effect, by) in [(u.effect, u.by), u.price] {
            *effect.of(&mut changed) *= by;
        }
    }
    Arc::new(changed)
}

/// Only those that differ.
pub fn figures(before: &Tank, after: &Tank) -> Vec<Figure> {
    let (mut before, mut after) = (before.clone(), after.clone());
    let text = |v: f32| {
        if v < 20.0 {
            format!("{v:.2}")
        } else {
            format!("{v:.0}")
        }
    };
    Effect::ALL
        .into_iter()
        .filter_map(|effect| {
            let (a, b) = (*effect.of(&mut before), *effect.of(&mut after));
            (a != b).then(|| Figure {
                name: effect.name().into(),
                before: text(a),
                after: text(b),
                better: (b > a) != effect.less_is_better(),
            })
        })
        .collect()
}
