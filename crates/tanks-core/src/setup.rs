//! What a player makes of a tank: how it looks and which upgrades it carries.

use serde::{Deserialize, Serialize};

/// Upgrades one tank can carry.
pub const SLOTS: usize = 3;

/// One tank's setup. What it leaves open is as the tank comes.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Setup {
    /// None is the tank's own paint.
    pub look: Option<Look>,
    /// Ids from `upgrades.json`, no more than `SLOTS`.
    pub upgrades: Vec<String>,
    /// Marks on the gun, 0 to 3. The player's record gives them, not a choice.
    pub marks: u8,
}

/// How a tank is painted. It changes nothing but what one sees.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Look {
    /// The base colour, then up to three of the pattern, in sRGB.
    pub colors: Vec<[u8; 3]>,
    pub pattern: Pattern,
    /// Size of the pattern, 1 as usual.
    pub scale: f32,
    /// 0 to 1: worn edges and chips, dirt and dust, and shine.
    pub wear: f32,
    pub dirt: f32,
    pub gloss: f32,
    /// Up to four letters or digits on the turret or the sides.
    pub number: String,
    /// Id of an emblem, or empty.
    pub emblem: String,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Pattern {
    #[default]
    Plain,
    Patches,
    Splinter,
    Stripes,
    Spots,
    /// Worn whitewash.
    Winter,
}

impl Default for Look {
    fn default() -> Self {
        Self {
            colors: vec![[92, 96, 66]],
            pattern: Pattern::Plain,
            scale: 1.0,
            wear: 0.4,
            dirt: 0.4,
            gloss: 0.2,
            number: String::new(),
            emblem: String::new(),
        }
    }
}

impl Setup {
    /// Within bounds, whatever a file or another player's game says.
    pub fn clean(mut self) -> Self {
        let mut seen = Vec::new();
        for id in self.upgrades {
            if seen.len() < SLOTS && !seen.contains(&id) {
                seen.push(id);
            }
        }
        self.upgrades = seen;
        self.look = self.look.map(Look::clean);
        self.marks = self.marks.min(3);
        self
    }
}

impl Look {
    pub fn clean(mut self) -> Self {
        let within = |v: f32, low: f32, high: f32, usual: f32| {
            if v.is_finite() {
                v.clamp(low, high)
            } else {
                usual
            }
        };
        self.colors.truncate(4);
        if self.colors.is_empty() {
            self.colors = Self::default().colors;
        }
        self.scale = within(self.scale, 0.3, 3.0, 1.0);
        for v in [&mut self.wear, &mut self.dirt, &mut self.gloss] {
            *v = within(*v, 0.0, 1.0, 0.4);
        }
        self.number.retain(|c| c.is_alphanumeric());
        self.number = self.number.chars().take(4).collect();
        let plain = |c: char| c.is_ascii_alphanumeric() || c == '-';
        if self.emblem.len() > 40 || !self.emblem.chars().all(plain) {
            self.emblem.clear();
        }
        self
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn nonsense_is_brought_within_bounds() {
        let look = Look {
            colors: vec![],
            scale: f32::NAN,
            dirt: 9.0,
            number: "a-1 23456".into(),
            emblem: "../x".into(),
            ..Look::default()
        };
        let upgrades = ["a", "a", "b", "c", "d"].map(String::from).to_vec();
        let setup = Setup {
            look: Some(look),
            upgrades,
            marks: 9,
        };
        let setup = setup.clean();
        assert_eq!(setup.marks, 3);
        assert_eq!(setup.upgrades, ["a", "b", "c"]);
        let look = setup.look.clone().unwrap();
        assert_eq!((look.colors.len(), look.scale, look.dirt), (1, 1.0, 1.0));
        assert_eq!((look.number.as_str(), look.emblem.as_str()), ("a123", ""));
        assert_eq!(setup.clone().clean(), setup);
    }

    #[test]
    fn a_setup_may_leave_things_out() {
        let setup: Setup = serde_json::from_str(r#"{"look": {"pattern": "winter"}}"#).unwrap();
        assert_eq!(setup.look.unwrap().pattern, Pattern::Winter);
        assert!(setup.upgrades.is_empty());
    }
}
