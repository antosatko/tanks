//! Whether bots guess well where unseen enemies are, and do not stand around for nothing.

use tanks_core::{Assets, Rules};
use tanks_sim::{Battle, DT, Entry, bots::Hunch};

/// Seconds a tank stands around before it could meet anybody, and how many of the guesses are near.
fn start(hunch: Option<Hunch>, map: usize) -> (f32, f32) {
    let assets = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
    let tanks = [
        "t6-smk",
        "t6-skoda-t-25",
        "t6-jagdpanzer-38t",
        "t6-pz-hb-155",
    ];
    let entries = tanks.iter().flat_map(|id| {
        [0, 1].map(|team| Entry {
            name: String::new(),
            team,
            tank: assets.tank(id).unwrap().clone(),
            bot: true,
        })
    });
    let rules = Rules {
        countdown: 0,
        ..Rules::default()
    };
    let mut b = Battle::new(
        assets.map(&assets.maps[map]).unwrap(),
        rules,
        entries.collect(),
        5,
    );
    b.tune_bots([hunch; 2], 5);
    let (mut stood, mut right, mut looks) = (0.0, 0.0, 0.0);
    // After about 25 s the first stop at lookouts, for good reason.
    while b.time < 45.0 && b.winner.is_none() {
        b.step(DT);
        let idle = b
            .vehicles
            .iter()
            .filter(|v| b.time < 25.0 && v.alive() && v.seen <= 0.0 && v.body.speed.abs() < 0.5);
        stood += idle.count() as f32 * DT / 8.0;
        if let Some(share) = b.guessed(0, 100.0) {
            (right, looks) = (right + share, looks + 1.0);
        }
    }
    (stood, right / f32::max(looks, 1.0))
}

#[test]
fn bots_do_not_wait_where_nobody_can_be() {
    let maps = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets"))
        .unwrap()
        .maps
        .len();
    let mean = |hunch| {
        let all: Vec<_> = (0..maps).map(|map| start(hunch, map)).collect();
        (
            all.iter().map(|a| a.0).sum::<f32>() / maps as f32,
            all.iter().map(|a| a.1).sum::<f32>() / maps as f32,
        )
    };
    let (old, _) = mean(None);
    let (new, right) = mean(Some(Hunch::default()));
    println!(
        "stood {old:.1} s without guesses, {new:.1} s with them; {:.0}% of the guesses near",
        right * 100.0
    );
    assert!(new < old * 0.4, "{new} s against {old} s");
    assert!(right > 0.3, "{right}");
}
