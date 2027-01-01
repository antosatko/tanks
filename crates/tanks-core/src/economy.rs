//! What a battle brings, what a tank costs and what its experience opens.
//! Silver and experimental tokens belong to the player; experience belongs to the
//! tank that earned it and is never spent. A tank in the tech tree is for sale once
//! one that leads to it is fully researched; a special one is paid in tokens, battle
//! by battle.

use std::{collections::BTreeMap, sync::Arc};

use crate::{BotSkill, Tank, tree::Tree};

/// To get from the tier below to each tier: the whole experience of a tank.
const EXPERIENCE: [u32; 10] = [
    0, 600, 1_000, 1_700, 2_500, 3_500, 4_500, 6_000, 7_500, 9_000,
];
const SILVER: [u32; 10] = [
    1_000, 4_000, 7_500, 15_000, 26_000, 42_000, 64_000, 94_000, 130_000, 175_000,
];
/// The whole experience of a tank of the highest tier, which leads nowhere.
const LAST: u32 = 10_500;
/// Times the silver for a tank that nothing leads to.
const ALONE: u32 = 2;
/// The highest tier of special tanks that cost one token a battle; others cost two.
const CHEAP: u8 = 5;

/// What a tank's experience opens, as a share of its whole experience.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Opens {
    /// One more place for an upgrade.
    Slot,
    Paint,
    /// The next tank is for sale.
    Research,
    /// Marks on the gun, for those who earn them.
    Marks,
}

pub const MILESTONES: [(f32, Opens); 6] = [
    (0.25, Opens::Slot),
    (0.5, Opens::Paint),
    (0.75, Opens::Slot),
    (1.0, Opens::Research),
    (1.25, Opens::Slot),
    (2.0, Opens::Marks),
];

/// How far a tank has come.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Progress {
    pub experience: u32,
    /// What counts as 1.
    pub whole: u32,
}

impl Progress {
    pub fn share(self) -> f32 {
        self.experience as f32 / self.whole.max(1) as f32
    }

    /// The experience at which a share of the whole is reached.
    pub fn at(self, share: f32) -> u32 {
        (self.whole as f32 * share).ceil() as u32
    }

    fn reached(self, share: f32) -> bool {
        self.experience >= self.at(share)
    }

    /// Places for upgrades that are open.
    pub fn slots(self) -> usize {
        let open = |m: &&(f32, Opens)| m.1 == Opens::Slot && self.reached(m.0);
        MILESTONES.iter().filter(open).count()
    }

    pub fn has(self, what: Opens) -> bool {
        MILESTONES.iter().any(|m| m.1 == what && self.reached(m.0))
    }

    /// The next milestone: its share and what it opens.
    pub fn next(self) -> Option<(f32, Opens)> {
        MILESTONES.into_iter().find(|m| !self.reached(m.0))
    }
}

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
    hp: f32,
    /// Tanks that lead to it.
    from: Vec<String>,
    /// What counts as the whole of its experience.
    whole: u32,
    first: bool,
    special: bool,
}

impl Shop {
    pub fn new(tanks: &[Arc<Tank>], tree: &Tree) -> Self {
        let shown = tree.layout(tanks.iter().map(|t| &**t));
        let tier = |i: usize| tanks[i].shape.tier.clamp(1, 10);
        let offer = |i: usize| {
            let from = shown.links.iter().filter(|l| l.1 == i);
            let to = shown.links.iter().filter(|l| l.0 == i).map(|l| tier(l.1));
            Offer {
                tier: tier(i),
                hp: tanks[i].stats.hp,
                from: from.map(|l| tanks[l.0].shape.id.clone()).collect(),
                whole: whole(tier(i), to.min()),
                first: !tanks[i].special && tier(i) == 1 && shown.placed.iter().any(|p| p.0 == i),
                special: tanks[i].special,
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

    /// The tanks of which one has to be researched before; none for tanks that need
    /// no other.
    pub fn from(&self, tank: &str) -> impl Iterator<Item = &str> {
        let offer = self.offers.get(tank);
        offer.into_iter().flat_map(|o| &o.from).map(String::as_str)
    }

    /// The tanks that it leads to.
    pub fn to<'a>(&'a self, tank: &'a str) -> impl Iterator<Item = &'a str> {
        let all = self.offers.iter();
        all.filter(move |(_, o)| o.from.iter().any(|f| f == tank))
            .map(|(id, _)| id.as_str())
    }

    /// Whether it is for sale to a player who has researched those tanks.
    pub fn open(&self, tank: &str, researched: impl Fn(&str) -> bool) -> bool {
        self.offers.get(tank).is_some_and(|o| !o.special)
            && (self.from(tank).next().is_none() || self.from(tank).any(researched))
    }

    /// Silver to buy it, unless it is special.
    pub fn price(&self, tank: &str) -> Option<u32> {
        let offer = self.offers.get(tank).filter(|o| !o.special)?;
        let times = if offer.from.is_empty() { ALONE } else { 1 };
        Some(SILVER[offer.tier as usize - 1] * times)
    }

    /// Tokens that a battle in a special tank costs.
    pub fn fare(&self, tank: &str) -> Option<u32> {
        let offer = self.offers.get(tank).filter(|o| o.special)?;
        Some(if offer.tier <= CHEAP { 1 } else { 2 })
    }

    /// What counts as the whole of a tank's experience.
    pub fn whole(&self, tank: &str) -> u32 {
        self.offers.get(tank).map_or(LAST, |o| o.whole)
    }

    pub fn hp(&self, tank: &str) -> f32 {
        self.offers.get(tank).map_or(1.0, |o| o.hp)
    }
}

/// Every tier on the way to the next tank counts.
fn whole(tier: u8, next: Option<u8>) -> u32 {
    let tier = tier as usize;
    match next {
        Some(next) if next as usize > tier => EXPERIENCE[tier..next as usize].iter().sum(),
        _ => EXPERIENCE.get(tier).copied().unwrap_or(LAST),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::Assets;

    fn shop() -> Shop {
        let files = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
        Shop::new(&files.tanks, &files.tree().unwrap())
    }

    #[test]
    fn every_tank_can_be_had() {
        let shop = shop();
        let mut own: Vec<&str> = shop.all().filter(|t| shop.first(t)).collect();
        assert!(own.len() >= 3);
        loop {
            let next = |t: &&str| !own.contains(t) && shop.open(t, |o| own.contains(&o));
            let Some(new) = shop.all().find(next) else {
                break;
            };
            assert!(shop.price(new).unwrap() > 0, "{new}");
            own.push(new);
        }
        for tank in shop.all() {
            let special = shop.fare(tank).is_some();
            assert_eq!(own.contains(&tank), !special, "{tank}");
            assert_eq!(shop.price(tank).is_none(), special);
            assert!(shop.whole(tank) >= 600);
        }
    }

    #[test]
    fn what_leads_on_is_known_both_ways() {
        let shop = shop();
        let to: Vec<&str> = shop.to("t1-tancik-vz-33").collect();
        assert!(to.contains(&"t2-lt-vz-35"), "{to:?}");
        assert!(shop.from("t2-lt-vz-35").any(|t| t == "t1-tancik-vz-33"));
    }

    #[test]
    fn skipped_tiers_count() {
        assert_eq!(whole(1, Some(2)), 600);
        assert_eq!(whole(1, Some(3)), 1_600);
        // At the end of a line the tier tells.
        assert_eq!((whole(5, None), whole(10, None)), (3_500, LAST));
    }

    #[test]
    fn experience_opens_one_thing_after_another() {
        let at = |experience| Progress {
            experience,
            whole: 1_000,
        };
        let slots = [0, 249, 250, 749, 750, 1_249, 1_250, 9_000].map(|x| at(x).slots());
        assert_eq!(slots, [0, 0, 1, 1, 2, 2, 3, 3]);
        assert!(!at(499).has(Opens::Paint) && at(500).has(Opens::Paint));
        assert!(!at(999).has(Opens::Research) && at(1_000).has(Opens::Research));
        assert!(!at(1_999).has(Opens::Marks) && at(2_000).has(Opens::Marks));
        assert_eq!(at(600).next(), Some((0.75, Opens::Slot)));
        assert_eq!(at(2_000).next(), None);
        assert_eq!(crate::setup::SLOTS, at(9_000).slots());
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
