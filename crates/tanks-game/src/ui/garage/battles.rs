//! The last battles: what came of each, and every shell of the main guns that the
//! player fired or had to take, each of which can be seen on the tank it struck.

use bevy::prelude::*;
use tanks_core::{Assets as Files, ModuleKind, Tank, TankShape, economy::Progress};
use tanks_sim::{Hit, record::Shot};

use super::{Review, detail::shell, medals, offer, views::Struck};
use crate::{
    account::number,
    history::Past,
    ui::{Act, report, theme::*, tips},
};

type Scenes = Vec<Box<dyn Scene>>;

fn tank<'a>(past: &Past, files: &'a Files, seat: u8) -> Option<&'a Tank> {
    Some(files.tank(&past.seats.get(seat as usize)?.tank)?)
}

fn name(past: &Past, files: &Files, seat: u8) -> String {
    tank(past, files, seat).map_or_else(|| "?".into(), |t| t.shape.name.clone())
}

/// The tank's name and who drove it.
fn who(past: &Past, files: &Files, seat: u8) -> String {
    let driver = past.seats.get(seat as usize).map_or("?", |s| &s.name);
    format!("{} ({driver})", name(past, files, seat))
}

/// How a shot is shown on the tank it struck, unless it struck none.
pub fn struck(past: &Past, shot: usize) -> Option<Struck> {
    let shot = past.report.shells.get(shot)?;
    let (strike, seat) = (
        shot.strike.as_ref()?,
        past.seats.get(shot.target? as usize)?,
    );
    Some(Struck {
        tank: seat.tank.clone(),
        upgrades: seat.upgrades.clone(),
        look: None,
        turrets: strike.turrets.clone(),
        guns: strike.guns.clone(),
        at: strike.at,
        way: strike.way,
        kind: shot.kind,
        caliber: shot.caliber,
        pen: shot.pen,
        pierced: shot.hit == Some(Hit::Pierced),
    })
}

pub fn none() -> Scenes {
    vec![Box::new(bsn! {
        Node {
            flex_direction: FlexDirection::Column,
            align_items: AlignItems::Center,
            row_gap: px(10),
            padding: UiRect::top(px(140)),
        }
        Children [
            @words("No battles yet", 30.0, ACCENT)
            --
            @words("After a battle you find here what it brought, and every shot that you fired or took.", 17.0, QUIET)
        ]
    })]
}

fn outcome(past: &Past) -> (&'static str, Color) {
    match past.winner {
        Some(t) if t == past.team => ("Victory", GOOD),
        Some(_) => ("Defeat", BAD),
        None => ("Draw", ACCENT),
    }
}

/// From one battle to the next, and between its two pages.
fn ways(review: Review, count: usize) -> Box<dyn Scene> {
    let text = format!("{} of {count}", review.battle + 1);
    let newer = when(
        review.battle > 0,
        bsn_list! { @small("Newer", Act::Past(review.battle.saturating_sub(1)), false) },
    );
    let older = when(
        review.battle + 1 < count,
        bsn_list! { @small("Older", Act::Past(review.battle + 1), false) },
    );
    Box::new(bsn! {
        Node { align_items: AlignItems::Center, column_gap: px(6), flex_shrink: 0.0 }
        Children [
            @button("Summary", Act::Shots(false), !review.shots)
            --
            @button("Shots", Act::Shots(true), review.shots)
            --
            Node { width: px(8) }
            --
            @words(text, 14.0, QUIET)
            --
            {newer}
            --
            {older}
        ]
    })
}

fn clock(seconds: f32) -> String {
    let s = seconds.max(0.0) as u32;
    format!("{}:{:02}", s / 60, s % 60)
}

pub fn summary(past: &Past, files: &Files, review: Review, count: usize) -> Scenes {
    let (title, color) = outcome(past);
    let own = name(past, files, past.you as u8);
    let line = format!(
        "{own} on {}, {} min",
        capital(&past.map),
        clock(past.seconds)
    );
    let symbol = if color == GOOD { "victory" } else { "defeat" };
    let head = bsn! {
        Node { align_items: AlignItems::Center, column_gap: px(16), padding: UiRect::axes(px(10), px(2)) }
        Children [
            @icon(symbol, Vec2::splat(40.0), color)
            --
            @words(title, 40.0, color)
            --
            Node { flex_direction: FlexDirection::Column }
            Children [ @words(past.why.clone(), 17.0, INK) -- @words(line, 15.0, QUIET) ]
            --
            Node { flex_grow: 1.0 }
            --
            {vec![ways(review, count)]}
        ]
    };
    let parts: Scenes = vec![earned(past), praise(past), numbers(past)];
    let (friends, enemies) = (team(past, files, true), team(past, files, false));
    let blows = report::page(past, files);
    vec![
        Box::new(head),
        Box::new(bsn! {
            Node { column_gap: px(10), align_items: AlignItems::Stretch, flex_shrink: 0.0 }
            Children [ {parts} ]
        }),
        Box::new(bsn! {
            Node { column_gap: px(10), flex_shrink: 0.0 }
            Children [ {vec![friends, enemies]} ]
        }),
        blows,
    ]
}

fn earned(past: &Past) -> Box<dyn Scene> {
    let latest = &past.latest;
    let contents: Scenes = if past.trial {
        vec![Box::new(words("A test battle earns nothing.", 17.0, QUIET))]
    } else {
        let silver = format!("+{} silver", number(latest.silver));
        let experience = format!("+{} experience for the tank", number(latest.experience));
        let mut all: Scenes = vec![
            Box::new(figure("silver", silver, 20.0, INK)),
            Box::new(figure("experience", experience, 20.0, INK)),
        ];
        if latest.tokens > 0 {
            let text = format!("+{} tokens", latest.tokens);
            all.push(Box::new(figure("token", text, 20.0, GOOD)));
        }
        if latest.fare > 0 {
            let text = format!("-{} tokens for this special tank", latest.fare);
            all.push(Box::new(figure("token", text, 15.0, QUIET)));
        }
        let progress = Progress {
            experience: latest.after,
            whole: latest.whole,
        };
        all.push(offer::course(progress, Some(latest.before)));
        all.push(Box::new(words(offer::next(progress), 14.0, QUIET)));
        all
    };
    Box::new(bsn! {
        @panel("Earned", bsn_list! { {contents} })
        Node { width: px(370) }
    })
}

fn praise(past: &Past) -> Box<dyn Scene> {
    let latest = &past.latest;
    let cards = latest.medals.iter().map(|m| -> Box<dyn Scene> {
        let medal = *m;
        Box::new(bsn! {
            Node { width: px(96), flex_direction: FlexDirection::Column, align_items: AlignItems::Center }
            bevy::picking::hover::Hovered(false)
            tips::Tip({medal.about()})
            Children [
                @medals::picture(medal, 72.0, true)
                --
                @words(medal.name(), 13.0, INK)
                template(|_| Ok(TextLayout::justify(Justify::Center)))
                --
                @words(medals::tokens(medal), 13.0, GOOD)
            ]
        })
    });
    let cards: Scenes = cards.collect();
    let none = when(
        latest.medals.is_empty(),
        bsn_list! { @words("None this time.", 15.0, QUIET) },
    );
    let news = when(
        !latest.news.is_empty(),
        bsn_list! { @words(format!("With this tank, {}", latest.news.join(", ")), 14.0, GOOD) },
    );
    Box::new(bsn! {
        @panel("Medals", bsn_list! {
            {none}
            --
            Node { flex_wrap: FlexWrap::Wrap, column_gap: px(6), row_gap: px(4) }
            Children [ {cards} ]
            --
            {news}
        })
        Node { flex_grow: 1.0, flex_basis: px(0) }
    })
}

fn numbers(past: &Past) -> Box<dyn Scene> {
    let report = &past.report;
    let share = |part: u32, of: u32| match of {
        0 => String::new(),
        _ => format!(" ({:.0}%)", 100.0 * part as f32 / of as f32),
    };
    let mut rows: Vec<(&'static str, String)> = Vec::new();
    if let Some(own) = past.scores.get(past.you) {
        let better = past.scores.iter().filter(|s| s.damage > own.damage).count();
        let place = format!("{:.0}, place {}", own.damage, better + 1);
        rows.push(("Damage done", place));
        rows.push(("Destroyed", own.kills.to_string()));
        rows.push(("Blocked", format!("{:.0}", own.blocked)));
        rows.push(("By your spotting", format!("{:.0}", own.spotted)));
    }
    rows.push(("Shots", report.shots.to_string()));
    let hits = format!("{}{}", report.hits, share(report.hits, report.shots));
    rows.push(("Hits", hits));
    let through = share(report.pierced, report.hits);
    rows.push(("Went through", format!("{}{through}", report.pierced)));
    rows.push(("Health lost", format!("{:.0}", report.taken)));
    let rows: Scenes = rows.into_iter().map(|(n, v)| fact(n, v, INK)).collect();
    Box::new(bsn! {
        @panel("Your battle", bsn_list! { {rows} })
        Node { width: px(290), row_gap: px(1) }
    })
}

fn fact(name: &'static str, value: String, color: Color) -> Box<dyn Scene> {
    Box::new(bsn! {
        Node { column_gap: px(8), flex_shrink: 0.0 }
        Children [
            Node { width: px(128), flex_shrink: 0.0 }
            Children [ @words(name, 15.0, QUIET) ]
            --
            @words(value, 15.0, color)
        ]
    })
}

fn team(past: &Past, files: &Files, friends: bool) -> Box<dyn Scene> {
    let on = |i: &usize| (past.seats[*i].team == past.team) == friends;
    let mut order: Vec<usize> = (0..past.seats.len().min(past.scores.len()))
        .filter(on)
        .collect();
    order.sort_by(|a, b| past.scores[*b].damage.total_cmp(&past.scores[*a].damage));
    let mut rows: Scenes = vec![score_row(
        ["Player", "Tank", "Damage", "Kills", "Blocked", "Spotted"].map(String::from),
        QUIET,
    )];
    for i in order {
        let (seat, score) = (&past.seats[i], &past.scores[i]);
        let color = match (i == past.you, score.alive) {
            (true, _) => ACCENT,
            (_, true) => INK,
            _ => QUIET.with_alpha(0.75),
        };
        let cells = [
            seat.name.clone(),
            name(past, files, i as u8),
            format!("{:.0}", score.damage),
            score.kills.to_string(),
            format!("{:.0}", score.blocked),
            format!("{:.0}", score.spotted),
        ];
        rows.push(score_row(cells, color));
    }
    let title = if friends {
        "Your team (dimmed: destroyed)"
    } else {
        "Enemies"
    };
    Box::new(bsn! {
        @panel(title, bsn_list! { {rows} })
        Node { flex_grow: 1.0, flex_basis: px(0), row_gap: px(1) }
    })
}

fn score_row(cells: [String; 6], color: Color) -> Box<dyn Scene> {
    let widths = [130.0, 200.0, 62.0, 40.0, 62.0, 62.0];
    let cells = cells.into_iter().zip(widths);
    let cells = cells.map(|(text, width)| -> Box<dyn Scene> {
        Box::new(bsn! {
            Node { width: px(width), overflow: Overflow::clip(), flex_shrink: 0.0 }
            Pickable::IGNORE
            Children [ @words(text, 15.0, color) template(|_| Ok(TextLayout::no_wrap())) ]
        })
    });
    let cells: Scenes = cells.collect();
    Box::new(bsn! {
        Node { column_gap: px(8), flex_shrink: 0.0 }
        Pickable::IGNORE
        Children [ {cells} ]
    })
}

/// What became of a shell, in a word or two.
fn fate(shot: &Shot) -> (&'static str, Color) {
    match shot.hit {
        _ if shot.fatal => ("Destroyed it", ACCENT),
        Some(Hit::Pierced) => ("Went through", GOOD),
        Some(Hit::Bounced) => ("Bounced off", BAD),
        Some(Hit::Stopped) if shot.damage > 0.0 => ("Burst outside", ACCENT),
        Some(Hit::Stopped) => ("Stopped", BAD),
        Some(_) if shot.damage > 0.0 => ("Burst near it", ACCENT),
        Some(_) | None => ("Missed", QUIET),
    }
}

/// Whether a shot belongs to the list that is open.
fn listed(past: &Past, shot: &Shot, theirs: bool) -> bool {
    (shot.by as usize != past.you) == theirs
}

/// The first shot of a list that can be shown, or the first at all.
pub fn first(past: &Past, theirs: bool) -> Option<usize> {
    let all = || {
        let shells = past.report.shells.iter().enumerate();
        shells.filter(|s| listed(past, s.1, theirs))
    };
    all()
        .find(|s| s.1.strike.is_some())
        .or_else(|| all().next())
        .map(|s| s.0)
}

/// The left side: all shots, one under the other.
pub fn list(past: &Past, files: &Files, review: Review, count: usize) -> Scenes {
    let shells = &past.report.shells;
    let number_of = |theirs| shells.iter().filter(|s| listed(past, s, theirs)).count();
    let (title, color) = outcome(past);
    let line = format!("{title}, {}", name(past, files, past.you as u8));
    let (own, others) = (
        format!("Your shots ({})", number_of(false)),
        format!("Shots at you ({})", number_of(true)),
    );
    let mut all: Scenes = vec![
        ways(review, count),
        Box::new(words(line, 16.0, color)),
        Box::new(row(bsn_list! {
            @button(own, Act::Theirs(false), !review.theirs)
            --
            @button(others, Act::Theirs(true), review.theirs)
        })),
    ];
    if number_of(review.theirs) == 0 {
        all.push(Box::new(words("None.", 15.0, QUIET)));
    }
    for (i, shot) in shells.iter().enumerate() {
        if listed(past, shot, review.theirs) {
            all.push(entry(past, files, i, shot, review));
        }
    }
    all
}

fn entry(past: &Past, files: &Files, i: usize, shot: &Shot, review: Review) -> Box<dyn Scene> {
    let other = if review.theirs {
        Some(shot.by)
    } else {
        shot.target
    };
    let other = other.map_or_else(|| "Nobody".into(), |s| name(past, files, s));
    let (fate, color) = fate(shot);
    let damage = if shot.damage > 0.0 {
        format!("{:.0}", shot.damage)
    } else {
        String::new()
    };
    let cells = [
        (clock(shot.time), 36.0, QUIET),
        (shell(shot.kind).to_string(), 42.0, QUIET),
        (other, 152.0, INK),
        (fate.to_string(), 96.0, color),
        (damage, 36.0, INK),
    ];
    let cells = cells.map(|(text, width, color)| -> Box<dyn Scene> {
        Box::new(bsn! {
            Node { width: px(width), overflow: Overflow::clip(), flex_shrink: 0.0 }
            Pickable::IGNORE
            Children [ @words(text, 14.0, color) template(|_| Ok(TextLayout::no_wrap())) ]
        })
    });
    let cells: Scenes = cells.into_iter().collect();
    Box::new(bsn! {
        bevy::ui_widgets::Button
        bevy::picking::hover::Hovered(false)
        bevy::input_focus::tab_navigation::TabIndex(0)
        Chosen({review.shot == Some(i)})
        Weight::Usual
        template(move |_| Ok(Act::Shot(i)))
        Node {
            padding: UiRect::axes(px(8), px(4)),
            column_gap: px(5),
            border_radius: BorderRadius::all(px(3)),
            flex_shrink: 0.0,
        }
        BackgroundColor(PANEL)
        Children [ {cells} ]
    })
}

fn part(kind: ModuleKind) -> &'static str {
    match kind {
        ModuleKind::Engine => "engine",
        ModuleKind::Ammo => "ammunition",
        ModuleKind::Fuel => "fuel",
        ModuleKind::TurretRing => "turret ring",
        ModuleKind::Gun => "gun",
        ModuleKind::Optics => "optics",
        ModuleKind::TrackL => "left track",
        ModuleKind::TrackR => "right track",
    }
}

/// Where a shell struck, in words.
fn place(shape: &TankShape, shot: &Shot) -> Option<String> {
    let strike = shot.strike.as_ref()?;
    matches!(shot.hit, Some(Hit::Pierced | Hit::Bounced | Hit::Stopped))
        .then(|| report::side(shape, strike.at, strike.way))
}

/// The right side: all about the shot that is shown.
pub fn detail(past: &Past, files: &Files, review: Review) -> Scenes {
    let Some(shot) = review.shot.and_then(|s| past.report.shells.get(s)) else {
        let text = "Choose a shot on the left to see it on the tank it struck.";
        return vec![Box::new(words(text, 16.0, INK))];
    };
    let (fate, color) = fate(shot);
    let mut all: Scenes = vec![Box::new(words(fate, 26.0, color))];
    let steel = matches!(shot.hit, Some(Hit::Pierced | Hit::Bounced | Hit::Stopped))
        && shot.target.is_some();
    let why = match shot.hit {
        Some(Hit::Pierced) => {
            "The shell could pierce more than the armour counted for at that angle."
        }
        Some(Hit::Bounced) => "It met the plate at too flat an angle to bite.",
        Some(Hit::Stopped) => "The armour in its way counted for more than the shell could pierce.",
        _ if shot.damage > 0.0 => "It did not strike the tank, but burst close enough to hurt it.",
        Some(_) => "It struck the ground or something in the way.",
        None => "It struck nothing.",
    };
    all.push(Box::new(words(why, 15.0, INK)));
    let mut rows: Vec<(&'static str, String)> = vec![
        ("Fired by", who(past, files, shot.by)),
        (
            "At",
            shot.target.map_or("nobody".into(), |t| who(past, files, t)),
        ),
        (
            "Shell",
            format!("{} {:.0} mm", shell(shot.kind), shot.caliber),
        ),
        ("Time", clock(shot.time)),
    ];
    if shot.hit.is_some() {
        rows.push(("Distance", format!("{:.0} m", shot.far)));
    }
    if steel {
        rows.push(("Penetration", format!("{:.0} mm", shot.pen)));
        rows.push(("Armour in its way", format!("{:.0} mm", shot.armor)));
    }
    let shape = shot.target.and_then(|t| tank(past, files, t));
    if let Some(at) = shape.and_then(|t| place(&t.shape, shot)) {
        rows.push(("Struck", at));
    }
    rows.push(("Damage", format!("{:.0}", shot.damage)));
    if shot.splash > 0.0 {
        rows.push(("To others nearby", format!("{:.0}", shot.splash)));
    }
    if !shot.modules.is_empty() {
        let parts: Vec<&str> = shot.modules.iter().map(|m| part(*m)).collect();
        rows.push(("Parts hit", parts.join(", ")));
    }
    all.extend(rows.into_iter().map(|(n, v)| fact(n, v, INK)));
    if shot.strike.is_none() {
        let text = "There is nothing to show in the picture: the shell struck no tank.";
        all.push(Box::new(words(text, 15.0, QUIET)));
    } else {
        let text = "The tank stands as it did at that moment. Drag to turn it.";
        all.push(Box::new(words(text, 14.0, QUIET)));
    }
    all
}
