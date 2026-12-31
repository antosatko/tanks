//! Guns hit what they are pointed at, also those beside the middle of their turret.

use glam::{Vec2, Vec3};
use tanks_core::{Assets, GroundKind, GunKind, MapDef, Rules};
use tanks_sim::{Battle, DT, Entry, Input, drive::Body, gunnery};

#[test]
fn shells_land_where_the_player_points() {
    let assets = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
    let mut map: MapDef = assets.map(&assets.maps[0]).unwrap();
    map.heights.fill(0.0);
    (map.water, map.routes, map.objects) = (None, Vec::new(), Vec::new());
    let road = map.ground.kinds.iter().position(|k| *k == GroundKind::Road);
    map.kinds.fill(road.unwrap() as u8);
    for tank in &assets.tanks {
        let entry = |team| Entry {
            name: String::new(),
            team,
            tank: tank.clone(),
            bot: false,
        };
        let rules = Rules {
            countdown: 0,
            ..Rules::default()
        };
        let mut b = Battle::new(map.clone(), rules, vec![entry(0), entry(1)], 3);
        for (i, at) in [Vec2::ZERO, Vec2::splat(200.0)].into_iter().enumerate() {
            let v = &mut b.vehicles[i];
            v.body = Body::new(&b.ground, &v.tank, at, 0.0);
        }
        for far in [25.0, 100.0] {
            // Little to the side, for guns without a turret.
            let aim = Vec3::new(-0.05 * far, 1.5, -far);
            for _ in 0..(6.0 / DT) as usize {
                let input = Input {
                    aim,
                    ..Input::default()
                };
                b.set_input(0, input);
                b.step(DT);
            }
            // Of several main guns, the middle between them.
            let v = &b.vehicles[0];
            let main = |i: usize| tank.is_main(i);
            let mut pos = tank.middle(main, |i| {
                v.places.guns[i].transform_point3(tank.shape.guns[i].muzzle)
            });
            let ahead = tank.middle(main, |i| v.places.guns[i].transform_vector3(Vec3::NEG_Z));
            let mut vel = ahead.normalize() * v.shell(0).velocity;
            let way = (aim - pos).with_y(0.0).normalize();
            loop {
                let step = gunnery::fly(&mut pos, &mut vel, 0.005);
                let over = (pos - aim).dot(way);
                if over >= 0.0 {
                    pos -= step * (over / step.dot(way));
                    break;
                }
            }
            let miss = pos - aim;
            let id = &tank.shape.id;
            let side = miss.with_y(0.0).length();
            assert!(side < 0.05, "{id} at {far} m: {side:.2} m beside");
            // Flames fall short that far away.
            if tank.shape.guns[0].kind != GunKind::Flame {
                assert!(miss.y.abs() < 0.05, "{id} at {far} m: {:.2} m high", miss.y);
            }
        }
    }
}
