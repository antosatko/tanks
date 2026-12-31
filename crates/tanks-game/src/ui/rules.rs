//! The rules of a match as rows an admin can step through.

use tanks_core::{BotSkill, Rules};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Rule {
    Tier,
    Special,
    Spread,
    Lowest,
    Highest,
    TeamSize,
    Bots,
    Skill,
    TimeLimit,
    LobbyTime,
    Countdown,
    Capture,
    FriendlyFire,
    Spotting,
    Driving,
    Upgrades,
    Damage,
    Repair,
    Ramming,
}

impl Rule {
    /// What most hosts want to set.
    pub const FEW: [Self; 6] = [
        Self::Tier,
        Self::Special,
        Self::TeamSize,
        Self::Bots,
        Self::Skill,
        Self::TimeLimit,
    ];
    pub const MORE: [Self; 13] = [
        Self::Spread,
        Self::Lowest,
        Self::Highest,
        Self::LobbyTime,
        Self::Countdown,
        Self::Capture,
        Self::FriendlyFire,
        Self::Spotting,
        Self::Driving,
        Self::Upgrades,
        Self::Damage,
        Self::Repair,
        Self::Ramming,
    ];

    pub fn label(self) -> &'static str {
        match self {
            Self::Tier => "Match tier",
            Self::Special => "Special tanks",
            Self::Spread => "Tier spread",
            Self::Lowest => "Lowest tier",
            Self::Highest => "Highest tier",
            Self::TeamSize => "Team size",
            Self::Bots => "Bots",
            Self::Skill => "Bot skill",
            Self::TimeLimit => "Time limit",
            Self::LobbyTime => "Start by itself",
            Self::Countdown => "Countdown",
            Self::Capture => "Base capture",
            Self::FriendlyFire => "Friendly fire",
            Self::Spotting => "Spotting",
            Self::Driving => "Driving",
            Self::Upgrades => "Upgrades",
            Self::Damage => "Damage",
            Self::Repair => "Repair time",
            Self::Ramming => "Ramming",
        }
    }

    /// What it does, for the note beside the pointer.
    pub fn about(self) -> &'static str {
        match self {
            Self::Tier => {
                "How advanced the tanks are, from 1 to 10. Random draws another tier for every match."
            }
            Self::Spread => {
                "How far from the match tier a tank may be. With 1, a tier 5 match takes tiers 4 to 6."
            }
            Self::Special => {
                "Whether the weird and unbelievable tanks may play, for players and bots alike."
            }
            Self::Lowest => "No match ever takes tanks below this tier.",
            Self::Highest => "No match ever takes tanks above this tier.",
            Self::TeamSize => "Tanks on each side.",
            Self::Bots => "Whether the computer plays the tanks that no player has.",
            Self::Skill => "How well the bots aim and move.",
            Self::TimeLimit => "When the time is up, the match ends in a draw.",
            Self::LobbyTime => {
                "After how long the next match starts by itself. Off: only the host or an admin starts it."
            }
            Self::Countdown => "How long all tanks wait at the start of a battle.",
            Self::Capture => {
                "How long one tank has to stand in the enemy base to win. Three do it three times as fast."
            }
            Self::FriendlyFire => "Whether you can hurt your own team.",
            Self::Spotting => {
                "On: enemies are hidden until someone on your team sees them. Off: all are always shown."
            }
            Self::Driving => {
                "Springs: tanks rock, dip, slide and are turned by what they hit. Plain: they follow the ground."
            }
            Self::Upgrades => {
                "Whether the upgrades players choose for their tanks count. The paint stays either way."
            }
            Self::Damage => "Multiplies the damage of every hit.",
            Self::Repair => "Multiplies the time the crew needs to mend broken parts.",
            Self::Ramming => {
                "Multiplies the damage of tanks running into each other. 0 turns it off."
            }
        }
    }

    pub fn value(self, r: &Rules) -> String {
        let yes = |on: bool| if on { "on" } else { "off" }.to_string();
        match self {
            Self::Tier if r.tier == 0 => "random".into(),
            Self::Tier => r.tier.to_string(),
            Self::Special => yes(r.special),
            Self::Spread => format!("+/- {}", r.tier_spread),
            Self::Lowest => r.tier_min.to_string(),
            Self::Highest => r.tier_max.to_string(),
            Self::TeamSize => r.team_size.to_string(),
            Self::Bots => yes(r.bots),
            Self::Skill => format!("{:?}", r.bot_skill).to_lowercase(),
            Self::TimeLimit => format!("{} min", r.time_limit / 60),
            Self::LobbyTime if r.lobby_time == 0 => "off".into(),
            Self::LobbyTime => format!("{} s", r.lobby_time),
            Self::Countdown => format!("{} s", r.countdown),
            Self::Capture => format!("{} s", r.capture_time),
            Self::FriendlyFire => yes(r.friendly_fire),
            Self::Spotting => yes(r.spotting),
            Self::Driving => if r.sprung { "springs" } else { "plain" }.into(),
            Self::Upgrades => yes(r.upgrades),
            Self::Damage => format!("x {:.1}", r.damage_scale),
            Self::Repair => format!("x {:.1}", r.repair_scale),
            Self::Ramming if r.ram_scale == 0.0 => "off".into(),
            Self::Ramming => format!("x {:.1}", r.ram_scale),
        }
    }

    pub fn change(self, r: &mut Rules, by: i32) {
        let small = |v: u8| (v as i32 + by).clamp(0, 99) as u8;
        let long = |v: u32, step: i32| (v as i32 + by * step).max(0) as u32;
        let scale = |v: f32| ((v + by as f32 * 0.1) * 10.0).round() / 10.0;
        match self {
            // Below the lowest tier comes "random".
            Self::Tier => {
                r.tier = match (r.tier, by) {
                    (0, 1..) => r.tier_min,
                    (t, ..=0) if t <= r.tier_min => 0,
                    (t, _) => (t as i32 + by) as u8,
                }
            }
            Self::Special => r.special = !r.special,
            Self::Spread => r.tier_spread = small(r.tier_spread),
            Self::Lowest => r.tier_min = small(r.tier_min).min(r.tier_max),
            Self::Highest => r.tier_max = small(r.tier_max).max(r.tier_min),
            Self::TeamSize => r.team_size = small(r.team_size),
            Self::Bots => r.bots = !r.bots,
            Self::Skill => {
                r.bot_skill = match (r.bot_skill, by > 0) {
                    (BotSkill::Easy, true) | (BotSkill::Hard, false) => BotSkill::Normal,
                    (BotSkill::Easy, false) => BotSkill::Easy,
                    (BotSkill::Hard, true) | (BotSkill::Normal, true) => BotSkill::Hard,
                    (BotSkill::Normal, false) => BotSkill::Easy,
                }
            }
            Self::TimeLimit => r.time_limit = long(r.time_limit, 60),
            Self::LobbyTime => r.lobby_time = long(r.lobby_time, 5),
            Self::Countdown => r.countdown = long(r.countdown, 5),
            Self::Capture => r.capture_time = long(r.capture_time, 10),
            Self::FriendlyFire => r.friendly_fire = !r.friendly_fire,
            Self::Spotting => r.spotting = !r.spotting,
            Self::Driving => r.sprung = !r.sprung,
            Self::Upgrades => r.upgrades = !r.upgrades,
            Self::Damage => r.damage_scale = scale(r.damage_scale),
            Self::Repair => r.repair_scale = scale(r.repair_scale),
            Self::Ramming => r.ram_scale = scale(r.ram_scale).max(0.0),
        }
    }
}

/// Takes a map in or out of the rotation; an empty list means all.
pub fn toggle_map(rules: &mut Rules, all: &[String], map: &str) {
    if rules.maps.is_empty() {
        rules.maps = all.to_vec();
    }
    match rules.maps.iter().position(|m| m == map) {
        Some(at) if rules.maps.len() > 1 => {
            rules.maps.remove(at);
        }
        Some(_) => {}
        None => rules.maps.push(map.to_string()),
    }
}
