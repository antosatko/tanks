//! From how far tanks are seen at the places for playing around vision (`tools/maps/vision.json`),
//! with their bushes and without, by the rules of the game.
//!
//! `cargo run -p tanks-sim --example bushes -- [map ...]`
//!
//! Tanks of tier 7 stand at each place, a medium tank of tier 7 looks at them from every point of
//! the lane that the place commands. A number is the distance, in metres, from which that tank
//! finds them, as the middle one of all those points; the view range is no limit to it.
//!
//! `... --example bushes -- --bots <map> [battles]` lets bots fight instead, and tells how much of
//! the time they stand still they do so close behind a bush, and at which places.

use glam::{Vec2, Vec3};
use tanks_core::{Assets, MapDef, Rules};
use tanks_sim::{Battle, DT, Entry, vehicle::FLASH};

const TANKS: [(&str, &str); 4] = [
    ("light", "t7-pz-47"),
    ("medium", "t7-skoda-t-40"),
    ("heavy", "t7-barbaros"),
    ("destroyer", "t7-katzchen-38t"),
];
const WATCHER: &str = "t7-skoda-t-40";
/// Half the angle that the bushes cover, in degrees.
const ARC: f32 = 13.0;

#[derive(serde::Deserialize)]
struct Place {
    kind: String,
    team: u8,
    name: String,
    spot: [f32; 2],
    target: [f32; 2],
    answer: [f32; 2],
}

/// A battle where a tank stands at `at`, looking at `to`, and the watcher at `eye`.
struct Stage(Battle);

impl Stage {
    fn new(assets: &Assets, map: MapDef, tank: &str) -> Self {
        let entry = |team, id: &str| Entry {
            name: String::new(),
            team,
            tank: assets.tank(id).unwrap().clone(),
            bot: false,
        };
        let rules = Rules {
            countdown: 0,
            ..Rules::default()
        };
        Self(Battle::new(
            map,
            rules,
            vec![entry(0, WATCHER), entry(1, tank)],
            1,
        ))
    }

    fn put(&mut self, who: usize, at: Vec2, to: Vec2) {
        let height = self.0.ground.height(at);
        let body = &mut self.0.vehicles[who].body;
        body.pos = Vec3::new(at.x, height, at.y);
        let way = to - at;
        body.yaw = f32::atan2(-way.x, -way.y);
        body.speed = 0.0;
    }

    /// Lets both settle on the ground.
    fn settle(&mut self) {
        for _ in 0..8 {
            self.0.step(DT);
        }
        for v in &mut self.0.vehicles {
            v.body.speed = 0.0;
        }
    }

    /// From how far the watcher, looking from where it is, finds the tank; none if land or
    /// houses are in the way.
    fn reach(&mut self, fired: bool) -> Option<f32> {
        self.0.vehicles[1].quiet = if fired { 0.0 } else { FLASH + 1.0 };
        let (a, b) = (&self.0.vehicles[0], &self.0.vehicles[1]);
        let finds = |need| self.0.finds(a.eyes(), b.outline(), need, fired);
        if !finds(0.0) {
            return None;
        }
        let (mut low, mut high) = (0.0, 1.0);
        for _ in 0..12 {
            let middle = (low + high) / 2.0;
            *(if finds(middle) { &mut low } else { &mut high }) = middle;
        }
        Some(a.view_range() * (1.0 - b.camouflage()) * high)
    }
}

fn median(mut all: Vec<f32>) -> f32 {
    all.sort_by(f32::total_cmp);
    all.get(all.len() / 2).copied().unwrap_or(f32::NAN)
}

/// Where bots stand still while enemies are about.
fn bots(assets: &Assets, id: &str, places: &[Place], count: u64) {
    let next = std::sync::atomic::AtomicU64::new(0);
    // Standing, behind a bush, and at each place.
    let total = std::sync::Mutex::new((0u32, 0u32, vec![0u32; places.len()]));
    std::thread::scope(|scope| {
        for _ in 0..4 {
            scope.spawn(|| {
                loop {
                    let n = next.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                    if n >= count {
                        return;
                    }
                    let mut dice = tanks_sim::geom::Dice::new(n * 7919 + 5);
                    let rules = Rules {
                        countdown: 0,
                        ..Rules::default()
                    };
                    let tiers = rules.tiers(1 + (n % 10) as u8);
                    let allowed: Vec<_> = (assets.tanks.iter())
                        .filter(|t| tiers.contains(&t.shape.tier))
                        .collect();
                    let entries = (0..14).map(|i| Entry {
                        name: String::new(),
                        team: (i % 2) as u8,
                        tank: allowed[dice.below(allowed.len())].clone(),
                        bot: true,
                    });
                    let map = assets.map(id).unwrap();
                    let bushes: Vec<Vec2> = (map.objects.iter())
                        .filter(|o| o.model.contains("bush-"))
                        .map(|o| Vec2::new(o.pos.x, o.pos.z))
                        .collect();
                    let mut b = Battle::new(map, rules, entries.collect(), n);
                    let mut sums = (0, 0, vec![0; places.len()]);
                    let mut tick = 0;
                    while b.winner.is_none() && b.time < 900.0 {
                        b.step(DT);
                        tick += 1;
                        if tick % 30 != 0 || b.time < 25.0 {
                            continue;
                        }
                        for v in b.vehicles.iter().filter(|v| v.alive()) {
                            if v.body.speed.abs() > 0.5 {
                                continue;
                            }
                            let at = v.body.flat();
                            sums.0 += 1;
                            sums.1 += bushes.iter().any(|q| q.distance(at) < 24.0) as u32;
                            for (sum, p) in sums.2.iter_mut().zip(places) {
                                *sum += (Vec2::from(p.spot).distance(at) < 24.0) as u32;
                            }
                        }
                    }
                    let mut total = total.lock().unwrap();
                    total.0 += sums.0;
                    total.1 += sums.1;
                    for (a, b) in total.2.iter_mut().zip(sums.2) {
                        *a += b;
                    }
                }
            });
        }
    });
    let (standing, behind, at) = total.into_inner().unwrap();
    println!(
        "{id}: {:.1}% of the time bots stand still they are within 24 m of a bush",
        100.0 * behind as f32 / standing as f32
    );
    for (p, n) in places.iter().zip(at) {
        println!(
            "  {}: {:.0} tank seconds a battle",
            p.name,
            n as f32 / count as f32
        );
    }
}

fn main() {
    let root = std::env::var("TANKS_ASSETS")
        .unwrap_or_else(|_| concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets").into());
    let assets = Assets::load(root).unwrap();
    let list = concat!(env!("CARGO_MANIFEST_DIR"), "/../../tools/maps/vision.json");
    let all: std::collections::BTreeMap<String, Vec<Place>> =
        serde_json::from_str(&std::fs::read_to_string(list).unwrap()).unwrap();
    let mut wanted: Vec<String> = std::env::args().skip(1).collect();
    if wanted.first().is_some_and(|w| w == "--bots") {
        let count = wanted.get(2).and_then(|n| n.parse().ok()).unwrap_or(40);
        let id = wanted.swap_remove(1);
        return bots(&assets, &id, all.get(&id).map_or(&[], |p| p), count);
    }
    println!("still in the open > still behind the bushes | fired in the open > fired behind them");
    let mut weak = 0;
    for (id, places) in all {
        if !wanted.is_empty() && !wanted.contains(&id) {
            continue;
        }
        println!("{id}");
        let map = assets.map(&id).unwrap();
        let mut bare = map.clone();
        bare.objects.retain(|o| !o.model.contains("bush-"));
        for p in places {
            let [spot, target, answer] = [p.spot, p.target, p.answer].map(Vec2::from);
            let toward = (target - spot).normalize();
            let lane: Vec<Vec2> = map
                .routes
                .iter()
                .flat_map(|r| r.points.windows(2))
                .flat_map(|w| {
                    let n = (w[0].distance(w[1]) / 12.0).ceil() as usize;
                    (0..n).map(move |i| w[0].lerp(w[1], i as f32 / n as f32))
                })
                .filter(|q| {
                    let to = *q - spot;
                    (95.0..330.0).contains(&to.length())
                        && to.normalize().dot(toward) > ARC.to_radians().cos()
                })
                .collect();
            print!("  {} (team {}, {}):", p.name, p.team + 1, p.kind);
            let (mut views, mut open) = (0, 0);
            let mut answered = true;
            for (class, tank) in TANKS {
                let mut rows = [[0.0; 2]; 2];
                for (k, map) in [&bare, &map].into_iter().enumerate() {
                    let mut stage = Stage::new(&assets, map.clone(), tank);
                    stage.put(1, spot, target);
                    let mut found = [vec![], vec![]];
                    for eye in &lane {
                        stage.put(0, *eye, spot);
                        stage.settle();
                        for (fired, found) in found.iter_mut().enumerate() {
                            found.extend(stage.reach(fired == 1));
                        }
                    }
                    if k == 0 {
                        open = found[0].len();
                    }
                    for (row, found) in rows.iter_mut().zip(found) {
                        row[k] = median(found);
                    }
                    if k == 1 {
                        // The other team finds whoever shoots from there.
                        stage.put(0, answer, spot);
                        stage.settle();
                        stage.0.vehicles[1].quiet = 0.0;
                        answered &= stage.0.sees(&stage.0.vehicles[0], &stage.0.vehicles[1]);
                        // And what a tank right behind the bushes sees of the lane.
                        if class == "medium" {
                            let ahead = if p.kind == "gun" { 15.0 } else { 0.0 };
                            stage.put(1, spot + toward * ahead, target);
                            for eye in &lane {
                                stage.put(0, *eye, spot);
                                stage.settle();
                                stage.0.vehicles[0].body.speed = 5.0;
                                let (a, b) = (&stage.0.vehicles[1], &stage.0.vehicles[0]);
                                views += stage.0.sees(a, b) as u32;
                            }
                        }
                    }
                }
                let [still, fired] = rows;
                print!(
                    " {class} {:.0}>{:.0} | {:.0}>{:.0};",
                    still[0], still[1], fired[0], fired[1]
                );
                weak += (still[1] > still[0] * 0.75) as u32;
                weak += (p.kind == "gun" && fired[1] > fired[0] * 0.75) as u32;
            }
            weak += !answered as u32;
            println!(
                " looks at {views} of {} points of the lane ({open} in line), {}",
                lane.len(),
                if answered { "answered" } else { "NOT ANSWERED" }
            );
        }
    }
    println!("{weak} weak spots");
}
