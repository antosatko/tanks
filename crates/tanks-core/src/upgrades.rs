//! Upgrades: each gives a tank something and costs it something else. They are
//! read from `upgrades.json`; what they change is described in
//! `docs/design/formats.md`. A changed tank is a [`Tank`] like any other, so
//! the server and the player's own game work with the same one.

use std::{collections::BTreeMap, sync::Arc};

use serde::Deserialize;

use crate::{
    setup::SLOTS,
    tank::{Class, GunKind, Layer, ModuleKind, ShellKind, Tank, TankShape},
};

/// Seconds between the shots of a drum, at least; an autocannon is quicker.
const DRUM: f32 = 0.5;
/// The largest calibre of an autocannon.
const AUTOCANNON: f32 = 60.0;
/// The share of the side that skirts have to cover to be worth a thought.
const COVERED: f32 = 0.2;
/// No tank hides better than this.
const HIDDEN: f32 = 0.6;

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Upgrade {
    pub id: String,
    pub name: String,
    /// One sentence.
    pub about: String,
    /// A tank carries one upgrade of a kind, so that the same gain never adds up.
    pub kind: Kind,
    /// None fits every tank.
    #[serde(default)]
    pub needs: Option<Need>,
    /// The classes whose bots like it best.
    pub suits: Vec<Class>,
    pub effects: BTreeMap<Effect, f32>,
}

#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Eq, PartialOrd, Ord, Hash)]
#[serde(rename_all = "kebab-case")]
pub enum Kind {
    Engine,
    Running,
    Hiding,
    Sight,
    Aim,
    Loading,
    Crew,
    Armour,
    Weapon,
}

impl Kind {
    pub fn name(self) -> &'static str {
        match self {
            Self::Engine => "Engine",
            Self::Running => "Running gear",
            Self::Hiding => "Hiding",
            Self::Sight => "Sight",
            Self::Aim => "Aim",
            Self::Loading => "Loading",
            Self::Crew => "Crew",
            Self::Armour => "Armour",
            Self::Weapon => "Weapon",
        }
    }
}

/// What a tank must have. Upgrades for a weapon change that weapon only.
#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "kebab-case")]
pub enum Need {
    Tracks,
    Wheels,
    Light,
    Heavy,
    Artillery,
    /// A main gun that does not turn all the way round.
    Casemate,
    /// Plates in front of the armour on a good part of the side.
    Skirts,
    /// The main gun is a cannon.
    Cannon,
    /// The main gun is a cannon that fires a few rounds before it loads.
    Autoloader,
    Autocannon,
    MachineGuns,
    Flamethrower,
    Rockets,
    /// The main gun has high explosive shells.
    He,
}

impl Need {
    /// Completes "Only for ...".
    pub fn words(self) -> &'static str {
        match self {
            Self::Tracks => "tanks on tracks",
            Self::Wheels => "wheeled tanks",
            Self::Light => "light tanks",
            Self::Heavy => "heavy tanks",
            Self::Artillery => "artillery",
            Self::Casemate => "tanks whose gun does not turn all round",
            Self::Skirts => "tanks with skirts",
            Self::Cannon => "tanks with a cannon",
            Self::Autoloader => "autoloaders",
            Self::Autocannon => "autocannons",
            Self::MachineGuns => "tanks with machine guns",
            Self::Flamethrower => "flamethrowers",
            Self::Rockets => "tanks with rockets",
            Self::He => "guns with high explosive shells",
        }
    }

    /// Whether this is about a weapon, and then about this gun.
    fn weapon(self, tank: &Tank, gun: usize) -> Option<bool> {
        let (shape, stats) = (&tank.shape.guns[gun], &tank.stats.guns[gun]);
        let cannon = shape.kind == GunKind::Cannon;
        Some(match self {
            Self::Autoloader => {
                tank.is_main(gun) && cannon && stats.burst > 1 && stats.burst_gap >= DRUM
            }
            Self::Autocannon => {
                cannon && stats.burst > 2 && stats.burst_gap < DRUM && shape.caliber <= AUTOCANNON
            }
            Self::MachineGuns => {
                matches!(shape.kind, GunKind::Lmg | GunKind::Mmg | GunKind::Hmg)
            }
            Self::Flamethrower => shape.kind == GunKind::Flame,
            Self::Rockets => shape.kind == GunKind::Rocket,
            Self::He => {
                tank.is_main(gun) && cannon && stats.shells.iter().any(|s| s.kind == ShellKind::He)
            }
            _ => return None,
        })
    }

    fn met(self, tank: &Tank) -> bool {
        let shape = &tank.shape;
        match self {
            Self::Tracks => !shape.tracks.wheeled(),
            Self::Wheels => shape.tracks.wheeled(),
            Self::Light => tank.stats.class == Class::Light && !shape.tracks.wheeled(),
            Self::Heavy => tank.stats.class == Class::Heavy,
            Self::Artillery => tank.stats.class == Class::Spg,
            Self::Casemate => arc(shape) < 359.0,
            Self::Skirts => covered(shape) >= COVERED,
            Self::Cannon => shape.guns[0].kind == GunKind::Cannon,
            _ => (0..shape.guns.len()).any(|g| self.weapon(tank, g) == Some(true)),
        }
    }
}

/// How far the main gun turns with all it stands on, in degrees.
fn arc(shape: &TankShape) -> f32 {
    let gun = &shape.guns[0];
    let (mut sum, mut on) = (gun.yaw[1] - gun.yaw[0], gun.turret);
    while on >= 0 {
        let turret = &shape.turrets[on as usize];
        (sum, on) = (sum + turret.yaw[1] - turret.yaw[0], turret.parent);
    }
    sum
}

/// The share of the tank's side that has another plate in front of it.
fn covered(shape: &TankShape) -> f32 {
    let mut area = 0.0;
    for plates in shape.armor.iter().filter(|p| p.layer == Layer::Spaced) {
        for (a, b, c, thick) in &plates.tris {
            let at = |i: &u32| plates.points.get(*i as usize).copied().unwrap_or_default();
            if *thick >= 4.0 {
                area += (at(b) - at(a)).cross(at(c) - at(a)).x.abs() / 2.0;
            }
        }
    }
    let size = shape.bounds.max - shape.bounds.min;
    // Each side shows once, as a front and a back.
    area / 2.0 / (size.y * size.z).max(0.1)
}

/// What an upgrade changes. The number multiplies it, unless said otherwise.
#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Eq, PartialOrd, Ord)]
#[serde(rename_all = "kebab-case")]
pub enum Effect {
    Hp,
    Skirts,
    Mass,
    Power,
    Speed,
    Reverse,
    HullTurn,
    TurretTurn,
    /// What wheels lose to soft ground.
    SoftGround,
    ViewStill,
    ViewMoving,
    HideStill,
    HideMoving,
    HideFired,
    /// How long a shot gives the tank away.
    Flash,
    /// Adds rounds to a drum, which takes longer to fill in proportion.
    Drum,
    /// Rounds a machine gun fires before it pauses. The pause stays.
    Belt,
    Reload,
    AimTime,
    Dispersion,
    /// How much driving and turning widen the aim.
    Steady,
    GunTurn,
    /// Adds degrees to each side.
    Traverse,
    Pen,
    Damage,
    Velocity,
    Radius,
    /// The chance that a flame sets a tank on fire.
    Kindle,
    Ammo,
    EngineHp,
    TracksHp,
    RackHp,
    /// The time the crew takes to mend modules; tracks count for both.
    Mend,
    TrackMend,
    /// Adds to the share up to which modules are mended.
    MendTo,
    /// Not a number: the ammunition no longer blows up the tank.
    BlowOut,
    RamDeals,
    RamTakes,
}

impl Effect {
    fn adds(self) -> bool {
        matches!(
            self,
            Self::Drum | Self::Traverse | Self::MendTo | Self::BlowOut
        )
    }

    fn name(self) -> &'static str {
        match self {
            Self::Hp => "Health",
            Self::Skirts => "Skirt thickness",
            Self::Mass => "Weight",
            Self::Power => "Engine power",
            Self::Speed => "Top speed",
            Self::Reverse => "Reverse speed",
            Self::HullTurn => "Hull turning",
            Self::TurretTurn => "Turret turning",
            Self::SoftGround => "Lost to soft ground",
            Self::ViewStill => "View range standing",
            Self::ViewMoving => "View range moving",
            Self::HideStill => "Camouflage standing",
            Self::HideMoving => "Camouflage moving",
            Self::HideFired => "Camouflage after a shot",
            Self::Flash => "Time a shot gives away",
            Self::Drum => "Rounds in the drum",
            Self::Belt => "Rounds in a belt",
            Self::Reload => "Loading time",
            Self::AimTime => "Aiming time",
            Self::Dispersion => "Spread",
            Self::Steady => "Spread from moving",
            Self::GunTurn => "Gun laying",
            Self::Traverse => "Gun traverse to each side",
            Self::Pen => "Penetration",
            Self::Damage => "Damage",
            Self::Velocity => "Shell speed",
            Self::Radius => "Blast radius",
            Self::Kindle => "Chance of fire",
            Self::Ammo => "Ammunition",
            Self::EngineHp => "Engine health",
            Self::TracksHp => "Track health",
            Self::RackHp => "Ammunition rack health",
            Self::Mend => "Repair time",
            Self::TrackMend => "Track repair time",
            Self::MendTo => "Modules mended up to",
            Self::BlowOut => "The ammunition rack no longer blows up the tank",
            Self::RamDeals => "Ramming damage dealt",
            Self::RamTakes => "Ramming damage taken",
        }
    }

    fn less_is_better(self) -> bool {
        matches!(
            self,
            Self::Mass
                | Self::SoftGround
                | Self::Flash
                | Self::Reload
                | Self::AimTime
                | Self::Dispersion
                | Self::Steady
                | Self::Mend
                | Self::TrackMend
                | Self::RamTakes
        )
    }
}

/// One thing an upgrade gives or costs, for the interface: "Engine power +20%".
#[derive(Clone, Debug, PartialEq)]
pub struct Change {
    pub name: &'static str,
    /// Empty if the name says it all.
    pub amount: String,
    pub good: bool,
}

/// What an upgrade changes beyond the ordinary stats. All as it was at 1, except
/// where another number stands.
#[derive(Clone, Debug, PartialEq)]
pub struct Perks {
    pub skirts: f32,
    pub soft_ground: f32,
    pub view_still: f32,
    pub view_moving: f32,
    pub flash: f32,
    pub steady: f32,
    pub kindle: f32,
    pub mend: f32,
    pub track_mend: f32,
    /// The share of its health up to which a module is mended.
    pub mend_to: f32,
    pub blow_out: bool,
    pub ram_deals: f32,
    pub ram_takes: f32,
}

impl Default for Perks {
    fn default() -> Self {
        Self {
            skirts: 1.0,
            soft_ground: 1.0,
            view_still: 1.0,
            view_moving: 1.0,
            flash: 1.0,
            steady: 1.0,
            kindle: 1.0,
            mend: 1.0,
            track_mend: 1.0,
            mend_to: 0.5,
            blow_out: false,
            ram_deals: 1.0,
            ram_takes: 1.0,
        }
    }
}

impl Upgrade {
    pub fn fits(&self, tank: &Tank) -> bool {
        self.needs.is_none_or(|n| n.met(tank.stock()))
    }

    /// Gains first, then costs.
    pub fn changes(&self) -> Vec<Change> {
        let mut all: Vec<Change> = self
            .effects
            .iter()
            .map(|(effect, by)| {
                let amount = match effect {
                    Effect::BlowOut => String::new(),
                    Effect::Drum => format!("{by:+.0}"),
                    Effect::Traverse => format!("{by:+.0}°"),
                    Effect::MendTo => {
                        format!("{:.0}%", 100.0 * (Perks::default().mend_to + by).min(1.0))
                    }
                    _ => format!("{:+.0}%", 100.0 * (by - 1.0)),
                };
                let more = if effect.adds() { *by > 0.0 } else { *by > 1.0 };
                Change {
                    name: effect.name(),
                    amount,
                    good: more != effect.less_is_better(),
                }
            })
            .collect();
        all.sort_by_key(|c| !c.good);
        all
    }

    pub fn gains(&self) -> Vec<Change> {
        self.changes().into_iter().filter(|c| c.good).collect()
    }

    pub fn costs(&self) -> Vec<Change> {
        self.changes().into_iter().filter(|c| !c.good).collect()
    }

    pub(crate) fn check(&self) -> Result<(), String> {
        let bad = self
            .effects
            .iter()
            .find(|(e, v)| !v.is_finite() || !e.adds() && !(0.1..=10.0).contains(*v));
        match bad {
            Some((e, v)) => Err(format!("{}: {v} is no good for {e:?}", self.id)),
            None => Ok(()),
        }
    }

    /// Whether it changes this gun, and which of its shells.
    fn aims_at(&self, tank: &Tank, gun: usize) -> bool {
        let weapon = self.needs.and_then(|n| n.weapon(tank, gun));
        weapon.unwrap_or_else(|| tank.is_main(gun))
    }

    fn loads(&self, shell: ShellKind) -> bool {
        match self.needs {
            Some(Need::He) => shell == ShellKind::He,
            Some(Need::Autocannon) => {
                matches!(shell, ShellKind::Ap | ShellKind::Apcr | ShellKind::Aphe)
            }
            _ => true,
        }
    }

    fn change(&self, tank: &mut Tank, stock: &Tank) {
        let by = |e: Effect| self.effects.get(&e).copied().unwrap_or(1.0);
        let add = |e: Effect| self.effects.get(&e).copied().unwrap_or(0.0);

        tank.shape.mass *= by(Effect::Mass);
        let skirts = by(Effect::Skirts);
        for plates in &mut tank.shape.armor {
            if skirts != 1.0 && plates.layer == Layer::Spaced {
                plates.tris.iter_mut().for_each(|t| t.3 *= skirts);
            }
        }
        let wider = add(Effect::Traverse);
        if wider != 0.0 {
            // On whatever turns the main gun: itself, or a turret with limits.
            let on = tank.shape.guns[0].turret;
            let gun = &mut tank.shape.guns[0].yaw;
            let yaw = match usize::try_from(on) {
                Ok(on) if gun[1] - gun[0] < 1.0 => &mut tank.shape.turrets[on].yaw,
                _ => gun,
            };
            *yaw = [yaw[0] - wider, yaw[1] + wider];
        }

        let s = &mut tank.stats;
        s.hp = (s.hp * by(Effect::Hp)).round();
        s.power *= by(Effect::Power);
        s.speed *= by(Effect::Speed);
        s.reverse *= by(Effect::Reverse);
        s.hull_turn *= by(Effect::HullTurn);
        s.turret_turn *= by(Effect::TurretTurn);
        let c = &mut s.concealment;
        for (hide, effect) in [
            (&mut c.still, Effect::HideStill),
            (&mut c.moving, Effect::HideMoving),
            (&mut c.fired, Effect::HideFired),
        ] {
            *hide = (*hide * by(effect)).min(HIDDEN.max(*hide));
        }
        for (kind, effect) in [
            (ModuleKind::Engine, Effect::EngineHp),
            (ModuleKind::TrackL, Effect::TracksHp),
            (ModuleKind::TrackR, Effect::TracksHp),
            (ModuleKind::Ammo, Effect::RackHp),
        ] {
            if let Some(hp) = s.modules.get_mut(&kind) {
                *hp *= by(effect);
            }
        }

        for (i, gun) in s.guns.iter_mut().enumerate() {
            if !self.aims_at(stock, i) {
                continue;
            }
            let had = gun.burst.max(1);
            let drum = had + add(Effect::Drum).max(0.0) as u32;
            let load = gun.reload - gun.burst_gap * (had - 1) as f32;
            if drum != had {
                gun.reload = load * drum as f32 / had as f32 + gun.burst_gap * (drum - 1) as f32;
                gun.burst = drum;
            }
            let belt = by(Effect::Belt);
            if belt != 1.0 {
                gun.burst = (had as f32 * belt).round() as u32;
                gun.reload = load + gun.burst_gap * (gun.burst - 1) as f32;
            }
            gun.reload *= by(Effect::Reload);
            gun.aim_time *= by(Effect::AimTime);
            gun.dispersion *= by(Effect::Dispersion);
            gun.gun_turn *= by(Effect::GunTurn);
            gun.ammo = (gun.ammo as f32 * by(Effect::Ammo)).round().max(1.0) as u32;
            for shell in gun.shells.iter_mut().filter(|s| self.loads(s.kind)) {
                shell.pen = shell.pen.map(|p| p * by(Effect::Pen));
                shell.damage *= by(Effect::Damage);
                shell.velocity *= by(Effect::Velocity);
                shell.radius *= by(Effect::Radius);
            }
        }

        let p = &mut tank.perks;
        p.skirts *= skirts;
        p.soft_ground *= by(Effect::SoftGround);
        p.view_still *= by(Effect::ViewStill);
        p.view_moving *= by(Effect::ViewMoving);
        p.flash *= by(Effect::Flash);
        p.steady *= by(Effect::Steady);
        p.kindle *= by(Effect::Kindle);
        p.mend *= by(Effect::Mend);
        p.track_mend *= by(Effect::TrackMend);
        p.mend_to = (p.mend_to + add(Effect::MendTo)).min(1.0);
        p.blow_out |= add(Effect::BlowOut) > 0.0;
        p.ram_deals *= by(Effect::RamDeals);
        p.ram_takes *= by(Effect::RamTakes);
        tank.upgrades.push(self.id.clone());
    }
}

/// Those of the wanted upgrades that a tank can carry together, in their order:
/// known ones that fit, one of a kind, no more than [`SLOTS`].
pub fn choose<'a>(all: &'a [Upgrade], tank: &Tank, wanted: &[String]) -> Vec<&'a Upgrade> {
    let mut chosen: Vec<&Upgrade> = Vec::new();
    for id in wanted {
        if let Some(u) = all.iter().find(|u| u.id == *id)
            && chosen.len() < SLOTS
            && chosen.iter().all(|c| c.kind != u.kind)
            && u.fits(tank)
        {
            chosen.push(u);
        }
    }
    chosen
}

/// The tank with these upgrades instead of any it had. Those it cannot carry
/// together are left out, as in [`choose`].
pub fn apply(tank: &Arc<Tank>, upgrades: &[Upgrade]) -> Arc<Tank> {
    let stock = tank.stock.clone().unwrap_or_else(|| tank.clone());
    let wanted: Vec<String> = upgrades.iter().map(|u| u.id.clone()).collect();
    let chosen = choose(upgrades, &stock, &wanted);
    if chosen.is_empty() {
        return stock;
    }
    let mut changed = Tank::clone(&stock);
    for u in chosen {
        u.change(&mut changed, &stock);
    }
    changed.stock = Some(stock);
    Arc::new(changed)
}

/// Upgrades for a bot: up to [`SLOTS`] that fit, more often those that suit its class
/// or are made for what the tank has. `below` draws a number below the one given.
pub fn draw(all: &[Upgrade], tank: &Tank, mut below: impl FnMut(usize) -> usize) -> Vec<String> {
    let mut left: Vec<&Upgrade> = all.iter().filter(|u| u.fits(tank)).collect();
    let mut drawn = Vec::new();
    while drawn.len() < SLOTS && !left.is_empty() {
        let weight = |u: &Upgrade| match (u.suits.contains(&tank.stats.class), u.needs) {
            (true, Some(_)) => 5,
            (true, None) => 4,
            _ => 1,
        };
        let mut at = below(left.iter().map(|u| weight(u)).sum());
        let found = left.iter().find(|u| {
            let here = at < weight(u);
            at = at.saturating_sub(weight(u));
            here
        });
        let Some(u) = found.copied() else { break };
        left.retain(|other| other.kind != u.kind);
        drawn.push(u.id.clone());
    }
    drawn
}

/// One of a tank's figures without and with its upgrades.
#[derive(Clone, Debug, PartialEq)]
pub struct Figure {
    pub name: String,
    pub before: String,
    pub after: String,
    pub better: bool,
}

struct Row {
    name: String,
    value: f32,
    unit: &'static str,
    digits: usize,
    less_is_better: bool,
}

/// The figures in which two versions of one tank differ.
pub fn figures(before: &Tank, after: &Tank) -> Vec<Figure> {
    let rows = sheet(before).into_iter().zip(sheet(after));
    rows.filter_map(|(a, b)| {
        let show = |r: &Row| format!("{:.*}{}", r.digits, r.value, r.unit);
        let (old, new) = (show(&a), show(&b));
        (old != new).then(|| Figure {
            better: (b.value > a.value) != a.less_is_better,
            name: a.name,
            before: old,
            after: new,
        })
    })
    .collect()
}

fn sheet(tank: &Tank) -> Vec<Row> {
    let (s, p) = (&tank.stats, &tank.perks);
    let mut rows = Vec::new();
    let mut row = |name: &str, value: f32, unit, digits, less_is_better| {
        rows.push(Row {
            name: name.into(),
            value,
            unit,
            digits,
            less_is_better,
        });
    };
    row("Health", s.hp, "", 0, false);
    row("Weight", tank.shape.mass / 1000.0, " t", 1, true);
    row("Engine power", s.power, " kW", 0, false);
    row("Top speed", s.speed, " km/h", 0, false);
    row("Reverse speed", s.reverse, " km/h", 0, false);
    row("Hull turning", s.hull_turn, "°/s", 0, false);
    row("Turret turning", s.turret_turn, "°/s", 0, false);
    let added = (s.moving_spread.powi(2) - 1.0).max(0.0) * p.steady.powi(2);
    row(
        "Spread at top speed",
        (1.0 + added).sqrt(),
        " times",
        1,
        true,
    );
    let view = s.view_range;
    row("View range standing", view * p.view_still, " m", 0, false);
    row("View range moving", view * p.view_moving, " m", 0, false);
    let hide = s.concealment;
    row("Camouflage standing", hide.still * 100.0, "%", 0, false);
    row("Camouflage moving", hide.moving * 100.0, "%", 0, false);
    row("Camouflage after a shot", hide.fired * 100.0, "%", 0, false);
    let module = |k| s.modules.get(&k).copied().unwrap_or(0.0);
    row("Engine health", module(ModuleKind::Engine), "", 0, false);
    row("Track health", module(ModuleKind::TrackL), "", 0, false);
    let rack = module(ModuleKind::Ammo);
    row("Ammunition rack health", rack, "", 0, false);
    row(
        "Gun swings through",
        arc(&tank.shape).min(360.0),
        "°",
        0,
        false,
    );
    let mut seen: Vec<(GunKind, f32)> = Vec::new();
    for (shape, gun) in tank.shape.guns.iter().zip(&s.guns) {
        if seen.contains(&(shape.kind, shape.caliber)) {
            continue;
        }
        let of = if seen.is_empty() {
            String::new()
        } else {
            let what = match shape.kind {
                GunKind::Cannon => "gun",
                GunKind::Flame => "flamethrower",
                GunKind::Rocket => "rockets",
                _ => "machine gun",
            };
            format!(", {:.0} mm {what}", shape.caliber)
        };
        seen.push((shape.kind, shape.caliber));
        let mut row = |name: &str, value: f32, unit, digits, less| {
            row(&format!("{name}{of}"), value, unit, digits, less);
        };
        row("Loading time", gun.reload, " s", 1, true);
        row("Rounds before loading", gun.burst as f32, "", 0, false);
        row("Aiming time", gun.aim_time, " s", 1, true);
        row("Spread at 100 m", gun.dispersion, " m", 2, true);
        row("Ammunition", gun.ammo as f32, "", 0, false);
        for shell in &gun.shells {
            let kind = match shell.kind {
                ShellKind::Ap => "AP",
                ShellKind::Apcr => "APCR",
                ShellKind::Heat => "HEAT",
                ShellKind::He => "HE",
                ShellKind::Flame => "Fuel",
                ShellKind::Aphe => "APHE",
                ShellKind::Hesh => "HESH",
            };
            row(
                &format!("{kind} penetration"),
                shell.pen[0],
                " mm",
                0,
                false,
            );
            row(&format!("{kind} damage"), shell.damage, "", 0, false);
            row(&format!("{kind} speed"), shell.velocity, " m/s", 0, false);
            row(
                &format!("{kind} blast radius"),
                shell.radius,
                " m",
                1,
                false,
            );
        }
    }
    rows
}
