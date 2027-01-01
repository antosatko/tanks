//! The server's settings file, for its admin.

use std::{fs, path::Path};

use serde::{Deserialize, Serialize};
use tanks_core::Rules;

use crate::protocol::DEFAULT_PORT;

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct ServerConfig {
    pub name: String,
    pub port: u16,
    pub max_players: usize,
    /// Asked of everyone who joins. Empty lets anyone in.
    pub password: String,
    /// Lets a player change the rules from the game. Empty lets nobody.
    pub admin_password: String,
    /// Folder for what each tank did in every battle. Empty saves nothing.
    pub records: String,
    pub rules: Rules,
    /// A test battle, started from the game only: the player gets the tank they pick
    /// even if the rules leave it out, as it was built, and the rules are fixed.
    #[serde(skip)]
    pub trial: bool,
}

impl Default for ServerConfig {
    fn default() -> Self {
        Self {
            name: "Tanks".into(),
            port: DEFAULT_PORT,
            max_players: 30,
            password: String::new(),
            admin_password: String::new(),
            records: "records".into(),
            rules: Rules::default(),
            trial: false,
        }
    }
}

const TEMPLATE: &str = r#"# Settings of the dedicated server. Restart it after changing them; an admin can
# also change the rules from the game, until the next restart.

name = "Tanks"
# UDP. Forward it on the router for players from the internet.
port = 27020
max_players = 30
# Asked of everyone who joins. Empty lets anyone in.
password = ""
# Typed in the lobby, it lets a player change the rules. Empty lets nobody.
# Both passwords travel unencrypted: use none that you use elsewhere.
admin_password = ""
# Folder for what each tank did in every battle, for balancing: see
# tools/records.py. No player is named. Empty saves nothing.
records = "records"

[rules]
# Maps in the order they are played. Empty plays all of them.
maps = []
# The lowest and highest tier ever allowed, 1 to 10.
tier_min = 1
tier_max = 10
# The tier matches are built around. 0 draws one for every match.
tier = 0
# How far from that tier a tank may be. 0 is one exact tier, 9 is everything.
# With 1, matches up to tier 3 are of one exact tier all the same.
tier_spread = 1
# Whether the weird and unbelievable tanks may play, for players and bots.
special = false
# Whether the upgrades that tanks carry count. Their paint shows either way.
upgrades = true
# Tanks per side, 1 to 15.
team_size = 7
# Bots take the places no player has: "easy", "normal" or "hard".
bots = true
bot_skill = "normal"
# Seconds.
time_limit = 900
# Until the next match starts by itself, or sooner when all are ready. 0 leaves
# every start to an admin.
lobby_time = 30
countdown = 10
# Seconds one tank needs to capture a base. Up to three are quicker.
capture_time = 100
friendly_fire = false
# Hides enemies until someone on the team sees them.
spotting = true
damage_scale = 1.0
repair_scale = 1.0
# Damage of tanks running into each other. 0 turns it off.
ram_scale = 1.0
"#;

impl ServerConfig {
    /// Reads the file, or writes one with the defaults if there is none.
    pub fn read(path: &Path) -> Result<Self, String> {
        let fail = |e: &dyn std::fmt::Display| format!("{}: {e}", path.display());
        if !path.exists() {
            fs::write(path, TEMPLATE).map_err(|e| fail(&e))?;
        }
        let text = fs::read_to_string(path).map_err(|e| fail(&e))?;
        let mut config: Self = toml::from_str(&text).map_err(|e| fail(&e))?;
        config.rules = config.rules.sane();
        Ok(config)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_template_says_what_the_defaults_are() {
        let read: ServerConfig = toml::from_str(TEMPLATE).unwrap();
        assert_eq!(read.rules, Rules::default());
        assert_eq!(
            toml::to_string(&read),
            toml::to_string(&ServerConfig::default())
        );
    }
}
