//! Plays whole battles between bots on a made-up map with houses, so that the
//! simulation can be checked without the game's assets.

use std::{collections::BTreeMap, sync::Arc};

use glam::{Vec2, Vec3};
use tanks_core::{map::*, tank::*, *};
use tanks_sim::{Battle, DT, Entry, Event, Ground, Hit, Input, nav::Nav};

fn cuboid(node: &str, min: Vec3, max: Vec3, front: f32, side: f32) -> Plates {
    let p = |i: usize| {
        let pick = |bit: usize, a: f32, b: f32| if i >> bit & 1 == 0 { a } else { b };
        Vec3::new(
            pick(0, min.x, max.x),
            pick(1, min.y, max.y),
            pick(2, min.z, max.z),
        )
    };
    let faces = [
        ([0, 2, 3, 1], front),
        ([5, 7, 6, 4], side),
        ([4, 6, 2, 0], side),
        ([1, 3, 7, 5], side),
        ([2, 6, 7, 3], side / 2.0),
        ([4, 0, 1, 5], side / 2.0),
    ];
    let mut tris = Vec::new();
    for ([a, b, c, d], t) in faces {
        tris.push((a, b, c, t));
        tris.push((a, c, d, t));
    }
    Plates {
        node: node.into(),
        layer: Layer::Main,
        points: (0..8).map(p).collect(),
        tris,
    }
}

fn tank() -> Arc<Tank> {
    let v = Vec3::new;
    let module = |kind, min, max| ModuleBox {
        kind,
        node: "hull".into(),
        min,
        max,
    };
    let shape = TankShape {
        id: "test".into(),
        name: "Test".into(),
        tier: 5,
        mass: 16000.0,
        bounds: Bounds {
            min: v(-1.4, 0.0, -2.7),
            max: v(1.4, 2.4, 2.7),
        },
        tracks: Tracks {
            gauge: 2.3,
            width: 0.45,
            length: 3.8,
            turn: 0.0,
        },
        turrets: vec![TurretShape {
            parent: -1,
            pos: v(0.0, 1.5, 0.0),
            yaw: [-180.0, 180.0],
        }],
        guns: vec![GunShape {
            turret: 0,
            pos: v(0.0, 0.4, -0.8),
            pitch: [-8.0, 20.0],
            yaw: [0.0; 2],
            muzzle: v(0.0, 0.0, -2.6),
            tubes: Vec::new(),
            caliber: 75.0,
            kind: GunKind::Cannon,
        }],
        armor: vec![
            cuboid("hull", v(-1.0, 0.4, -2.6), v(1.0, 1.5, 2.6), 60.0, 30.0),
            cuboid("turret-0", v(-0.8, 0.0, -0.9), v(0.8, 0.8, 0.9), 70.0, 35.0),
        ],
        modules: vec![
            module(ModuleKind::Engine, v(-0.6, 0.5, 1.2), v(0.6, 1.2, 2.4)),
            module(ModuleKind::Ammo, v(-0.8, 0.5, -0.5), v(-0.3, 1.0, 0.5)),
            module(ModuleKind::TrackL, v(-1.4, 0.0, -2.3), v(-1.0, 0.9, 2.3)),
            module(ModuleKind::TrackR, v(1.0, 0.0, -2.3), v(1.4, 0.9, 2.3)),
        ],
    };
    let shell = ShellStats {
        kind: ShellKind::Ap,
        pen: [100.0, 80.0],
        damage: 110.0,
        module_damage: 90.0,
        velocity: 700.0,
        radius: 0.0,
    };
    let stats = TankStats {
        class: Class::Medium,
        hp: 500.0,
        speed: 45.0,
        reverse: 18.0,
        power: 220.0,
        hull_turn: 40.0,
        turret_turn: 35.0,
        moving_spread: 4.2,
        view_range: 350.0,
        concealment: Concealment {
            still: 0.2,
            moving: 0.1,
            fired: 0.05,
        },
        guns: vec![GunStats {
            reload: 5.0,
            burst: 1,
            burst_gap: 0.0,
            aim_time: 2.0,
            dispersion: 0.4,
            gun_turn: 30.0,
            ammo: 60,
            shells: vec![shell],
        }],
        modules: BTreeMap::from(ModuleKind::ALL.map(|k| (k, 120.0))),
    };
    Arc::new(Tank::new(shape, stats, false))
}

/// 480 m across, with a town of 6 by 5 houses in the middle.
fn map() -> MapDef {
    let size = 241;
    let spawns = |z: f32, yaw: f32| {
        let at = |i: usize| SpawnDef {
            pos: Vec2::new(i as f32 * 12.0 - 84.0, z),
            yaw,
        };
        (0..15).map(at).collect()
    };
    let mut objects = Vec::new();
    for (x, z) in (0..30).map(|i| (i % 6, i / 6)) {
        objects.push(ObjectDef {
            model: String::new(),
            pos: Vec3::new(x as f32 * 22.0 - 55.0, 0.0, z as f32 * 24.0 - 48.0),
            yaw: 0.0,
            scale: 1.0,
            kind: ObjectKind::Solid,
            crown: Vec::new(),
            hide: None,
            boxes: vec![BoxDef {
                center: Vec3::Y * 4.0,
                half: Vec3::new(7.0, 4.0, 8.0),
                yaw: 0.0,
            }],
        });
    }
    let base = |z: f32| BaseDef {
        pos: Vec2::new(0.0, z),
        radius: 25.0,
    };
    let route = |x: f32| Route {
        name: String::new(),
        draw: 0.0,
        points: [(0.0, 180.0), (x, 90.0), (x, 0.0), (x, -90.0), (0.0, -180.0)]
            .map(Vec2::from)
            .into(),
    };
    MapDef {
        id: "test".into(),
        name: "Test".into(),
        about: String::new(),
        size,
        cell: 2.0,
        water: None,
        sun: Sun {
            yaw: 0.0,
            pitch: 45.0,
        },
        look: String::new(),
        ground: GroundFile {
            file: String::new(),
            kinds: vec![GroundKind::Grass],
        },
        teams: vec![
            TeamDef {
                base: base(180.0),
                spawns: spawns(200.0, 0.0),
            },
            TeamDef {
                base: base(-180.0),
                spawns: spawns(-200.0, 180.0),
            },
        ],
        objects,
        hides: Vec::new(),
        routes: vec![route(-110.0), route(0.0), route(110.0)],
        heights: vec![0.0; size * size],
        kinds: vec![0; size * size],
    }
}

fn battle(skills: BotSkill, seed: u64) -> Battle {
    let tank = tank();
    let entry = |i: usize| Entry {
        name: format!("bot {i}"),
        team: (i % 2) as u8,
        tank: tank.clone(),
        bot: true,
    };
    let rules = Rules {
        countdown: 0,
        bot_skill: skills,
        ..Rules::default()
    };
    Battle::new(map(), rules, (0..14).map(entry).collect(), seed)
}

#[test]
fn ways_lead_through_the_streets() {
    let ground = Ground::new(map());
    let nav = Nav::new(&ground);
    let path = nav
        .path(Vec2::new(0.0, 100.0), Vec2::new(0.0, -100.0), 1.4, &[])
        .unwrap();
    let long: f32 = path.windows(2).map(|w| w[0].distance(w[1])).sum();
    assert!(long < 230.0, "{long} m is a way round the town");
    for w in path.windows(2) {
        assert!(nav.straight(w[0], w[1], 1.4), "{w:?} runs into a house");
    }
}

#[test]
fn bots_fight_to_the_end_and_never_get_stuck() {
    let mut b = battle(BotSkill::Normal, 7);
    let (mut fired, mut pierced, mut struck) = (0, 0, 0);
    let mut still = vec![0.0f32; b.vehicles.len()];
    let start = std::time::Instant::now();
    let mut worst = 0.0f32;
    while b.winner.is_none() {
        let t = std::time::Instant::now();
        b.step(DT);
        worst = worst.max(t.elapsed().as_secs_f32() * 1000.0);
        for e in b.take_events() {
            match e {
                Event::Fired { .. } => fired += 1,
                Event::Impact {
                    hit: Hit::Pierced, ..
                } => pierced += 1,
                Event::Impact { tank: Some(_), .. } => struck += 1,
                _ => {}
            }
        }
        for (s, v) in still.iter_mut().zip(&b.vehicles) {
            let wants = v.input.throttle.abs() > 0.3 && v.health().tracks;
            *s = if wants && v.body.speed.abs() < 0.3 {
                *s + DT
            } else {
                0.0
            };
            assert!(*s < 12.0, "{} is stuck at {}", v.name, v.body.pos);
        }
    }
    let real = start.elapsed().as_secs_f32();
    println!(
        "{:?} after {:.0} s: {fired} shots, {pierced} pierced, {struck} did not; \
         {:.2} ms a step, {worst:.1} at worst",
        b.winner,
        b.time,
        real * 1000.0 / (b.time / DT)
    );
    assert!(b.time < 890.0, "nobody won");
    assert!(pierced > struck / 2, "the bots do not find the weak spots");
}

#[test]
fn a_partly_used_magazine_can_be_reloaded() {
    let mut own = Tank::clone(&tank());
    let gun = &mut own.stats.guns[0];
    (gun.reload, gun.burst, gun.burst_gap) = (14.0, 3, 2.0);
    let mut b = battle(BotSkill::Easy, 1);
    let v = &mut b.vehicles[0];
    v.tank = Arc::new(own);
    v.guns[0].burst_left = 3;
    // A full one is left alone.
    v.input = Input {
        reload: true,
        ..Input::default()
    };
    assert!(!v.pull(0, 0.1, true) && v.guns[0].reload == 0.0);
    v.input = Input {
        fire: true,
        ..Input::default()
    };
    assert!(v.pull(0, 0.1, true));
    assert_eq!(v.guns[0].burst_left, 2);
    v.input = Input {
        reload: true,
        ..Input::default()
    };
    v.pull(0, 0.1, true);
    assert_eq!(v.guns[0].burst_left, 3);
    // Holding the key does not start it over.
    v.pull(0, 0.1, true);
    assert!(
        (v.guns[0].reload - 9.8).abs() < 0.01,
        "{}",
        v.guns[0].reload
    );
}

#[test]
fn a_second_cannon_loads_the_kind_the_main_gun_loads() {
    let mut own = Tank::clone(&tank());
    let ap = own.stats.guns[0].shells[0];
    let of = |kind| tanks_core::tank::ShellStats { kind, ..ap };
    use tanks_core::ShellKind::{Ap, Apcr, He};
    own.stats.guns[0].shells = vec![of(Ap), of(Apcr), of(He)];
    (own.shape.guns[0].kind, own.shape.guns[0].caliber) = (GunKind::Cannon, 75.0);
    own.shape.guns.push(own.shape.guns[0].clone());
    own.shape.guns[1].caliber = 45.0;
    own.stats.guns.push(own.stats.guns[0].clone());
    own.stats.guns[1].shells = vec![of(Ap), of(He)];
    let mut b = battle(BotSkill::Easy, 1);
    let v = &mut b.vehicles[0];
    v.guns.push(v.guns[0].clone());
    v.tank = Arc::new(own);
    for (chosen, loaded) in [(0, 0), (2, 1), (1, 0)] {
        v.input = Input {
            shell: chosen,
            ..Input::default()
        };
        v.pull(1, 0.1, true);
        assert_eq!(v.guns[1].shell, loaded);
    }
}

#[test]
fn twin_machine_guns_fire_together_and_twin_cannons_in_turn() {
    for (kind, together) in [(GunKind::Hmg, true), (GunKind::Cannon, false)] {
        let mut twin = Tank::clone(&tank());
        twin.shape.guns[0].kind = kind;
        twin.shape.guns.push(twin.shape.guns[0].clone());
        twin.stats.guns.push(twin.stats.guns[0].clone());
        let mut b = battle(BotSkill::Easy, 1);
        let v = &mut b.vehicles[0];
        v.tank = Arc::new(twin);
        v.guns.push(v.guns[0].clone());
        v.input = Input {
            fire: true,
            ..Input::default()
        };
        assert!(v.pull(0, DT, true));
        v.kick(0);
        assert_eq!(v.pull(1, DT, true), together, "{kind:?}");
    }
}

#[test]
fn top_speed_widens_the_aim_as_the_tank_says() {
    let b = battle(BotSkill::Normal, 7);
    let ground = Ground::new(map());
    for wide in [1.0, 3.0, 4.2] {
        let mut v = b.vehicles[0].clone();
        Arc::make_mut(&mut v.tank).stats.moving_spread = wide;
        let top = v.tank.stats.speed / 3.6;
        v.input.throttle = 1.0;
        v.input.aim = v.center() + v.bore(0) * 1e5;
        let start = v.body.clone();
        // Long enough for the aim to close as far as driving lets it.
        for _ in 0..(12.0 / DT) as usize {
            v.body = start.clone();
            v.body.speed = top;
            v.step(&ground, DT);
        }
        let bloom = v.guns[0].bloom;
        assert!((bloom - wide).abs() < 0.1, "{bloom} and not {wide}");
    }
}
