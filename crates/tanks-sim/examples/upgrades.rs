//! Measures what each upgrade is worth: teams of the same tanks, one with the
//! upgrade and one without, in pairs of battles with the sides changed:
//! `cargo run --release -p tanks-sim --example upgrades -- [battles each] [first] [<upgrade> ...]`.
//! `first` is the number of the first battle, to add new ones to those of before;
//! `drawn` among the names gives one side what bots would choose. An upgrade is
//! fair if it wins 45 to 55%. Each battle also goes to `records/upgrades.csv`:
//! upgrade, number, won, share of the damage. `THREADS` in the environment, 4 at first.

use std::{collections::BTreeMap, fs::OpenOptions, io::Write, sync::Mutex, time::Instant};

use tanks_core::{Assets, Rules, upgrades};
use tanks_sim::{Battle, DT, Entry, Winner, geom::Dice};

#[derive(Default)]
struct Sum {
    battles: f32,
    /// A draw is half a win.
    wins: f32,
    /// The upgraded side's share of the health shot away.
    share: f32,
    squares: f32,
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let numbers: Vec<u64> = args.iter().filter_map(|a| a.parse().ok()).collect();
    let count = numbers.first().copied().unwrap_or(40);
    let first = numbers.get(1).copied().unwrap_or(0);
    let threads = std::env::var("THREADS").ok().and_then(|t| t.parse().ok());
    let assets = Assets::load(Assets::folder()).unwrap_or_else(|e| panic!("{e}"));
    let named: Vec<String> = args
        .into_iter()
        .filter(|a| a.parse::<u64>().is_err())
        .collect();
    let all: Vec<String> = assets.upgrades.iter().map(|u| u.id.clone()).collect();
    let ids = if named.is_empty() { all } else { named };
    // Battle by battle, so that the slow ones do not all come last.
    let mut jobs: Vec<(String, u64)> = (first..first + count)
        .flat_map(|n| ids.iter().map(move |id| (id.clone(), n)))
        .collect();
    jobs.reverse();
    let jobs = Mutex::new(jobs);
    let sums = Mutex::new(BTreeMap::<String, Sum>::new());
    std::fs::create_dir_all("records").expect("records/ can be made");
    let file = OpenOptions::new()
        .create(true)
        .append(true)
        .open("records/upgrades.csv")
        .expect("records/ can be written");
    let begun = Instant::now();
    std::thread::scope(|scope| {
        for _ in 0..threads.unwrap_or(4) {
            scope.spawn(|| {
                loop {
                    let Some((id, n)) = jobs.lock().unwrap().pop() else {
                        break;
                    };
                    let (won, share) = fight(&assets, &id, n);
                    let mut sums = sums.lock().unwrap();
                    writeln!(&file, "{id},{n},{won},{share:.4}").expect("records/ can be written");
                    let s = sums.entry(id).or_default();
                    s.battles += 1.0;
                    s.wins += won;
                    s.share += share;
                    s.squares += share * share;
                }
            });
        }
    });
    for (id, s) in sums.into_inner().unwrap() {
        let n = s.battles;
        let (wins, share) = (s.wins / n, s.share / n);
        let stray = |mean: f32, squares: f32| 100.0 * ((squares - mean * mean) / n).max(0.0).sqrt();
        println!(
            "{id:20} {n:4.0} battles, wins {:4.1}% ±{:.1}, damage {:4.1}% ±{:.1}",
            100.0 * wins,
            stray(wins, wins),
            100.0 * share,
            stray(share, s.squares / n),
        );
    }
    eprintln!("{:.0} s", begun.elapsed().as_secs_f32());
}

/// What the side with the upgrade won, 0 to 1, and its share of the damage.
fn fight(assets: &Assets, id: &str, n: u64) -> (f32, f32) {
    // Two battles in a row differ only in which side has the upgrade.
    let (pair, side) = (n / 2, (n % 2) as u8);
    let mut dice = Dice::new(pair * 7919 + 13);
    let upgrade = assets.upgrades.iter().find(|u| u.id == id);
    assert!(upgrade.is_some() || id == "drawn", "no upgrade {id}");
    let fits: Vec<_> = assets
        .tanks
        .iter()
        .filter(|t| upgrade.is_none_or(|u| u.fits(t)))
        // Special ones only where there are hardly any others.
        .collect();
    let plain = fits.iter().filter(|t| !t.special).count();
    let fits: Vec<_> = fits
        .into_iter()
        .filter(|t| !t.special || plain < 3)
        .collect();
    let tier = fits[dice.below(fits.len())].shape.tier;
    let near = |t: u8| t.abs_diff(tier) <= 1;
    let fits: Vec<_> = fits.into_iter().filter(|t| near(t.shape.tier)).collect();
    let others = assets
        .tanks
        .iter()
        .filter(|t| near(t.shape.tier) && !t.special);
    let others: Vec<_> = others.collect();
    let mut entries = Vec::new();
    for i in 0..7 {
        // Rare kinds of tanks among others, or the battle is none.
        let stock = if fits.len() < 3 && i >= 4 {
            others[dice.below(others.len())]
        } else {
            fits[dice.below(fits.len())]
        };
        let wanted = match upgrade {
            Some(u) => vec![u.id.clone()],
            None => upgrades::draw(&assets.upgrades, stock, |n| dice.below(n)),
        };
        for team in [0, 1] {
            let tank = if team == side {
                assets.equip(stock, &wanted)
            } else {
                stock.clone()
            };
            entries.push(Entry {
                name: String::new(),
                team,
                tank,
                bot: true,
            });
        }
    }
    let map = &assets.maps[dice.below(assets.maps.len())];
    let map = assets.map(map).unwrap_or_else(|e| panic!("{e}"));
    let rules = Rules {
        countdown: 0,
        ..Rules::default()
    };
    let mut b = Battle::new(map, rules, entries, pair);
    while b.winner.is_none() {
        b.step(DT);
        b.events.clear();
    }
    let won = match b.winner {
        Some(Winner::Team(t)) => f32::from(t == side),
        _ => 0.5,
    };
    let lost = |team: u8| {
        let of = b.vehicles.iter().filter(|v| v.team == team);
        let (left, full) = of.fold((0.0, 0.0), |s, v| (s.0 + v.hp, s.1 + v.tank.stats.hp));
        1.0 - left / full
    };
    let (mine, theirs) = (lost(side), lost(1 - side));
    (won, theirs / (mine + theirs).max(0.01))
}
