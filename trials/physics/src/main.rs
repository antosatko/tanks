//! Drives the game's tanks over the game's maps with Rapier, and measures what that costs
//! beside the driving the game has: time per tick, bytes per snapshot, and how far a
//! client's prediction is off.
//!
//! `cargo run --release [map]` in this folder.

use std::{collections::VecDeque, hint::black_box, sync::Arc, time::Instant};

use glam::{Quat, Vec2, Vec3, Vec3Swizzles};
use rapier3d::prelude::*;
use serde::Serialize;
use tanks_core::{Assets, Rules, Tank};
use tanks_net::{Own, TankState};
use tanks_sim::{
    Battle, DT, Entry, Ground,
    drive::{Body, Health, Steering},
    geom::{Dice, Rect2, wrap, yaw_of},
};

/// Steps of the engine in one of the server's: springs need short ones.
const SUB: usize = 2;
/// Wheels on each side.
const WHEELS: usize = 6;
const SECONDS: f32 = 90.0;

/// Follows the map's routes there and back, and backs off when stuck.
#[derive(Clone)]
struct Driver {
    way: Vec<Vec2>,
    next: usize,
    slow: f32,
    back: f32,
}

impl Driver {
    fn steer(&mut self, here: Vec2, yaw: f32, speed: f32) -> Steering {
        if self.way[self.next].distance(here) < 14.0 {
            self.next += 1;
            if self.next == self.way.len() {
                self.way.reverse();
                self.next = 0;
            }
        }
        if self.back > 0.0 {
            self.back -= DT;
            return Steering { throttle: -1.0, turn: 0.6 };
        }
        self.slow = if speed.abs() < 0.6 { self.slow + DT } else { 0.0 };
        if self.slow > 3.0 {
            (self.slow, self.back) = (0.0, 2.0);
        }
        let off = wrap(yaw_of(self.way[self.next] - here) - yaw);
        Steering {
            throttle: if off.abs() > 1.0 { 0.0 } else { 1.0 },
            turn: (off * 2.5).clamp(-1.0, 1.0),
        }
    }
}

struct Rig {
    tank: Arc<Tank>,
    body: RigidBodyHandle,
    half: Vec2,
}

struct Phys {
    world: PhysicsWorld,
    rigs: Vec<Rig>,
    /// Things run over, which lie about as bodies of their own.
    loose: Vec<RigidBodyHandle>,
    gone: Vec<bool>,
}

fn half(tank: &Tank) -> Vec2 {
    let b = &tank.shape.bounds;
    let long = (tank.shape.tracks.length * 0.6).min((b.max.z - b.min.z) / 2.0);
    let wide = (tank.shape.tracks.gauge + tank.shape.tracks.width) / 2.0;
    Vec2::new(wide.max(0.7), long.max(1.0))
}

impl Phys {
    fn new(ground: &Ground, tanks: &[(Arc<Tank>, Vec2, f32)]) -> Self {
        let mut world = PhysicsWorld::new();
        world.gravity = Vec3::new(0.0, -9.81, 0.0);
        world.integration_parameters.dt = DT / SUB as f32;
        let n = ground.map.size;
        // Its rows run along Z, its columns along X, and it stores column by column.
        let columns = (0..n).flat_map(|x| (0..n).map(move |z| (x, z)));
        let heights: Vec<f32> = columns.map(|(x, z)| ground.map.heights[z * n + x]).collect();
        let long = ground.map.half() * 2.0;
        let land = rapier3d::parry::utils::Array2::new(n, n, heights);
        let land = ColliderBuilder::heightfield(land, Vec3::new(long, 1.0, long));
        world.colliders.insert(land.friction(0.6));
        for b in &ground.blocks {
            let c = ColliderBuilder::cuboid(b.half.x, b.half.y, b.half.z);
            let at = Pose::from_parts(b.center, Quat::from_rotation_y(b.turn.to_angle()));
            world.colliders.insert(c.position(at).friction(0.3));
        }
        let mut all = Self {
            world,
            rigs: Vec::new(),
            loose: Vec::new(),
            gone: vec![false; ground.map.objects.len()],
        };
        for (tank, at, yaw) in tanks {
            all.add(ground, tank.clone(), *at, *yaw);
        }
        all
    }

    fn add(&mut self, ground: &Ground, tank: Arc<Tank>, at: Vec2, yaw: f32) {
        let half = half(&tank);
        let (low, high) = (0.45, (tank.shape.bounds.max.y * 0.8).max(1.2));
        let up = (high - low) / 2.0;
        let pos = Vec3::new(at.x, ground.height(at) + 0.1, at.y);
        let whole = MassProperties::from_cuboid(1.0, Vec3::new(half.x, up, half.y));
        let share = tank.shape.mass / whole.mass();
        let mass = MassProperties::new(
            Vec3::Y * (low + up * 0.6),
            tank.shape.mass,
            whole.principal_inertia() * share,
        );
        let body = RigidBodyBuilder::dynamic()
            .pose(Pose::from_parts(pos, Quat::from_rotation_y(yaw)))
            .additional_mass_properties(mass)
            .angular_damping(0.4)
            .can_sleep(false);
        let hull = ColliderBuilder::cuboid(half.x, up, half.y)
            .translation(Vec3::Y * (low + up))
            .density(0.0)
            .friction(0.25);
        let body = self.world.bodies.insert(body);
        let (colliders, bodies) = (&mut self.world.colliders, &mut self.world.bodies);
        colliders.insert_with_parent(hull, body, bodies);
        self.rigs.push(Rig { tank, body, half });
    }

    /// The tracks' forces: springs under the hull, grip along and across.
    fn tracks(&mut self, i: usize, s: Steering) {
        let rig = &self.rigs[i];
        let dt = DT / SUB as f32;
        let (shape, stats) = (&rig.tank.shape, &rig.tank.stats);
        let filter = QueryFilter::default().exclude_rigid_body(rig.body);
        let query = self.world.broad_phase.as_query_pipeline(
            self.world.narrow_phase.query_dispatcher(),
            &self.world.bodies,
            &self.world.colliders,
            filter,
        );
        let b = &self.world.bodies[rig.body];
        let place = *b.position();
        let (rot, com) = (place.rotation, b.center_of_mass());
        let (ahead, right, up) = (rot * Vec3::NEG_Z, rot * Vec3::X, rot * Vec3::Y);
        let share = shape.mass / (2 * WHEELS) as f32;
        let (reach, sag) = (0.9, 0.1);
        let k = share * 9.81 / sag;
        let c = 1.2 * (k * share).sqrt();
        let v = b.linvel();
        let speed = v.dot(ahead);
        let top = if s.throttle >= 0.0 { stats.speed } else { stats.reverse } / 3.6;
        let want = s.throttle * top;
        let brakes = s.throttle == 0.0 || want * speed < -0.1;
        let pull = if brakes {
            6.0 * share
        } else {
            stats.power * 750.0 / (2 * WHEELS) as f32 / speed.abs().max(1.2)
        };
        let mut pushes = Vec::with_capacity(2 * WHEELS);
        for side in [-1.0, 1.0] {
            for w in 0..WHEELS {
                let along = (w as f32 / (WHEELS - 1) as f32 - 0.5) * shape.tracks.length;
                let from = place * Vec3::new(side * shape.tracks.gauge / 2.0, reach, along);
                let ray = Ray::new(from, -up);
                let Some((_, hit)) = query.cast_ray_and_get_normal(&ray, reach + sag, true) else {
                    continue;
                };
                let deep = reach + sag - hit.time_of_impact;
                let at = from - up * hit.time_of_impact;
                let own = b.velocity_at_point(at);
                let load = (k * deep - c * own.dot(up)).clamp(0.0, share * 9.81 * 5.0);
                let grip = load * 0.8;
                let f = share * (want - speed) / dt * 0.3;
                let f = f.clamp(-pull, pull).clamp(-grip, grip);
                let across = (-share * v.dot(right) / dt * 0.3).clamp(-grip, grip);
                pushes.push((up * load + ahead * f + right * across, at));
            }
        }
        let on = pushes.len() as f32 / (2 * WHEELS) as f32;
        let spin = b.angvel().dot(up);
        let turn = s.turn * stats.hull_turn.to_radians();
        let most = 4.0 * dt * on;
        let kick = (turn - spin).clamp(-most, most);
        let inertia = shape.mass * (rig.half.length_squared()) / 3.0;
        let handle = rig.body;
        let b = &mut self.world.bodies[handle];
        for (force, at) in pushes {
            // The grip acts at the height of the middle, or tanks would nod too much.
            let at = at.lerp(com, 0.5).with_y(at.y * 0.5 + com.y * 0.5);
            b.apply_impulse_at_point(force * dt, at, true);
        }
        b.apply_torque_impulse(up * kick * inertia, true);
    }

    fn step(&mut self, steering: &[Steering]) {
        for _ in 0..SUB {
            for (i, s) in steering.iter().enumerate() {
                self.tracks(i, *s);
            }
            self.world.step();
        }
    }

    fn view(&self, i: usize) -> (Vec2, f32, f32) {
        let b = &self.world.bodies[self.rigs[i].body];
        let ahead = b.rotation() * Vec3::NEG_Z;
        (b.translation().xz(), yaw_of(ahead.xz()), b.linvel().dot(ahead))
    }

    /// Turns what the tanks run into into loose bodies.
    fn crush(&mut self, ground: &Ground) {
        for i in 0..self.rigs.len() {
            let (at, yaw, speed) = self.view(i);
            let turn = Vec2::from_angle(yaw);
            let mine = Rect2 { center: at, half: self.rigs[i].half, turn };
            let mut hit = Vec::new();
            ground.near_crush(at, mine.half.length(), |b| {
                let block = Rect2 { center: b.center.xz(), half: b.half.xz(), turn: b.turn };
                if !self.gone[b.object as usize] && mine.push_out(&block).is_some() {
                    hit.push(*b);
                }
            });
            for b in hit {
                if std::mem::replace(&mut self.gone[b.object as usize], true) {
                    continue;
                }
                let push = tanks_sim::geom::facing(yaw) * speed * 0.6;
                let place = Pose::from_parts(b.center, Quat::from_rotation_y(b.turn.to_angle()));
                let body = RigidBodyBuilder::dynamic()
                    .pose(place)
                    .linvel(Vec3::new(push.x, 0.5, push.y));
                let body = self.world.bodies.insert(body);
                let c = ColliderBuilder::cuboid(b.half.x, b.half.y, b.half.z).density(150.0);
                let (colliders, bodies) = (&mut self.world.colliders, &mut self.world.bodies);
                colliders.insert_with_parent(c.friction(0.7), body, bodies);
                self.loose.push(body);
            }
        }
    }

    fn state(&self, i: usize) -> Exact {
        let b = &self.world.bodies[self.rigs[i].body];
        Exact {
            pos: b.translation(),
            rot: *b.rotation(),
            vel: b.linvel(),
            spin: b.angvel(),
        }
    }

    fn put(&mut self, i: usize, s: &Exact) {
        let b = &mut self.world.bodies[self.rigs[i].body];
        b.set_position(Pose::from_parts(s.pos, s.rot), true);
        b.set_linvel(s.vel, true);
        b.set_angvel(s.spin, true);
    }
}

/// What the player's own client would need of its tank.
#[derive(Clone, Copy, Serialize)]
struct Exact {
    pos: Vec3,
    rot: Quat,
    vel: Vec3,
    spin: Vec3,
}

/// What others would need of a tank's motion, packed as tightly as the game does.
#[derive(Serialize)]
struct Moving {
    pos: [i16; 3],
    rot: [i16; 3],
    vel: [i16; 3],
    spin: [i8; 3],
}

/// The motion as the game sends it now.
#[derive(Serialize)]
struct Now {
    pos: [i16; 3],
    yaw: i16,
    up: [i8; 2],
    speed: i16,
    spin: i8,
}

#[derive(Serialize)]
struct Loose {
    object: u16,
    pos: [i16; 3],
    rot: [i16; 3],
}

fn size(v: &impl Serialize) -> usize {
    postcard::to_stdvec(v).unwrap().len()
}

fn three(q: Quat) -> [i16; 3] {
    let q = if q.w < 0.0 { -q } else { q };
    [q.x, q.y, q.z].map(|c| (c * 32767.0) as i16)
}

fn metres(v: Vec3) -> [i16; 3] {
    v.to_array().map(|c| (c * 60.0) as i16)
}

/// Mean, the 99th of 100, and the most.
fn sum(mut all: Vec<f32>) -> [f32; 3] {
    all.sort_by(f32::total_cmp);
    let n = all.len().max(1);
    let at = |s: f32| all.get((n as f32 * s) as usize).or(all.last()).copied().unwrap_or(0.0);
    [all.iter().sum::<f32>() / n as f32, at(0.99), at(1.0)]
}

fn show(what: &str, unit: &str, [mean, p99, most]: [f32; 3]) {
    println!("{what:<58} mean {mean:>8.3}  p99 {p99:>8.3}  max {most:>8.3} {unit}");
}

fn since(t: Instant) -> f32 {
    t.elapsed().as_secs_f32() * 1000.0
}

fn field(assets: &Assets, ground: &Ground, count: usize) -> Vec<((Arc<Tank>, Vec2, f32), Driver)> {
    let mut dice = Dice::new(7);
    let tanks: Vec<_> = assets.tanks.iter().filter(|t| (5..=7).contains(&t.shape.tier)).collect();
    (0..count)
        .map(|i| {
            let team = i % 2;
            let spawn = &ground.map.teams[team].spawns[i / 2];
            let routes = &ground.map.routes;
            let mut way = routes[(i / 2) % routes.len()].points.clone();
            if team == 1 {
                way.reverse();
            }
            let tank = tanks[dice.below(tanks.len())].clone();
            let driver = Driver { way, next: 0, slow: 0.0, back: 0.0 };
            ((tank, spawn.pos, spawn.yaw.to_radians()), driver)
        })
        .collect()
}

fn cost(assets: &Assets, ground: &Ground, count: usize) {
    println!("\n{count} tanks, {SECONDS} s of driving");
    let set = field(assets, ground, count);
    let ticks = (SECONDS / DT) as usize;
    let health = Health { engine: 1.0, tracks: true };

    let mut drivers: Vec<_> = set.iter().map(|s| s.1.clone()).collect();
    let mut bodies: Vec<_> = (set.iter()).map(|s| Body::new(ground, &s.0.0, s.0.1, s.0.2)).collect();
    let (mut times, mut far) = (Vec::new(), 0.0);
    for _ in 0..ticks {
        let zip = drivers.iter_mut().zip(&bodies);
        let steer: Vec<_> = zip.map(|(d, b)| d.steer(b.flat(), b.yaw, b.speed)).collect();
        let t = Instant::now();
        for (i, b) in bodies.iter_mut().enumerate() {
            b.step(ground, &set[i].0.0, steer[i], health, DT);
        }
        times.push(since(t));
        far += bodies.iter().map(|b| b.speed.abs() * DT).sum::<f32>();
    }
    show("driving as it is, all tanks", "ms/tick", sum(times));
    println!("  {:.0} m driven per tank", far / count as f32);

    for debris in [false, true] {
        let mut drivers: Vec<_> = set.iter().map(|s| s.1.clone()).collect();
        let spots: Vec<_> = set.iter().map(|s| s.0.clone()).collect();
        let t = Instant::now();
        let mut p = Phys::new(ground, &spots);
        p.step(&vec![Steering::default(); count]);
        let made = since(t);
        let (mut times, mut far, mut awake, mut bytes) = (Vec::new(), 0.0, Vec::new(), Vec::new());
        for _ in 0..ticks {
            let steer: Vec<_> = (drivers.iter_mut().enumerate())
                .map(|(i, d)| {
                    let (at, yaw, speed) = p.view(i);
                    d.steer(at, yaw, speed)
                })
                .collect();
            let t = Instant::now();
            p.step(&steer);
            if debris {
                p.crush(ground);
            }
            times.push(since(t));
            far += (0..count).map(|i| p.view(i).2.abs() * DT).sum::<f32>();
            let moving = p.loose.iter().map(|h| &p.world.bodies[*h]).filter(|b| !b.is_sleeping());
            let sent: Vec<_> = moving
                .enumerate()
                .map(|(i, b)| Loose {
                    object: 1000 + i as u16,
                    pos: metres(b.translation()),
                    rot: three(*b.rotation()),
                })
                .collect();
            awake.push(sent.len() as f32);
            bytes.push(size(&sent) as f32);
        }
        let what = if debris { "Rapier, with loose things" } else { "Rapier, tanks only" };
        show(what, "ms/tick", sum(times));
        let over = (0..count).filter(|i| {
            let b = &p.world.bodies[p.rigs[*i].body];
            (b.rotation() * Vec3::Y).y < 0.4
        });
        println!(
            "  {:.0} m driven per tank, {} turned over, {made:.0} ms to build",
            far / count as f32,
            over.count()
        );
        if debris {
            println!("  {} things run over", p.loose.len());
            show("  of them moving", "", sum(awake));
            show("  bytes a snapshot for those", "B", sum(bytes));
        }
    }
}

/// Many things thrown over at once, as when a team drives through a hop garden.
fn heap(ground: &Ground, count: usize) {
    let mut p = Phys::new(ground, &[]);
    for b in ground.crush.iter().step_by(ground.crush.len() / count).take(count) {
        let place = Pose::from_parts(b.center, Quat::from_rotation_y(b.turn.to_angle()));
        let body = RigidBodyBuilder::dynamic().pose(place).linvel(Vec3::new(3.0, 0.5, 1.0));
        let body = p.world.bodies.insert(body.angvel(Vec3::new(0.5, 0.0, 1.0)));
        let c = ColliderBuilder::cuboid(b.half.x, b.half.y, b.half.z).density(150.0);
        let (colliders, bodies) = (&mut p.world.colliders, &mut p.world.bodies);
        colliders.insert_with_parent(c.friction(0.7), body, bodies);
        p.loose.push(body);
    }
    let (mut times, mut moving) = (Vec::new(), Vec::new());
    for _ in 0..300 {
        let t = Instant::now();
        p.step(&[]);
        times.push(since(t));
        let all = p.loose.iter().map(|h| &p.world.bodies[*h]);
        moving.push(all.filter(|b| !b.is_sleeping()).count() as f32);
    }
    println!("\n{count} loose things at once, 10 s");
    show("Rapier", "ms/tick", sum(times));
    show("moving", "", sum(moving.clone()));
    let bytes = moving.iter().map(|m| m * 17.6).collect();
    show("bytes a snapshot", "B", sum(bytes));
}

/// How far a client is off that starts from a snapshot `late` ticks old and repeats its own
/// inputs since, and how long that takes.
fn predict(assets: &Assets, ground: &Ground, late: usize) {
    println!("\nPrediction over {late} ticks ({:.0} ms)", late as f32 * DT * 1000.0);
    let count = 14;
    let set = field(assets, ground, count);
    let mut drivers: Vec<_> = set.iter().map(|s| s.1.clone()).collect();
    let spots: Vec<_> = set.iter().map(|s| s.0.clone()).collect();
    let mut server = Phys::new(ground, &spots);
    let mut client = Phys::new(ground, &spots);
    let mut past: VecDeque<(Vec<Exact>, Vec<Steering>)> = VecDeque::new();
    let (mut off, mut times) = (Vec::new(), Vec::new());
    let still = vec![Steering::default(); count];
    client.step(&still);
    for tick in 0..(SECONDS / DT) as usize {
        let steer: Vec<_> = (drivers.iter_mut().enumerate())
            .map(|(i, d)| {
                let (at, yaw, speed) = server.view(i);
                d.steer(at, yaw, speed)
            })
            .collect();
        let states = (0..count).map(|i| server.state(i)).collect();
        past.push_back((states, steer.clone()));
        server.step(&steer);
        if past.len() > late {
            past.pop_front();
        }
        if past.len() < late || tick % 3 != 0 {
            continue;
        }
        let me = tick / 3 % count;
        // The others go on as they were last seen to.
        for (i, s) in past[0].0.iter().enumerate() {
            let body = client.rigs[i].body;
            let kind = if i == me {
                RigidBodyType::Dynamic
            } else {
                RigidBodyType::KinematicVelocityBased
            };
            client.world.bodies[body].set_body_type(kind, true);
            client.put(i, s);
        }
        let t = Instant::now();
        client.put(me, &past[0].0[me]);
        for (_, inputs) in &past {
            for _ in 0..SUB {
                client.tracks(me, inputs[me]);
                client.world.step();
            }
        }
        times.push(since(t));
        off.push(client.state(me).pos.distance(server.state(me).pos));
    }
    show("Rapier: off by", "m", sum(off));
    show("Rapier: time for each snapshot", "ms", sum(times));

    let entries = set.iter().enumerate().map(|(i, s)| Entry {
        name: String::new(),
        team: (i % 2) as u8,
        tank: s.0.0.clone(),
        bot: true,
    });
    let rules = Rules { countdown: 0, ..Rules::default() };
    let map = assets.map(&ground.map.id).unwrap();
    let mut b = Battle::new(map, rules, entries.collect(), 3);
    let mut past = VecDeque::new();
    let (mut off, mut times, mut whole) = (Vec::new(), Vec::new(), Vec::new());
    let (mut views, mut own) = (Vec::new(), Vec::new());
    for tick in 0..(SECONDS / DT) as usize {
        past.push_back(b.vehicles.clone());
        let t = Instant::now();
        b.step(DT);
        whole.push(since(t));
        b.take_events();
        let states: Vec<_> = (b.vehicles.iter().enumerate())
            .map(|(i, v)| TankState::new(i, v, false))
            .collect();
        views.push(size(&states) as f32);
        own.push(size(&Own::new(0, &b.vehicles[0])) as f32);
        if past.len() > late {
            past.pop_front();
        }
        if past.len() < late || tick % 3 != 0 {
            continue;
        }
        let me = tick / 3 % count;
        if !b.vehicles[me].alive() {
            continue;
        }
        let mut v = past[0][me].clone();
        // The inputs of each tick are those the tank has after it.
        let inputs = past.iter().skip(1).map(|p| p[me].input);
        let inputs: Vec<_> = inputs.chain([b.vehicles[me].input]).collect();
        let t = Instant::now();
        for input in inputs {
            v.input = input;
            v.step(&b.ground, DT);
        }
        times.push(since(t));
        off.push(black_box(&v).body.pos.distance(b.vehicles[me].body.pos));
    }
    show("as it is, in a battle of bots: off by", "m", sum(off));
    show("as it is: time for each snapshot", "ms", sum(times));
    show("as it is: a whole server tick with 14 bots", "ms", sum(whole));
    show("as it is: bytes a snapshot, all 14 tanks seen", "B", sum(views));
    show("as it is: bytes for the own tank", "B", sum(own));
}

fn bytes(assets: &Assets, ground: &Ground) {
    println!("\nBytes for the motion of one tank");
    let set = field(assets, ground, 14);
    let mut drivers: Vec<_> = set.iter().map(|s| s.1.clone()).collect();
    let spots: Vec<_> = set.iter().map(|s| s.0.clone()).collect();
    let mut p = Phys::new(ground, &spots);
    let (mut new, mut old) = (Vec::new(), Vec::new());
    for _ in 0..900 {
        let steer: Vec<_> = (drivers.iter_mut().enumerate())
            .map(|(i, d)| {
                let (at, yaw, speed) = p.view(i);
                d.steer(at, yaw, speed)
            })
            .collect();
        p.step(&steer);
        for i in 0..14 {
            let (s, (_, yaw, speed)) = (p.state(i), p.view(i));
            let up = s.rot * Vec3::Y;
            new.push(size(&Moving {
                pos: metres(s.pos),
                rot: three(s.rot),
                vel: s.vel.to_array().map(|c| (c * 10.0) as i16),
                spin: s.spin.to_array().map(|c| (c * 50.0) as i8),
            }) as f32);
            old.push(size(&Now {
                pos: metres(s.pos),
                yaw: (yaw / std::f32::consts::PI * 32767.0) as i16,
                up: [up.x, up.z].map(|c| (c * 127.0) as i8),
                speed: (speed * 10.0) as i16,
                spin: (s.spin.y * 50.0) as i8,
            }) as f32);
        }
    }
    show("as it is", "B", sum(old));
    show("Rapier", "B", sum(new));
    println!("own tank, exactly: 40 B as it is, {} B with Rapier", size(&p.state(0)));
}

/// Whether the same inputs give the same battle.
fn repeats(assets: &Assets, ground: &Ground) {
    let run = || {
        let set = field(assets, ground, 14);
        let mut drivers: Vec<_> = set.iter().map(|s| s.1.clone()).collect();
        let spots: Vec<_> = set.iter().map(|s| s.0.clone()).collect();
        let mut p = Phys::new(ground, &spots);
        for _ in 0..900 {
            let steer: Vec<_> = (drivers.iter_mut().enumerate())
                .map(|(i, d)| {
                    let (at, yaw, speed) = p.view(i);
                    d.steer(at, yaw, speed)
                })
                .collect();
            p.step(&steer);
        }
        (0..14).map(|i| p.state(i).pos.to_array().map(f32::to_bits)).collect::<Vec<_>>()
    };
    println!("\nTwice the same on this computer: {}", run() == run());
}

/// One tank alone on flat land: whether the engine drives it as the game does.
fn feel(assets: &Assets, ground: &Ground) {
    println!("\nOn flat land: top speed, and seconds to 90% of it");
    let mut map = assets.map(&ground.map.id).unwrap();
    map.heights.fill(0.0);
    map.objects.clear();
    let flat = Ground::new(map);
    for id in ["t6-smk", "t6-skoda-t-25", "t6-m5-stuart-90"] {
        let tank = assets.tank(id).unwrap().clone();
        let at = Vec2::new(0.0, flat.map.half() * 0.8);
        let full = Steering { throttle: 1.0, turn: 0.0 };
        let mut b = Body::new(&flat, &tank, at, 0.0);
        let mut p = Phys::new(&flat, &[(tank.clone(), at, 0.0)]);
        let (mut old, mut new) = (Vec::new(), Vec::new());
        for _ in 0..600 {
            b.step(&flat, &tank, full, Health { engine: 1.0, tracks: true }, DT);
            p.step(&[full]);
            old.push(b.speed);
            new.push(p.view(0).2);
        }
        let tell = |v: &[f32]| {
            let top = v.iter().copied().fold(0.0, f32::max);
            let when = v.iter().position(|s| *s > top * 0.9).unwrap_or(0) as f32 * DT;
            format!("{:.0} km/h, {when:.1} s", top * 3.6)
        };
        println!("{id:<18} as it is {}   Rapier {}", tell(&old), tell(&new));
    }
}

fn main() {
    let id = std::env::args().nth(1).unwrap_or_else(|| "chmelnice".into());
    let root = concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets");
    let assets = Assets::load(root).unwrap();
    let ground = Ground::new(assets.map(&id).unwrap());
    println!("{id}: {} solid boxes, {} to run over", ground.blocks.len(), ground.crush.len());
    feel(&assets, &ground);
    cost(&assets, &ground, 14);
    cost(&assets, &ground, 30);
    heap(&ground, 20);
    heap(&ground, 100);
    predict(&assets, &ground, 3);
    predict(&assets, &ground, 6);
    bytes(&assets, &ground);
    repeats(&assets, &ground);
}
