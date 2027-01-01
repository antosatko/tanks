//! Making up the two teams of a match.

use std::sync::Arc;

use tanks_core::{Assets, Look, Rules, Setup, Tank, paints, upgrades};
use tanks_sim::{Entry, geom::Dice};

/// Names of bots: Czech words for animals and trades.
const NAMES: [&str; 30] = [
    "Jezevec", "Kocour", "Vydra", "Tchor", "Rys", "Sokol", "Havran", "Kanec", "Bobr", "Krtek",
    "Kovar", "Mlynar", "Tesar", "Sedlak", "Hajny", "Kominik", "Pekar", "Zednik", "Vorar", "Uhlir",
    "Jestrab", "Vlk", "Lasicka", "Jelen", "Kuna", "Datel", "Sova", "Zubr", "Stika", "Kapr",
];

/// A player who takes part: who, and the tank they picked.
pub struct Pick {
    pub client: u64,
    pub name: String,
    pub tank: Option<Arc<Tank>>,
    /// For that tank only.
    pub setup: Setup,
    /// Plays that tank even if the rules leave it out.
    pub free: bool,
}

/// How a tank looks, and the marks on its gun.
pub type Worn = (Option<Look>, u8);

/// The entries of a match, how each looks with the marks on its gun, and which client plays it. Upgrades that
/// do not fit are left out, and all of them if the rules say so. Bots wear what suits
/// the `land` (`MapDef::look`).
pub fn teams(
    rules: &Rules,
    tier: u8,
    assets: &Assets,
    land: &str,
    picks: &[Pick],
    dice: &mut Dice,
) -> (Vec<Entry>, Vec<Worn>, Vec<Option<u64>>) {
    let allowed: Vec<&Arc<Tank>> = assets
        .tanks
        .iter()
        .filter(|t| rules.allows(tier, t))
        .collect();
    let (mut entries, mut looks, mut clients) = (Vec::<Entry>::new(), Vec::new(), Vec::new());
    if allowed.is_empty() {
        return (entries, looks, clients);
    }
    let size = rules.team_size as usize;
    // The highest tiers first, so that both sides get their like.
    let mut order: Vec<&Pick> = picks.iter().collect();
    order.sort_by_key(|p| std::cmp::Reverse(p.tank.as_ref().map_or(tier, |t| t.shape.tier)));
    let flip = dice.below(2) as u8;
    for (i, p) in order.into_iter().take(size * 2).enumerate() {
        let fits = |t: &Arc<Tank>| p.free || rules.allows(tier, t);
        let tank = p.tank.clone().filter(fits);
        // 0 1 1 0: neither side always gets the better of a pair.
        let team = [0, 1, 1, 0][i % 4] ^ flip;
        // What was chosen for one tank does not go with another.
        let setup = tank.as_ref().map(|_| p.setup.clone()).unwrap_or_default();
        let tank = tank.unwrap_or_else(|| allowed[dice.below(allowed.len())].clone());
        let tank = if rules.upgrades {
            assets.equip(&tank, &setup.upgrades)
        } else {
            tank
        };
        entries.push(Entry {
            name: p.name.clone(),
            team,
            tank,
            bot: false,
        });
        looks.push((setup.look, setup.marks));
        clients.push(Some(p.client));
    }
    if rules.bots {
        let first = dice.below(NAMES.len());
        // No player is put before bots far above their tank.
        let lowest = entries.iter().map(|e| e.tank.shape.tier).min();
        let highest = lowest.map_or(u8::MAX, |t| t + rules.tier_spread);
        let mut usual: Vec<_> = allowed.iter().filter(|t| t.shape.tier <= highest).collect();
        if usual.is_empty() {
            usual = allowed.iter().collect();
        }
        let count = |e: &[Entry], team: u8| e.iter().filter(|e| e.team == team).count();
        while entries.len() < size * 2 {
            let team = u8::from(count(&entries, 1) < count(&entries, 0));
            // Matches the tier of the tank that faces it, if there is one.
            let tiers = |team: u8| -> Vec<u8> {
                let mut t: Vec<u8> = entries
                    .iter()
                    .filter(|e| e.team == team)
                    .map(|e| e.tank.shape.tier)
                    .collect();
                t.sort_unstable();
                t
            };
            let mine = tiers(team);
            let mut wanted = tiers(1 - team);
            for t in &mine {
                if let Some(at) = wanted.iter().position(|w| w == t) {
                    wanted.remove(at);
                }
            }
            let like: Vec<_> = match wanted.last() {
                Some(t) => allowed.iter().filter(|a| a.shape.tier == *t).collect(),
                None => usual.clone(),
            };
            let mut tank = (**like[dice.below(like.len())]).clone();
            if rules.upgrades {
                let drawn = upgrades::draw(&assets.upgrades, &tank, |n| dice.below(n));
                tank = assets.equip(&tank, &drawn);
            }
            let name = NAMES[(first + entries.len()) % NAMES.len()].to_string();
            entries.push(Entry {
                name,
                team,
                tank,
                bot: true,
            });
            looks.push((paints::suited(land, |n| dice.below(n)), 0));
            clients.push(None);
        }
    }
    (entries, looks, clients)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn low_tiers_do_not_meet_what_is_far_above_them() {
        let root = concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets");
        let assets = Assets::load(root).unwrap();
        let rules = Rules::default();
        let highest = |tank: u8, tier: u8, seed: u64| {
            let plain = |t: &&Arc<Tank>| t.shape.tier == tank && !t.special;
            let pick = Pick {
                client: 1,
                name: "Ann".into(),
                tank: assets.tanks.iter().find(plain).cloned(),
                setup: Setup::default(),
                free: false,
            };
            let dice = &mut Dice::new(seed);
            let made = teams(&rules, tier, &assets, "summer", &[pick], dice).0;
            made.iter().map(|e| e.tank.shape.tier).max().unwrap()
        };
        for seed in 0..20 {
            for tier in 1..=3 {
                assert_eq!(highest(tier, tier, seed), tier);
            }
            assert!(highest(3, 4, seed) <= 4);
            // The lowest of a match of 6 to 8 meets no 8.
            assert!(highest(6, 7, seed) <= 7);
        }
        assert!((0..20).any(|seed| highest(7, 7, seed) == 8));
    }

    #[test]
    fn special_tanks_play_only_where_they_are_allowed() {
        let root = concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets");
        let assets = Assets::load(root).unwrap();
        let odd = assets
            .tanks
            .iter()
            .find(|t| t.special)
            .expect("no special tank");
        let ordinary = Rules {
            tier_spread: 9,
            team_size: 15,
            ..Rules::default()
        };
        let run = |rules: &Rules, seed: u64| {
            let pick = Pick {
                client: 1,
                name: "Ann".into(),
                tank: Some(odd.clone()),
                setup: Setup::default(),
                free: false,
            };
            teams(
                rules,
                odd.shape.tier,
                &assets,
                "summer",
                &[pick],
                &mut Dice::new(seed),
            )
            .0
        };
        for seed in 0..20 {
            assert!(run(&ordinary, seed).iter().all(|e| !e.tank.special));
        }
        let open = Rules {
            special: true,
            ..ordinary
        };
        assert_eq!(run(&open, 1)[0].tank.shape.id, odd.shape.id);
        assert!((0..20).any(|seed| run(&open, seed).iter().any(|e| e.bot && e.tank.special)));
    }

    #[test]
    fn a_test_battle_takes_any_tank_but_only_usual_bots() {
        let root = concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets");
        let assets = Assets::load(root).unwrap();
        for (seed, tank) in assets.tanks.iter().enumerate() {
            let tier = tank.shape.tier;
            let pick = Pick {
                client: 1,
                name: "Ann".into(),
                tank: Some(tank.clone()),
                setup: Setup::default(),
                free: true,
            };
            let (rules, dice) = (Rules::trial(tier).sane(), &mut Dice::new(seed as u64));
            let made = teams(&rules, tier, &assets, "summer", &[pick], dice).0;
            assert_eq!(made[0].tank.shape.id, tank.shape.id);
            for team in 0..2 {
                assert_eq!(made.iter().filter(|e| e.team == team).count(), 10);
            }
            assert!(made.iter().all(|e| e.tank.upgrades.is_empty()));
            assert!(made[1..].iter().all(|e| e.bot && !e.tank.special));
        }
    }
}
