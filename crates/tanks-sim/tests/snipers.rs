//! Whether bots get out of the way of an enemy that strikes them from where nobody sees it.

use glam::Vec3;
use tanks_core::{Assets, Rules};
use tanks_sim::{Battle, DT, Entry, geom::facing, nav::above};

/// Strikes bots on their way from far ahead, and looks whether they are still in that line 7 s
/// later, when he has loaded. Gives how many are, and of how many.
fn still_there(notice: bool, map: &str, seed: u64) -> (u32, u32) {
    let assets = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
    let tanks = [
        "t6-smk",
        "t6-skoda-t-25",
        "t7-pz-47",
        "t6-t-11",
        "t6-m5-stuart-90",
    ];
    let entry = |id: &str, team, bot| Entry {
        name: String::new(),
        team,
        tank: assets.tank(id).unwrap().clone(),
        bot,
    };
    let mut entries: Vec<_> = tanks.iter().map(|id| entry(id, 0, true)).collect();
    entries.push(entry("t6-jagdpanzer-38t", 1, false));
    let mut b = Battle::new(
        assets.map(map).unwrap(),
        Rules {
            countdown: 0,
            ..Rules::default()
        },
        entries,
        seed,
    );
    let (mut there, mut all) = (0, 0);
    let mut shots: Vec<(usize, Vec3, f32)> = Vec::new();
    let (mut next, mut turn) = (20.0, 0);
    while b.time < 90.0 && b.winner.is_none() {
        b.step(DT);
        shots.retain(|(i, eye, when)| {
            let over = b.time - when > 7.0;
            if over {
                there += b.ground.clear(*eye, b.vehicles[*i].center()) as u32;
                all += 1;
            }
            !over
        });
        if b.time < next {
            continue;
        }
        next = b.time + 8.0;
        // One after another, as one enemy would.
        turn += 1;
        for i in (0..5).map(|k| (turn + k) % 5) {
            let v = &b.vehicles[i];
            let (here, ahead) = (v.body.flat(), facing(v.body.yaw));
            let far = (15..40).map(|k| above(&b.ground, here + ahead * k as f32 * 10.0, 2.2));
            let Some(eye) = far.filter(|p| b.ground.clear(*p, v.center())).last() else {
                continue;
            };
            shots.push((i, eye, b.time));
            if notice {
                b.vehicles[i].shot = Some((5, eye - v.body.pos, b.time));
            }
            break;
        }
    }
    (there, all)
}

#[test]
fn bots_leave_the_line_of_an_unseen_enemy() {
    let share = |notice| {
        let jobs = ["chmelnice", "vylov"]
            .into_iter()
            .flat_map(|m| (0..5).map(move |s| (m, s)));
        let all: Vec<_> = jobs.map(|(m, s)| still_there(notice, m, s)).collect();
        let (there, of) = all.iter().fold((0, 0), |a, b| (a.0 + b.0, a.1 + b.1));
        println!(
            "{there} of {of} still in the line, {}",
            if notice { "struck" } else { "driving on" }
        );
        there as f32 / of.max(1) as f32
    };
    let (on, struck) = (share(false), share(true));
    assert!(struck < on * 0.6, "{struck} against {on}");
}
