//! What a battle brings and what a tank costs. Experience and silver belong to
//! the player, not to a tank. A tank in the tech tree is unlocked from one that
//! leads to it, for both; any other costs silver only, but more of it.

use std::{collections::BTreeMap, sync::Arc};

use crate::{BotSkill, Tank, tree::Tree};

/// To get from the tier below to each tier.
const EXPERIENCE: [u32; 10] = [
    0, 600, 1_000, 1_700, 2_500, 3_500, 4_500, 6_000, 7_500, 9_000,
];
const SILVER: [u32; 10] = [
    1_000, 4_000, 7_500, 15_000, 26_000, 42_000, 64_000, 94_000, 130_000, 175_000,
];
/// Times the silver for a tank that nothing leads to.
const ALONE: u32 = 2;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Sum {
    pub experience: u32,
    pub silver: u32,
}

/// A battle of one player, as far as it is paid for.
#[derive(Clone, Copy, Debug)]
pub struct Work {
    pub tier: u8,
    pub damage: f32,
    pub spotted: f32,
    pub blocked: f32,
    pub kills: u32,
    /// The mean health of all tanks in the battle, by which the rest is measured.
    pub health: f32,
    pub won: bool,
    pub bots: BotSkill,
    pub seconds: f32,
}

impl Work {
    pub fn pay(&self) -> Sum {
        let share = |v: f32| v.max(0.0) / self.health.max(1.0);
        let done = share(self.damage)
            + 0.5 * share(self.spotted)
            + 0.3 * share(self.blocked)
            + 0.25 * self.kills as f32;
        // Being there counts little, and nothing if the battle is ended at once.
        let there = 60.0 * (self.seconds / 120.0).clamp(0.0, 1.0);
        let skill = match self.bots {
            BotSkill::Easy => 0.8,
            BotSkill::Normal => 1.0,
            BotSkill::Hard => 1.25,
        };
        let won = if self.won { 1.5 } else { 1.0 };
        let experience = (there + 220.0 * done) * skill * won;
        Sum {
            experience: experience.round() as u32,
            // Higher tiers cost more, and pay more.
            silver: (experience * (5.0 + 2.5 * f32::from(self.tier))).round() as u32,
        }
    }
}

/// What every tank costs, and which lead to it.
#[derive(Clone, Debug, Default)]
pub struct Shop {
    offers: BTreeMap<String, Offer>,
}

#[derive(Clone, Debug, Default)]
struct Offer {
    tier: u8,
    /// Tanks that lead to it, with their tiers.
    from: Vec<(String, u8)>,
    first: bool,
}

impl Shop {
    pub fn new(tanks: &[Arc<Tank>], tree: &Tree) -> Self {
        let shown = tree.layout(tanks.iter().map(|t| &**t));
        let offer = |i: usize| {
            let from = shown.links.iter().filter(|l| l.1 == i).map(|l| {
                let shape = &tanks[l.0].shape;
                (shape.id.clone(), shape.tier)
            });
            Offer {
                tier: tanks[i].shape.tier.clamp(1, 10),
                from: from.collect(),
                first: tanks[i].shape.tier <= 1 && shown.placed.iter().any(|p| p.0 == i),
            }
        };
        let offers = (0..tanks.len()).map(|i| (tanks[i].shape.id.clone(), offer(i)));
        Self {
            offers: offers.collect(),
        }
    }

    pub fn all(&self) -> impl Iterator<Item = &str> {
        self.offers.keys().map(String::as_str)
    }

    /// Whether everybody has it from the start.
    pub fn first(&self, tank: &str) -> bool {
        self.offers.get(tank).is_some_and(|o| o.first)
    }

    /// The tanks of which one is needed before; none for tanks that need no other.
    pub fn from(&self, tank: &str) -> impl Iterator<Item = &str> {
        let offer = self.offers.get(tank);
        offer
            .into_iter()
            .flat_map(|o| &o.from)
            .map(|f| f.0.as_str())
    }

    /// Whether a player with those tanks may unlock it, if they can pay.
    pub fn open(&self, tank: &str, owns: impl Fn(&str) -> bool) -> bool {
        self.offers.contains_key(tank)
            && (self.from(tank).next().is_none() || self.from(tank).any(owns))
    }

    /// Every tier on the way is paid for, from the best tank that leads there.
    pub fn price(&self, tank: &str, owns: impl Fn(&str) -> bool) -> Option<Sum> {
        let offer = self.offers.get(tank)?;
        let silver = SILVER[offer.tier as usize - 1];
        let best = |owned: bool| {
            let from = offer.from.iter().filter(|f| !owned || owns(&f.0));
            from.map(|f| f.1).max()
        };
        Some(match best(true).or_else(|| best(false)) {
            None => Sum {
                experience: 0,
                silver: silver * ALONE,
            },
            Some(tier) => Sum {
                experience: EXPERIENCE[tier as usize..offer.tier as usize].iter().sum(),
                silver,
            },
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::Assets;

    #[test]
    fn every_tank_can_be_had() {
        let files = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
        let shop = Shop::new(&files.tanks, &files.tree().unwrap());
        let all: Vec<&str> = files.tanks.iter().map(|t| t.shape.id.as_str()).collect();
        let mut own: Vec<&str> = all.iter().copied().filter(|t| shop.first(t)).collect();
        assert!(own.len() >= 3);
        loop {
            let next = |t: &&&str| !own.contains(t) && shop.open(t, |o| own.contains(&o));
            let Some(new) = all.iter().find(next) else {
                break;
            };
            let price = shop.price(new, |o| own.contains(&o)).unwrap();
            assert!(price.silver > 0, "{new}");
            assert_eq!(price.experience == 0, shop.from(new).next().is_none());
            own.push(new);
        }
        assert_eq!(own.len(), all.len());
    }

    #[test]
    fn skipped_tiers_are_paid_for() {
        let offer = |tier, from: &[(&str, u8)]| Offer {
            tier,
            from: from.iter().map(|f| (f.0.to_string(), f.1)).collect(),
            first: false,
        };
        let offers = [
            ("a".to_string(), offer(1, &[])),
            ("b".to_string(), offer(3, &[("a", 1)])),
            ("c".to_string(), offer(4, &[("a", 1), ("b", 3)])),
        ];
        let shop = Shop {
            offers: offers.into(),
        };
        let price = |t: &str, own: &'static str| shop.price(t, |o| o == own).unwrap().experience;
        assert_eq!(price("b", "a"), 1_600);
        assert_eq!((price("c", "a"), price("c", "b")), (3_300, 1_700));
        // Without either, the cheaper way is told.
        assert_eq!(price("c", ""), 1_700);
        assert!(!shop.open("c", |_| false) && shop.open("c", |o| o == "a"));
    }

    #[test]
    fn better_work_pays_more() {
        let work = Work {
            tier: 5,
            damage: 800.0,
            spotted: 0.0,
            blocked: 0.0,
            kills: 1,
            health: 800.0,
            won: false,
            bots: BotSkill::Normal,
            seconds: 300.0,
        };
        let pay = work.pay();
        assert!((250..450).contains(&pay.experience), "{pay:?}");
        let more = |w: Work| w.pay().experience > pay.experience;
        assert!(more(Work { won: true, ..work }));
        assert!(more(Work {
            damage: 900.0,
            ..work
        }));
        assert!(more(Work {
            bots: BotSkill::Hard,
            ..work
        }));
        assert!(Work { tier: 9, ..work }.pay().silver > pay.silver);
        let idle = Work {
            damage: 0.0,
            kills: 0,
            seconds: 0.0,
            ..work
        };
        assert_eq!(idle.pay(), Sum::default());
    }
}
