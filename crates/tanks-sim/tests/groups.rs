//! Whether bots cover every flank in small groups that stay together.

use glam::Vec2;
use tanks_core::{Assets, BotSkill, Rules};
use tanks_sim::{Battle, DT, Entry, geom::Dice};

/// On each map: routes a team is on at 40 s, of those there are, and tanks in its largest bunch.
fn spread(skill: BotSkill) -> (f32, f32) {
    let assets = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
    let (mut routes, mut bunch, mut teams) = (0.0, 0.0, 0.0);
    for (n, id) in assets.maps.iter().enumerate() {
        let mut dice = Dice::new(n as u64 + 11);
        let tanks: Vec<_> = assets
            .tanks
            .iter()
            .filter(|t| (4..=6).contains(&t.shape.tier) && !t.special)
            .collect();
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
            bot_skill: skill,
            ..Rules::default()
        };
        let map = assets.map(id).unwrap();
        let ways: Vec<Vec<Vec2>> = map.routes.iter().map(|r| r.points.clone()).collect();
        let mut b = Battle::new(map, rules, entries, n as u64);
        while b.time < 40.0 {
            b.step(DT);
        }
        for team in 0..2 {
            let all = b.vehicles.iter().filter(|v| v.team == team && v.alive());
            let at: Vec<Vec2> = all.map(|v| v.body.flat()).collect();
            let far = |way: &Vec<Vec2>, p: &Vec2| {
                way.iter().map(|w| w.distance(*p)).fold(f32::MAX, f32::min)
            };
            let used = ways.iter().filter(|w| at.iter().any(|p| far(w, p) < 45.0));
            // Seven make four groups, so on more routes than that some stay empty.
            routes += (used.count() as f32 / ways.len().min(4) as f32).min(1.0);
            let near = |p: &Vec2| at.iter().filter(|q| q.distance(*p) < 90.0).count();
            bunch += at.iter().map(near).max().unwrap_or(0) as f32 / at.len().max(1) as f32;
            teams += 1.0;
        }
    }
    (routes / teams, bunch / teams)
}

#[test]
fn bots_cover_every_flank() {
    for skill in [BotSkill::Easy, BotSkill::Normal] {
        let (routes, bunch) = spread(skill);
        println!("{skill:?}: {routes:.2} of the flanks, {bunch:.2} in the largest bunch");
        assert!(routes > 0.8, "{routes}");
        assert!(bunch < 0.5, "{bunch}");
    }
}
