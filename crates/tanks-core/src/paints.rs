//! Ready-made paints, after those that armies used, and random ones. The
//! colours are near the historical ones, not measured from them.

use std::hash::{BuildHasher, RandomState};

use crate::{Look, Pattern};

type Rgb = [u8; 3];

pub struct Paint {
    pub name: &'static str,
    pub colors: &'static [Rgb],
    pub pattern: Pattern,
    pub scale: f32,
}

const GREEN: Rgb = [78, 88, 52];
const BROWN: Rgb = [98, 66, 45];
const OCHRE: Rgb = [178, 143, 84];
const GREY: Rgb = [70, 75, 78];
const YELLOW: Rgb = [170, 149, 104];
const OLIVE: Rgb = [84, 88, 60];
const RED_BROWN: Rgb = [96, 56, 44];
const RUSSIAN: Rgb = [72, 84, 50];
const DRAB: Rgb = [88, 82, 56];
const SAND: Rgb = [196, 168, 118];
const WHITE: Rgb = [222, 222, 214];
const BLACK: Rgb = [38, 39, 38];

/// Colours to pick from without mixing them.
pub const PALETTE: [(&str, Rgb); 16] = [
    ("Dark green", GREEN),
    ("Russian green", RUSSIAN),
    ("Olive green", OLIVE),
    ("Olive drab", DRAB),
    ("Light green", [122, 134, 84]),
    ("Brown", BROWN),
    ("Red-brown", RED_BROWN),
    ("Ochre", OCHRE),
    ("Dark yellow", YELLOW),
    ("Sand", SAND),
    ("Light stone", [205, 188, 148]),
    ("Dark grey", GREY),
    ("Light grey", [140, 146, 146]),
    ("Blue-grey", [88, 104, 116]),
    ("Black", BLACK),
    ("White", WHITE),
];

const fn paint(name: &'static str, colors: &'static [Rgb], pattern: Pattern, scale: f32) -> Paint {
    Paint {
        name,
        colors,
        pattern,
        scale,
    }
}

use Pattern::{Patches, Plain, Splinter, Spots, Stripes, Winter};

pub const GROUPS: [(&str, &[Paint]); 7] = [
    (
        "Czechoslovakia",
        &[
            paint("Three-colour", &[GREEN, BROWN, OCHRE], Patches, 1.0),
            paint("Khaki", &[[104, 98, 62]], Plain, 1.0),
            paint("Post-war green", &[[70, 80, 56]], Plain, 1.0),
        ],
    ),
    (
        "Germany",
        &[
            paint("Dark grey", &[GREY], Plain, 1.0),
            paint("Grey and brown", &[GREY, [74, 58, 46]], Patches, 1.3),
            paint("Dark yellow", &[YELLOW], Plain, 1.0),
            paint(
                "Three-colour, 1943",
                &[YELLOW, OLIVE, RED_BROWN],
                Stripes,
                1.0,
            ),
            paint("Ambush", &[YELLOW, OLIVE, RED_BROWN], Spots, 0.7),
            paint("Africa", &[[158, 128, 82], [120, 112, 90]], Patches, 1.4),
        ],
    ),
    (
        "Soviet Union",
        &[
            paint("Green", &[RUSSIAN], Plain, 1.0),
            paint(
                "Green, brown, sand",
                &[RUSSIAN, [84, 62, 44], OCHRE],
                Patches,
                1.3,
            ),
        ],
    ),
    (
        "Hungary",
        &[
            paint(
                "Three-colour",
                &[[62, 80, 54], [110, 66, 42], [190, 150, 80]],
                Patches,
                0.8,
            ),
            paint("Dark green", &[[56, 72, 50]], Plain, 1.0),
        ],
    ),
    (
        "Turkey",
        &[
            paint("Olive drab", &[DRAB], Plain, 1.0),
            paint(
                "Steppe",
                &[[150, 130, 92], [92, 94, 60], [104, 74, 52]],
                Patches,
                1.2,
            ),
        ],
    ),
    (
        "Desert",
        &[
            paint("Sand", &[SAND], Plain, 1.0),
            paint("Sand and brown", &[SAND, [142, 98, 62]], Stripes, 1.2),
            paint(
                "Hard edges",
                &[[205, 188, 148], [128, 140, 138], [70, 82, 84]],
                Splinter,
                1.8,
            ),
        ],
    ),
    (
        "Winter and others",
        &[
            paint("Whitewash on green", &[RUSSIAN, WHITE], Winter, 1.0),
            paint("Whitewash on grey", &[GREY, WHITE], Winter, 1.0),
            paint(
                "Snow and forest",
                &[WHITE, [82, 92, 70], [96, 84, 70]],
                Patches,
                1.0,
            ),
            paint(
                "Three-colour, 1980s",
                &[[74, 86, 58], [92, 68, 52], BLACK],
                Patches,
                1.2,
            ),
            paint(
                "Splinters",
                &[[72, 88, 56], [128, 138, 88], [186, 172, 126], BLACK],
                Splinter,
                1.0,
            ),
            paint(
                "Tiger stripes",
                &[[128, 122, 76], [66, 76, 46], BLACK],
                Stripes,
                0.6,
            ),
        ],
    ),
];

pub const PATTERNS: [(&str, Pattern); 6] = [
    ("Plain", Plain),
    ("Patches", Patches),
    ("Splinter", Splinter),
    ("Stripes", Stripes),
    ("Spots", Spots),
    ("Winter", Winter),
];

impl Paint {
    /// Puts it on; wear, dirt, shine, number and emblem stay as they were.
    pub fn over(&self, old: Option<Look>) -> Look {
        Look {
            colors: self.colors.to_vec(),
            pattern: self.pattern,
            scale: self.scale,
            ..old.unwrap_or_default()
        }
    }

    pub fn is(&self, look: &Look) -> bool {
        (&look.colors[..], look.pattern, look.scale) == (self.colors, self.pattern, self.scale)
    }
}

/// Another pattern in military colours. Number and emblem stay.
pub fn random(old: Option<Look>) -> Look {
    let mut seed = RandomState::new().hash_one(0u8);
    let mut any = |n: usize| {
        // SplitMix64.
        seed = seed.wrapping_add(0x9e37_79b9_7f4a_7c15);
        let mut z = seed;
        z = (z ^ (z >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
        ((z ^ (z >> 31)) % n as u64) as usize
    };
    let pattern = PATTERNS[1 + any(5)].1;
    let wanted = if pattern == Winter { 2 } else { 2 + any(3) };
    let mut colors: Vec<Rgb> = Vec::new();
    while colors.len() < wanted {
        let color = PALETTE[any(PALETTE.len())].1;
        if !colors.contains(&color) {
            colors.push(color);
        }
    }
    if pattern == Winter {
        colors[1] = WHITE;
    }
    let mut share = |from: f32, to: f32| from + (to - from) * any(21) as f32 / 20.0;
    Look {
        colors,
        pattern,
        scale: share(0.6, 1.8),
        wear: share(0.1, 0.8),
        dirt: share(0.1, 0.8),
        gloss: share(0.0, 0.4),
        ..old.unwrap_or_default()
    }
}

/// Ids of the emblems in `assets/emblems`.
pub const EMBLEMS: [&str; 11] = [
    "lightning",
    "chevrons",
    "paw",
    "clover",
    "sun",
    "hedgehog",
    "cogwheel",
    "arrow",
    "anchor",
    "cat",
    "diamond",
];

/// What a bot's tank wears on a map that looks so (`MapDef::look`): a paint that suits the
/// land, often with a number or an emblem. None is the tank's own paint. `below` draws.
pub fn suited(land: &str, mut below: impl FnMut(usize) -> usize) -> Option<Look> {
    let (own, groups): (usize, &[usize]) = match land {
        "winter" => (15, &[6]),
        "desert" => (30, &[5]),
        _ => (40, &[0, 0, 1, 2, 3, 4]),
    };
    if below(100) < own {
        return None;
    }
    let group = GROUPS[groups[below(groups.len())]].1;
    // Of the last group only those with snow on them, and those only there.
    let count = if land == "winter" { 3 } else { group.len() };
    let mut share = |low: f32, high: f32| low + (high - low) * below(21) as f32 / 20.0;
    let worn = Look {
        wear: share(0.2, 0.7),
        dirt: share(0.2, 0.7),
        gloss: share(0.1, 0.25),
        ..Look::default()
    };
    let mut look = group[below(count)].over(Some(worn));
    if below(10) < 6 {
        look.number = format!("{}", 100 + below(9) * 100 + below(4) * 10 + below(10));
        look.number = look.number[below(2)..].to_string();
    }
    if below(10) < 3 {
        look.emblem = EMBLEMS[below(EMBLEMS.len())].into();
    }
    Some(look)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn bots_wear_what_suits_the_land() {
        let file = concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/../../assets/emblems/index.json"
        );
        let file = std::fs::read_to_string(file).unwrap();
        for id in EMBLEMS {
            assert!(file.contains(&format!("\"{id}\"")), "no emblem {id}");
        }
        let mut seed = 7u32;
        let mut below = |n: usize| {
            seed = seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
            (seed >> 8) as usize % n
        };
        for land in ["winter", "desert", "summer"] {
            let looks: Vec<_> = (0..200).map(|_| suited(land, &mut below)).collect();
            assert!(looks.iter().any(Option::is_none));
            let worn: Vec<_> = looks.into_iter().flatten().collect();
            assert!(worn.len() > 100);
            for look in worn {
                assert_eq!(look.clone().clean(), look);
                let white = look.colors.contains(&WHITE);
                assert_eq!(white, land == "winter");
            }
        }
    }

    #[test]
    fn all_ready_made_and_random_looks_are_within_bounds() {
        for paint in GROUPS.iter().flat_map(|g| g.1) {
            let look = paint.over(None);
            assert!(paint.is(&look));
            assert_eq!(look.clone().clean(), look, "{}", paint.name);
        }
        for _ in 0..200 {
            let old = Look {
                number: "42".into(),
                ..Look::default()
            };
            let look = random(Some(old));
            assert_eq!(look.clone().clean(), look);
            assert_eq!(look.number, "42");
            assert!(look.colors.len() >= 2);
        }
    }
}
