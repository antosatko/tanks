//! Whether bots keep out of the canals of Přístav, whose quays drop straight down.

use tanks_core::{Assets, Rules};
use tanks_sim::{Battle, DT, Entry, Event, Reason, geom::Dice};

fn drowned(assets: &Assets, seed: u64) -> usize {
    let mut dice = Dice::new(seed + 5);
    let tier = 2 + (seed % 8) as u8;
    let near = |t: u8| t.abs_diff(tier) <= 1;
    let tanks = assets.tanks.iter();
    let tanks = tanks.filter(|t| near(t.shape.tier) && !t.special);
    let tanks: Vec<_> = tanks.collect();
    let entries = (0..14)
        .map(|i| Entry {
            name: String::new(),
            team: (i % 2) as u8,
            tank: tanks[dice.below(tanks.len())].clone(),
            bot: true,
        })
        .collect();
    let rules = Rules {
        countdown: 0,
        ..Rules::default()
    };
    let mut b = Battle::new(assets.map("pristav").unwrap(), rules, entries, seed);
    let mut count = 0;
    while b.winner.is_none() && b.time < 300.0 {
        b.step(DT);
        let water = |e: &Event| {
            matches!(
                e,
                Event::Killed {
                    reason: Reason::Water,
                    ..
                }
            )
        };
        count += b.take_events().iter().filter(|e| water(e)).count();
    }
    count
}

#[test]
fn bots_do_not_drive_into_the_canals() {
    let assets = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
    let all: usize = std::thread::scope(|s| {
        let runs: Vec<_> = (0..4)
            .map(|t| {
                let assets = &assets;
                s.spawn(move || drowned(assets, t) + drowned(assets, t + 4))
            })
            .collect();
        runs.into_iter().map(|r| r.join().unwrap()).sum()
    });
    // It was two in three battles while they only looked straight ahead.
    assert!(all <= 1, "{all} drowned in 8 battles");
}
