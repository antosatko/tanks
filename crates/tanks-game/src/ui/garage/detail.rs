//! What a player wants to know of the tank on show: a few bars, how to play
//! it, its shells, and all figures for those who ask.

use bevy::prelude::*;
use tanks_core::{Class, GunKind, ShellKind, Tank};

use super::{Garage, Ratings, list, offer, ratings::damage, tiers};
use crate::{
    account::Account,
    deeds::Deed,
    session::Session,
    ui::{Act, lobby::roman, rules::Rule, theme::*, tips},
};

type Scenes = Vec<Box<dyn Scene>>;

pub fn scenes(
    tank: &Tank,
    session: &Session,
    garage: &Garage,
    ratings: &Ratings,
    account: &Account,
) -> Scenes {
    let (tier, class) = (tank.shape.tier, tank.stats.class);
    let mut all: Scenes = Vec::new();
    let tip = list::about(class);
    all.push(Box::new(bsn! {
        Node { column_gap: px(16) }
        Children [
            @tips::term(format!("Tier {}", roman(tier)), 16.0, INK, tips::TIER)
            --
            @tips::term(list::class(class), 16.0, INK, tip)
        ]
    }));
    if !account.owns(&tank.shape.id) {
        all.extend(offer::scenes(tank, session, account, garage.tries(session)));
    } else if let Some(lobby) = garage.bound(session)
        && garage.misfit(tank, lobby).is_some()
    {
        let odd = tank.special && !lobby.rules.special;
        let why = if odd {
            "A special tank, and the match rules do not allow those.".to_string()
        } else {
            format!(
                "Not for the next match: that takes {}. Pick a tank that is not dimmed.",
                tiers(lobby)
            )
        };
        all.push(Box::new(words(why, 15.0, BAD)));
        if session.admin && odd {
            let act = Act::Change(Rule::Special, 1);
            all.push(Box::new(small("Allow special tanks", act, false)));
        } else if session.admin {
            let text = format!("Make it a tier {} match", roman(tier));
            all.push(Box::new(small(text, Act::MatchTier(tier), false)));
        }
    }
    bars(tank, ratings, &mut all);
    all.push(Box::new(words("How to play it", 15.0, ACCENT)));
    all.push(Box::new(words(advice(class), 15.0, INK)));
    all.push(Box::new(words("Its shells", 15.0, ACCENT)));
    for s in &tank.stats.guns[0].shells {
        let (name, tip) = (shell(s.kind), shell_tip(s.kind));
        let (pen, hurt) = (
            format!("{:.0} mm", s.pen[0]),
            format!("{:.0} damage", s.damage),
        );
        all.push(Box::new(bsn! {
            Node { align_items: AlignItems::Center }
            Children [
                Node { width: px(82) }
                Children [ @tips::term(name, 15.0, INK, tip) ]
                --
                Node { width: px(98) }
                Children [ @tips::term(pen, 15.0, INK, tips::PIERCE) ]
                --
                @words(hurt, 15.0, INK)
            ]
        }));
    }
    if let Some(deed) = account.deed(&tank.shape.id) {
        record(deed, &mut all);
    }
    let text = if garage.exact {
        "Hide the exact figures"
    } else {
        "Show the exact figures"
    };
    all.push(Box::new(bsn! {
        @small(text, Act::Exact, garage.exact)
        Node { align_self: AlignSelf::FlexStart }
    }));
    if garage.exact {
        for (what, value) in figures(tank) {
            all.push(Box::new(bsn! {
                Node { column_gap: px(8) }
                Children [
                    Node { width: px(130), flex_shrink: 0.0 }
                    Children [ @words(what, 14.0, QUIET) ]
                    --
                    @words(value, 14.0, INK)
                ]
            }));
        }
    }
    all
}

/// What the player has done with it.
fn record(deed: &Deed, all: &mut Scenes) {
    all.push(Box::new(words("Your record with it", 15.0, ACCENT)));
    let n = deed.battles.max(1);
    let lines = [
        format!(
            "{} battles, {:.0}% won, {:.0}% survived",
            deed.battles,
            100.0 * deed.wins as f32 / n as f32,
            100.0 * deed.survived as f32 / n as f32
        ),
        format!(
            "Damage: {:.0} on average, {:.0} at best",
            deed.damage / f64::from(n),
            deed.best_damage
        ),
        format!("Kills: {}, at best {}", deed.kills, deed.best_kills),
    ];
    for line in lines {
        all.push(Box::new(words(line, 15.0, INK)));
    }
    if deed.marks() > 0 {
        let text = format!("Marks on the gun: {} of 3", deed.marks());
        all.push(Box::new(tips::term(text, 15.0, GOOD, tips::MARKS)));
    }
    for (medal, count) in &deed.medals {
        let text = format!("{} x{count}", medal.name());
        all.push(Box::new(tips::term(text, 15.0, ACCENT, medal.about())));
    }
}

fn bars(tank: &Tank, ratings: &Ratings, all: &mut Scenes) {
    let Some((own, shares)) = ratings.of(&tank.shape.id) else {
        return;
    };
    let (minute, _) = damage(tank);
    let rows = [
        ("Health", tips::HEALTH, format!("{:.0}", own[0])),
        ("Armour", tips::ARMOUR, format!("{:.0} mm", own[1])),
        ("Firepower", tips::FIREPOWER, format!("{minute:.0} a min")),
        ("Speed", tips::SPEED, format!("{:.0} km/h", own[3])),
        ("View", tips::VIEW, format!("{:.0} m", own[4])),
        ("Hiding", tips::HIDING, format!("{:.0}%", own[5])),
    ];
    for ((name, tip, value), share) in rows.into_iter().zip(shares) {
        let color = if share > 0.62 {
            GOOD
        } else if share < 0.38 {
            BAD
        } else {
            ACCENT
        };
        // Even the least of a tier shows that there is a bar.
        let long = 5.0 + share * 95.0;
        all.push(Box::new(bsn! {
            Node { align_items: AlignItems::Center, column_gap: px(8) }
            Children [
                Node { width: px(86), flex_shrink: 0.0 }
                Children [ @tips::term(name, 15.0, INK, tip) ]
                --
                Node { flex_grow: 1.0, height: px(9) }
                BackgroundColor(HOLLOW)
                Children [
                    Node { width: percent(long), height: percent(100) }
                    BackgroundColor(color)
                    --
                    Node {
                        position_type: PositionType::Absolute,
                        left: percent(52.5),
                        top: px(-3),
                        width: px(2),
                        height: px(15),
                    }
                    BackgroundColor(INK)
                ]
                --
                Node { width: px(76), flex_shrink: 0.0 }
                Children [ @words(value, 15.0, INK) ]
            ]
        }));
    }
    let note = format!(
        "The white mark is the average of tier {}.",
        roman(tank.shape.tier)
    );
    all.push(Box::new(words(note, 13.0, QUIET)));
}

fn advice(class: Class) -> &'static str {
    match class {
        Class::Light => {
            "Drive ahead, find the enemies for your team, and shoot them in the side. Do not stay in the open."
        }
        Class::Medium => {
            "Go where you are needed. Fire, take cover while you load, and work round to the enemy's side."
        }
        Class::Heavy => {
            "Lead the attack. Keep your front to the enemy and slightly turned, and stay near a wall."
        }
        Class::Td => {
            "Wait far back, 15 m or more behind a bush, and let the enemy come. Move after a few shots."
        }
        Class::Spg => {
            "Stay far behind the others. Aim at tanks that stand still, and fire high explosive."
        }
    }
}

fn figures(tank: &Tank) -> Vec<(String, String)> {
    let (shape, stats) = (&tank.shape, &tank.stats);
    let mut all: Vec<(String, String)> = Vec::new();
    let mut add = |what: &str, value: String| all.push((what.into(), value));
    let tonnes = shape.mass / 1000.0;
    add("Mass", format!("{tonnes:.1} t"));
    add(
        "Engine",
        format!(
            "{:.0} hp, {:.0} per tonne",
            stats.power * 1.36,
            stats.power * 1.36 / tonnes
        ),
    );
    add(
        "Speed",
        format!("{:.0} km/h, {:.0} backwards", stats.speed, stats.reverse),
    );
    add(
        "Turning",
        format!(
            "hull {:.0}, turret {:.0} °/s",
            stats.hull_turn, stats.turret_turn
        ),
    );
    add(
        "Spread at top speed",
        format!("{:.1} times wider", stats.moving_spread),
    );
    let c = &stats.concealment;
    let share = |v: f32| (v * 100.0).round();
    add(
        "Hiding",
        format!(
            "{}% still, {}% moving, {}% firing",
            share(c.still),
            share(c.moving),
            share(c.fired)
        ),
    );
    let mut machine_guns = 0;
    for (gun, stats) in shape.guns.iter().zip(&stats.guns) {
        if gun.kind != GunKind::Cannon && gun.caliber < 20.0 && !std::ptr::eq(gun, &shape.guns[0]) {
            machine_guns += 1;
            continue;
        }
        let what = match gun.kind {
            GunKind::Flame => "flamethrower",
            GunKind::Rocket => "rockets",
            _ => "rounds",
        };
        if gun.kind == GunKind::Flame {
            add(
                "Gun",
                format!("{what}, reaches {:.0} m", tanks_sim::gunnery::FLAME),
            );
        } else {
            add(
                "Gun",
                format!("{:.0} mm, {} {what}", gun.caliber, stats.ammo),
            );
        }
        // The cycle holds the pauses between the shots; what follows is loading.
        let loading = stats.reload - stats.burst_gap * stats.burst.saturating_sub(1) as f32;
        let clip = match stats.burst {
            0 | 1 => String::new(),
            n => format!(", {n} shots {:.1} s apart", stats.burst_gap),
        };
        add("  Reload", format!("{loading:.1} s{clip}"));
        add("  Aiming", format!("{:.1} s", stats.aim_time));
        add("  Spread at 100 m", format!("{:.2} m", stats.dispersion));
        for s in &stats.shells {
            let far = format!("{:.0} mm at 500 m, {:.0} m/s", s.pen[1], s.velocity);
            add(&format!("  {}", shell(s.kind)), far);
        }
    }
    if machine_guns > 0 {
        add("Machine guns", machine_guns.to_string());
    }
    all
}

pub fn shell(kind: ShellKind) -> &'static str {
    match kind {
        ShellKind::Ap => "AP",
        ShellKind::Apcr => "APCR",
        ShellKind::Heat => "HEAT",
        ShellKind::He => "HE",
        ShellKind::Flame => "Flame",
        ShellKind::Aphe => "APHE",
        ShellKind::Hesh => "HESH",
    }
}

fn shell_tip(kind: ShellKind) -> &'static str {
    match kind {
        ShellKind::Ap => tips::AP,
        ShellKind::Apcr => tips::APCR,
        ShellKind::Heat => tips::HEAT,
        ShellKind::He => tips::HE,
        ShellKind::Flame => tips::FLAME,
        ShellKind::Aphe => tips::APHE,
        ShellKind::Hesh => tips::HESH,
    }
}
