//! Player preferences shared by the interface, input, and sound.

use std::path::PathBuf;

use bevy::prelude::*;
use tanks_core::BotSkill;

use crate::args::Args;

#[derive(Resource, Clone, Debug, PartialEq)]
pub struct Saved {
    pub name: String,
    pub address: String,
    pub tank: String,
    pub skill: BotSkill,
    /// Whether games started here allow special tanks.
    pub special: bool,
    /// Whether tanks drive on springs in them.
    pub sprung: bool,
    /// Whether the player has put away the first battle's hints.
    pub hinted: bool,
    /// Master and effects volume, in percent.
    pub master_volume: u8,
    pub effects_volume: u8,
    /// Mouse sensitivity, in percent of the default.
    pub sensitivity: u8,
    pub invert_look: bool,
}

impl Default for Saved {
    fn default() -> Self {
        Self {
            name: "Player".into(),
            address: String::new(),
            tank: String::new(),
            skill: BotSkill::Easy,
            special: false,
            sprung: true,
            hinted: false,
            master_volume: 100,
            effects_volume: 100,
            sensitivity: 100,
            invert_look: false,
        }
    }
}

impl Saved {
    pub fn master(&self) -> f32 {
        self.master_volume as f32 / 100.0
    }

    pub fn effects(&self) -> f32 {
        self.effects_volume as f32 / 100.0
    }

    pub fn sensitivity(&self) -> f32 {
        self.sensitivity as f32 / 100.0
    }

    fn text(&self) -> String {
        let Self {
            name,
            address,
            tank,
            skill,
            special,
            sprung,
            hinted,
            master_volume,
            effects_volume,
            sensitivity,
            invert_look,
        } = self;
        let skill = format!("{skill:?}").to_lowercase();
        format!(
            "name={name}\naddress={address}\ntank={tank}\nskill={skill}\nspecial={special}\nsprings={sprung}\nhinted={hinted}\nmaster_volume={master_volume}\neffects_volume={effects_volume}\nsensitivity={sensitivity}\ninvert_look={invert_look}\n"
        )
    }

    fn read(text: &str) -> Self {
        let mut saved = Self::default();
        for (key, value) in text.lines().filter_map(|l| l.split_once('=')) {
            let value = value.trim();
            match key {
                "name" if !value.is_empty() => saved.name = value.into(),
                "address" => saved.address = value.into(),
                "tank" => saved.tank = value.into(),
                "hinted" => saved.hinted = value == "true",
                "special" => saved.special = value == "true",
                "springs" => saved.sprung = value == "true",
                "skill" => {
                    saved.skill = match value {
                        "normal" => BotSkill::Normal,
                        "hard" => BotSkill::Hard,
                        _ => BotSkill::Easy,
                    }
                }
                "master_volume" => saved.master_volume = percent(value, saved.master_volume),
                "effects_volume" => saved.effects_volume = percent(value, saved.effects_volume),
                "sensitivity" => {
                    saved.sensitivity = value
                        .parse::<u8>()
                        .ok()
                        .filter(|v| (50..=200).contains(v))
                        .unwrap_or(saved.sensitivity)
                }
                "invert_look" => {
                    if value == "true" {
                        saved.invert_look = true;
                    } else if value == "false" {
                        saved.invert_look = false;
                    }
                }
                _ => {}
            }
        }
        saved
    }
}

fn percent(value: &str, fallback: u8) -> u8 {
    value
        .parse::<u8>()
        .ok()
        .filter(|v| *v <= 100)
        .unwrap_or(fallback)
}

pub fn plugin(app: &mut App) {
    // Tests neither depend on what the user has set nor change it.
    let test = app.world().resource::<Args>().shots.is_some();
    let text = file()
        .filter(|_| !test)
        .and_then(|f| std::fs::read_to_string(f).ok());
    app.insert_resource(Saved::read(&text.unwrap_or_default()));
    if !test {
        app.add_systems(Last, write.run_if(resource_changed::<Saved>));
    }
}

/// Where the player's files are kept.
pub fn folder() -> Option<PathBuf> {
    let folder = std::env::var_os("APPDATA").map(PathBuf::from).or_else(|| {
        let home = || Some(PathBuf::from(std::env::var_os("HOME")?).join(".config"));
        std::env::var_os("XDG_CONFIG_HOME")
            .map(PathBuf::from)
            .or_else(home)
    })?;
    Some(folder.join("tanks"))
}

fn file() -> Option<PathBuf> {
    Some(folder()?.join("player.txt"))
}

fn write(saved: Res<Saved>) {
    if saved.is_added() {
        return;
    }
    let Some(file) = file() else { return };
    // Without it the game only asks again.
    let _ = file.parent().map(std::fs::create_dir_all);
    let _ = std::fs::write(file, saved.text());
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn what_is_written_is_read_again() {
        let saved = Saved {
            name: "A=B c".into(),
            address: "192.168.1.5".into(),
            tank: "t7-skoda-t-40".into(),
            skill: BotSkill::Hard,
            special: true,
            sprung: false,
            hinted: true,
            master_volume: 75,
            effects_volume: 50,
            sensitivity: 150,
            invert_look: true,
        };
        assert_eq!(Saved::read(&saved.text()), saved);
        assert_eq!(Saved::read("nonsense\nname=\n"), Saved::default());
    }

    #[test]
    fn invalid_numbers_keep_the_defaults() {
        let saved = Saved::read("master_volume=101\neffects_volume=-1\nsensitivity=0\n");
        assert_eq!(saved, Saved::default());
    }
}
