//! Optimal armour coverage angle for each tank: sweep the direction of incoming
//! fire around the hull and find the angle at which the reference gun of its
//! tier is stopped or bounced most often.
//!
//! ```sh
//! cargo run --release -p tanks-sim --example coverage
//! cargo run --release -p tanks-sim --example coverage -- --curve   # every angle
//! cargo run --release -p tanks-sim --example coverage -- --step 5  # finer sweep
//! cargo run --release -p tanks-sim --example coverage -- t4-char   # one tank
//! ```

use tanks_core::{Assets, GunKind, ShellKind};
use tanks_sim::{armor::Armor, cover};

fn main() {
    let mut step = 15.0_f32;
    let mut curve = false;
    let mut filter = String::new();
    let mut args = std::env::args().skip(1);
    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--step" => {
                step = args
                    .next()
                    .expect("--step needs a value")
                    .parse()
                    .expect("number")
            }
            "--curve" => curve = true,
            _ => filter = arg,
        }
    }
    let assets = Assets::load(Assets::folder()).unwrap_or_else(|e| panic!("{e}"));
    println!(
        "{:34} {:>4} {:>5} {:>5} {:>6} {:>6} {:>6} {:>6}",
        "tank", "tier", "pen", "best", "cover", "front", "aslant", "side"
    );
    for tank in &assets.tanks {
        if !filter.is_empty() && !tank.shape.id.contains(&filter) {
            continue;
        }
        // The middle one of the tier's guns, with its first shell (as plates.rs).
        // Tiers without a cannon (tier 1) use any gun instead.
        let pool = |cannon_only: bool| {
            let mut guns: Vec<(f32, f32)> = assets
                .tanks
                .iter()
                .filter(|t| t.shape.tier == tank.shape.tier)
                .filter(|t| !cannon_only || t.shape.guns[0].kind == GunKind::Cannon)
                .filter_map(|t| {
                    let shell = t.stats.guns.first()?.shells.first()?;
                    (shell.kind != ShellKind::He).then_some((shell.pen[0], t.shape.guns[0].caliber))
                })
                .collect();
            guns.sort_by(|a, b| a.0.total_cmp(&b.0));
            guns
        };
        let mut guns = pool(true);
        if guns.is_empty() {
            guns = pool(false);
        }
        let Some(&(pen, caliber)) = guns.get(guns.len() / 2) else {
            continue;
        };
        let armor = Armor::new(&tank.shape);
        let turrets = vec![0.0; tank.shape.turrets.len()];
        // Share of hitting rays the plate stopped or bounced at this angle.
        let coverage = |degrees: f32| {
            100.0
                * cover::share(
                    tank,
                    &armor,
                    degrees.to_radians(),
                    &turrets,
                    (pen, caliber),
                    0.1,
                )
        };
        let mut sweep = Vec::new();
        let mut deg = 0.0;
        while deg < 360.0 {
            sweep.push((deg, coverage(deg)));
            deg += step;
        }
        // Best covered angle; on a tie the smaller angle wins.
        let (best_deg, best_cover) = sweep
            .iter()
            .copied()
            .max_by(|a, b| a.1.total_cmp(&b.1).then(b.0.total_cmp(&a.0)))
            .unwrap();
        println!(
            "{:34} {:>4} {:>5.0} {:>4.0}° {:>5.0}% {:>5.0}% {:>6.0}% {:>5.0}%",
            tank.shape.id,
            tank.shape.tier,
            pen,
            best_deg,
            best_cover,
            coverage(0.0),
            coverage(35.0),
            coverage(90.0)
        );
        // How bots stand: with the turret to the enemy.
        let [left, right] = cover::stances(tank, &armor, (pen, caliber));
        let say =
            |s: cover::Stance| format!("{:.0}° {:.0}%", s.bearing.to_degrees(), s.cover * 100.0);
        println!("      bots: enemy {} or {}", say(left), say(right));
        if curve {
            for (deg, cover) in &sweep {
                println!("      {:>3.0}°  cover {:>3.0}%", deg, cover);
            }
        }
    }
}
