//! From how far tanks see each other, and what foliage does about it.

use glam::{Quat, Vec2, Vec3, Vec3Swizzles};
use tanks_core::{
    Assets, Hide, Rules,
    map::{ObjectDef, ObjectKind},
};
use tanks_sim::{
    Battle, DT, Down, Entry, Felled, Ground,
    vehicle::{FLASH, Vehicle},
};

/// Two tanks on a bare field, `apart` metres from each other, with bushes that
/// stand `off` metres before the second one.
fn field(apart: f32, bushes: &[(Hide, f32)]) -> Battle {
    let assets = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
    let mut map = assets.map(&assets.maps[0]).unwrap();
    map.heights.fill(0.0);
    (map.water, map.routes) = (None, Vec::new());
    let mut bush = map
        .objects
        .iter()
        .find(|o| o.kind == ObjectKind::Decor && o.hide.is_some())
        .unwrap()
        .clone();
    (bush.yaw, bush.scale) = (0.0, 1.0);
    bush.boxes.truncate(1);
    // Wide and high enough for the whole tank, whatever the bush is like.
    bush.boxes[0].half.x = 6.0;
    (bush.boxes[0].center.y, bush.boxes[0].half.y) = (0.0, 3.0);
    map.objects = bushes
        .iter()
        .map(|(hide, off)| {
            let mut b = bush.clone();
            (b.hide, b.pos) = (Some(*hide), Vec3::new(0.0, 0.0, off - apart));
            b
        })
        .collect();
    let entry = |team| Entry {
        name: String::new(),
        team,
        tank: assets.tank("t6-skoda-t-25").unwrap().clone(),
        bot: false,
    };
    let rules = Rules {
        countdown: 0,
        ..Rules::default()
    };
    let mut b = Battle::new(map, rules, vec![entry(0), entry(1)], 3);
    for (v, z) in b.vehicles.iter_mut().zip([0.0, -apart]) {
        (v.body.pos.x, v.body.pos.z, v.body.yaw) = (0.0, z, 0.0);
    }
    b.step(DT);
    for v in &mut b.vehicles {
        (v.body.speed, v.quiet) = (0.0, 100.0);
    }
    b
}

/// The farthest it is seen from, to 5 m.
fn reach(bushes: &[(Hide, f32)], change: impl Fn(&mut Vehicle)) -> f32 {
    let seen = |d: &f32| {
        let mut b = field(*d, bushes);
        change(&mut b.vehicles[1]);
        b.sees(&b.vehicles[0], &b.vehicles[1])
    };
    let (mut low, mut high) = (45.0, 600.0);
    while high - low > 5.0 {
        let middle = (low + high) / 2.0;
        *(if seen(&middle) { &mut low } else { &mut high }) = middle;
    }
    low
}

fn fired(v: &mut Vehicle) {
    v.quiet = 0.0;
}

#[test]
fn standing_hides_best_and_firing_worst() {
    let view = field(100.0, &[]).vehicles[0].view_range();
    let still = reach(&[], |_| {});
    let moving = reach(&[], |v| v.body.speed = 5.0);
    let shot = reach(&[], fired);
    println!("view {view}: still {still:.0}, moving {moving:.0}, fired {shot:.0}");
    assert!(still + 15.0 < moving && moving + 10.0 < shot && shot < view);
}

#[test]
fn denser_bushes_hide_better_and_two_better_than_one() {
    let open = reach(&[], |_| {});
    let one = [Hide::Light, Hide::Medium, Hide::Dense].map(|h| reach(&[(h, 20.0)], |_| {}));
    println!("open {open:.0}, light, medium, dense {one:.0?}");
    for (h, d) in [Hide::Light, Hide::Medium, Hide::Dense]
        .into_iter()
        .zip(one)
    {
        assert!((d - open * h.share()).abs() < 8.0, "{h:?}: {d}");
    }
    let two = reach(&[(Hide::Light, 20.0), (Hide::Light, 26.0)], |_| {});
    assert!((two - open * 0.49).abs() < 8.0, "{two}");
}

#[test]
fn a_shot_gives_away_who_sits_in_a_bush_but_not_who_stands_well_behind_it() {
    let open = reach(&[], fired);
    let near = reach(&[(Hide::Dense, 8.0)], fired);
    let far = reach(&[(Hide::Dense, 22.0)], fired);
    println!("fired: open {open:.0}, bush at 8 m {near:.0}, at 22 m {far:.0}");
    assert!((near - open).abs() < 6.0);
    assert!(far < open * 0.4);
    // It passes.
    let later = reach(&[(Hide::Dense, 8.0)], |v| v.quiet = FLASH + 0.1);
    assert!(later < open * 0.4);
}

#[test]
fn who_sits_in_a_bush_sees_out_of_it() {
    // The bush is 6 m before the one who looks.
    let mut b = field(200.0, &[(Hide::Dense, 194.0)]);
    assert!(b.sees(&b.vehicles[0], &b.vehicles[1]));
    assert!(!b.sees(&b.vehicles[1], &b.vehicles[0]));
    b.vehicles[0].body.pos.z += 20.0;
    b.step(DT);
    b.vehicles[1].quiet = 100.0;
    assert!(
        !b.sees(&b.vehicles[0], &b.vehicles[1]),
        "from farther back it is in the way"
    );
}

#[test]
fn a_felled_tree_hides_where_it_lies() {
    let assets = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
    let mut map = assets.map(&assets.maps[0]).unwrap();
    map.heights.fill(0.0);
    let mut tree = map.objects.iter().find(|o| !o.crown.is_empty());
    let mut tree = tree.take().unwrap().clone();
    (tree.pos, tree.yaw, tree.scale) = (Vec3::ZERO, 30.0, 1.0);
    map.objects = vec![tree];
    let ground = Ground::new(map);
    let [standing] = &ground.leaves[..] else {
        panic!("one crown")
    };
    let mut felled = Down::default();
    felled.add(&ground, Felled::pushed(&ground, 0, Vec2::new(0.6, 0.8)));
    let lying = &felled.crowns[0];
    let (up, down) = (standing.whole.center, lying.whole.center);
    // It lies as far away as it was high, and still on the ground.
    assert!(
        (down.with_y(0.0).length() - up.y).abs() < 1.5,
        "{up} {down}"
    );
    assert!((0.5..up.y).contains(&down.y));
    // It falls the way it was pushed.
    let way = down.with_y(0.0).normalize();
    assert!(way.dot(Vec3::new(0.6, 0.0, 0.8)) > 0.99, "{way}");
    let through = |p: Vec3, crushed: &Down| {
        // Across the way it fell.
        let far = Vec3::new(-0.8, 0.0, 0.6) * 60.0;
        ground.veil(p - far, p + far, [0.0, 0.0], crushed)
    };
    let hides = standing.share;
    assert_eq!(
        [through(up, &Down::default()), through(up, &felled)],
        [hides, 1.0]
    );
    assert_eq!(through(down, &felled), hides);
    // Tanks fell the stem, not the crown.
    assert!(
        ground
            .crush
            .iter()
            .all(|b| b.half.x < 0.5 && b.half.z < 0.5)
    );
}

#[test]
fn what_is_run_over_lies_flat_and_away_from_the_tank() {
    let assets = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
    let mut map = assets.map("chmelnice").unwrap();
    map.heights.fill(0.0);
    let mut kinds: Vec<_> = Vec::new();
    for o in map.objects.iter().filter(|o| o.kind == ObjectKind::Crush) {
        if o.crown.is_empty() && kinds.iter().all(|k: &ObjectDef| k.model != o.model) {
            kinds.push(o.clone());
        }
    }
    assert!(kinds.len() >= 3);
    for (k, o) in kinds.iter_mut().enumerate() {
        (o.pos, o.yaw) = (Vec3::X * k as f32 * 40.0, k as f32 * 35.0);
    }
    map.objects = kinds;
    let ground = Ground::new(map);
    for (k, b) in ground.crush.iter().enumerate() {
        let o = &ground.map.objects[k];
        for push in (0..8).map(|i| Vec2::from_angle(i as f32 * 0.8 + 0.1)) {
            let felled = Felled::pushed(&ground, k as u32, push);
            assert!(felled.way().dot(push) > -0.01, "{}: {push}", o.model);
            let fall = felled.fall(&ground);
            let rest = Quat::from_rotation_y(b.turn.to_angle());
            let (pos, turned) = fall.at(b.center, rest, fall.angle);
            let half = [Vec3::X, Vec3::Y, Vec3::Z]
                .map(|a| (turned * (a * b.half)).y.abs())
                .iter()
                .sum::<f32>();
            // It lies on the land, on its broad side.
            assert!((pos.y - half).abs() < 0.2, "{}: {} {half}", o.model, pos.y);
            // Posts may roll on any side.
            let slim = b.half.xz().max_element() * 2.0 < b.half.y;
            let low = if slim {
                b.half.xz().length()
            } else {
                b.half.min_element()
            };
            assert!(half < low + 0.2, "{}: {half} high, {:?}", o.model, b.half);
        }
    }
}
