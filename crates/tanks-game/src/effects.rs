//! What shells look like: tracers, flashes, sparks, dust, smoke and fire.

use bevy::prelude::*;
use tanks_core::GunKind;
use tanks_sim::{Event, Hit, Reason, geom::Dice, gunnery};

use crate::{
    Screen, Step,
    aim::meets,
    session::{Battlefield, Confirmed, Happened},
    tanks::Tanks,
};

pub fn plugin(app: &mut App) {
    app.init_resource::<Looks>().add_systems(
        Update,
        (react, fly, puff, burn)
            .chain()
            .in_set(Step::Place)
            .run_if(in_state(Screen::Battle)),
    );
}

/// Meshes and materials that all effects share, by age where they fade.
#[derive(Resource)]
struct Looks {
    ball: Handle<Mesh>,
    streak: Handle<Mesh>,
    tracer: [Handle<StandardMaterial>; 2],
    smoke: Vec<Handle<StandardMaterial>>,
    dust: Vec<Handle<StandardMaterial>>,
    flame: Vec<Handle<StandardMaterial>>,
    spark: Handle<StandardMaterial>,
    /// A flamethrower's: adds up where it is dense, yellow at first, then red.
    fire: Vec<Handle<StandardMaterial>>,
}

impl FromWorld for Looks {
    fn from_world(world: &mut World) -> Self {
        let mut meshes = world.resource_mut::<Assets<Mesh>>();
        let ball = meshes.add(
            Sphere::new(0.5)
                .mesh()
                .ico(2)
                .expect("two subdivisions are few"),
        );
        let streak = meshes.add(Cuboid::new(1.0, 1.0, 1.0));
        let mut materials = world.resource_mut::<Assets<StandardMaterial>>();
        let mut fading = |color: Srgba, glow: f32| -> Vec<_> {
            let step = |i: i32| {
                let alpha = color.alpha * (1.0 - i as f32 / 8.0);
                materials.add(StandardMaterial {
                    base_color: color.with_alpha(alpha).into(),
                    unlit: glow > 0.0,
                    emissive: LinearRgba::from(color) * glow,
                    alpha_mode: AlphaMode::Blend,
                    perceptual_roughness: 1.0,
                    ..default()
                })
            };
            (0..8).map(step).collect()
        };
        let smoke = fading(Srgba::new(0.13, 0.12, 0.12, 0.5), 0.0);
        let dust = fading(Srgba::new(0.5, 0.43, 0.33, 0.55), 0.0);
        let flame = fading(Srgba::new(1.0, 0.6, 0.18, 0.85), 3.0);
        let fire = (0..8).map(|i| {
            let left = 1.0 - i as f32 / 8.0;
            materials.add(StandardMaterial {
                base_color: Color::linear_rgb(1.5 * left, 0.62 * left * left, 0.13 * left.powi(4)),
                unlit: true,
                alpha_mode: AlphaMode::Add,
                ..default()
            })
        });
        let fire = fire.collect();
        let mut bright = |r, g, b| {
            materials.add(StandardMaterial {
                base_color: Color::linear_rgb(r, g, b),
                unlit: true,
                ..default()
            })
        };
        let tracer = [bright(9.0, 5.0, 1.6), bright(9.0, 1.8, 1.0)];
        let spark = bright(12.0, 9.0, 4.0);
        Self {
            ball,
            streak,
            tracer,
            smoke,
            dust,
            flame,
            spark,
            fire,
        }
    }
}

/// A shell in flight, flown as the server flies it.
#[derive(Component)]
struct Tracer {
    shell: u32,
    pos: Vec3,
    vel: Vec3,
    age: f32,
    size: f32,
    /// Fired by the player: ahead of the server, so it waits where it hits.
    own: bool,
    held: bool,
    /// A gust of flame, or a rocket with its trail; other shells are streaks.
    look: Option<GunKind>,
    /// Seconds since it last left a puff behind.
    trail: f32,
}

#[derive(Clone, Copy)]
enum Stuff {
    Smoke,
    Dust,
    Flame,
    Spark,
    Fire,
}

#[derive(Component)]
struct Puff {
    stuff: Stuff,
    vel: Vec3,
    age: f32,
    life: f32,
    /// Diameter at the start and at the end.
    size: [f32; 2],
}

fn spawn_puff(commands: &mut Commands, looks: &Looks, at: Vec3, puff: Puff) {
    let material = match puff.stuff {
        Stuff::Smoke => &looks.smoke[0],
        Stuff::Dust => &looks.dust[0],
        Stuff::Flame => &looks.flame[0],
        Stuff::Spark => &looks.spark,
        Stuff::Fire => &looks.fire[0],
    };
    commands.spawn((
        Mesh3d(looks.ball.clone()),
        MeshMaterial3d(material.clone()),
        Transform::from_translation(at).with_scale(Vec3::splat(puff.size[0])),
        bevy::light::NotShadowCaster,
        DespawnOnExit(Screen::Battle),
        puff,
    ));
}

/// `count` puffs thrown out along `dir`.
#[allow(clippy::too_many_arguments)]
fn burst(
    commands: &mut Commands,
    looks: &Looks,
    dice: &mut Dice,
    stuff: Stuff,
    at: Vec3,
    dir: Vec3,
    count: usize,
    speed: f32,
    size: f32,
    life: f32,
) {
    for _ in 0..count {
        let stray = Vec3::new(dice.bell(), dice.bell(), dice.bell());
        let puff = Puff {
            stuff,
            vel: (dir + stray * 0.8) * speed * dice.range(0.4, 1.2),
            age: 0.0,
            life: life * dice.range(0.6, 1.2),
            size: [size * 0.35, size * dice.range(0.8, 1.4)],
        };
        spawn_puff(commands, looks, at + stray * size * 0.2, puff);
    }
}

fn react(
    mut events: MessageReader<Happened>,
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    looks: Res<Looks>,
    mut confirmed: MessageReader<Confirmed>,
    mut tracers: Query<(Entity, &mut Tracer)>,
    mut dice: Local<Option<Dice>>,
    mut commands: Commands,
) {
    let dice = dice.get_or_insert_with(|| Dice::new(3));
    for shot in confirmed.read() {
        let Some((_, mut t)) = tracers.iter_mut().find(|t| t.1.shell == shot.shown) else {
            continue;
        };
        t.shell = shot.shell;
        if !t.held {
            // Goes over to the shell's true way.
            (t.pos, t.vel) = (shot.pos, shot.vel);
            let mut left = t.age;
            while left > 0.0 {
                let t = &mut *t;
                gunnery::fly(&mut t.pos, &mut t.vel, left.min(0.03));
                left -= 0.03;
            }
        }
    }
    for Happened(event) in events.read() {
        match *event {
            Event::Fired {
                tank,
                gun_kind,
                shell,
                caliber,
                pos,
                vel,
                ..
            } => {
                let look = Some(gun_kind).filter(|k| matches!(k, GunKind::Flame | GunKind::Rocket));
                let own = field.you == Some(tank as usize);
                let friend = field.seat(tank as usize).team == field.team;
                // Drawn thicker than life, or it would not be seen.
                let size = 0.05 + caliber * 0.0011;
                commands.spawn((
                    Tracer {
                        shell,
                        pos,
                        vel,
                        age: 0.0,
                        size,
                        own,
                        held: false,
                        look,
                        trail: 0.0,
                    },
                    Mesh3d(looks.streak.clone()),
                    MeshMaterial3d(looks.tracer[usize::from(!friend)].clone()),
                    Transform::from_translation(pos).with_scale(Vec3::ZERO),
                    bevy::light::NotShadowCaster,
                    DespawnOnExit(Screen::Battle),
                ));
                let dir = vel.normalize();
                let big = caliber / 75.0;
                let c = &mut commands;
                if gun_kind == GunKind::Rocket {
                    burst(c, &looks, dice, Stuff::Smoke, pos, -dir, 3, 7.0, 0.9, 0.9);
                    burst(c, &looks, dice, Stuff::Flame, pos, -dir, 2, 7.0, 0.6, 0.12);
                } else if gun_kind == GunKind::Cannon {
                    burst(
                        c,
                        &looks,
                        dice,
                        Stuff::Flame,
                        pos,
                        dir,
                        4,
                        9.0,
                        0.9 * big,
                        0.09,
                    );
                    burst(
                        c,
                        &looks,
                        dice,
                        Stuff::Smoke,
                        pos,
                        dir,
                        4,
                        5.0,
                        1.5 * big,
                        1.1,
                    );
                    let low = Vec2::new(pos.x, pos.z);
                    let floor = Vec3::new(pos.x, field.ground.height(low) + 0.2, pos.z);
                    if pos.y - floor.y < 3.0 && caliber > 60.0 {
                        burst(
                            c,
                            &looks,
                            dice,
                            Stuff::Dust,
                            floor,
                            dir * 0.4,
                            5,
                            5.0,
                            2.0 * big,
                            1.3,
                        );
                    }
                } else {
                    burst(c, &looks, dice, Stuff::Flame, pos, dir, 1, 5.0, 0.35, 0.05);
                }
            }
            Event::Impact {
                shell,
                pos,
                normal,
                hit,
                ..
            } => {
                let mut size = 0.1;
                let mut look = None;
                if let Some((entity, tracer)) = tracers.iter().find(|t| t.1.shell == shell) {
                    (size, look) = (tracer.size, tracer.look);
                    // One that bounced flies on; its new way is close enough to guess.
                    commands.entity(entity).despawn();
                    if hit == Hit::Bounced {
                        let vel = (tracer.vel - normal * 2.0 * tracer.vel.dot(normal)) * 0.5;
                        commands.spawn((
                            Tracer {
                                shell,
                                pos,
                                vel,
                                age: 0.0,
                                size: size * 0.8,
                                own: false,
                                held: false,
                                look: None,
                                trail: 0.0,
                            },
                            Mesh3d(looks.streak.clone()),
                            MeshMaterial3d(looks.spark.clone()),
                            Transform::from_translation(pos).with_scale(Vec3::ZERO),
                            bevy::light::NotShadowCaster,
                            DespawnOnExit(Screen::Battle),
                        ));
                    }
                }
                let big = (size / 0.13).clamp(0.4, 2.0);
                let c = &mut commands;
                if look == Some(GunKind::Flame) {
                    burst(c, &looks, dice, Stuff::Fire, pos, normal, 4, 3.0, 1.8, 0.5);
                    burst(
                        c,
                        &looks,
                        dice,
                        Stuff::Smoke,
                        pos,
                        Vec3::Y,
                        1,
                        1.5,
                        1.4,
                        1.2,
                    );
                    continue;
                }
                if look == Some(GunKind::Rocket) {
                    burst(c, &looks, dice, Stuff::Flame, pos, normal, 4, 5.0, 1.5, 0.2);
                    burst(c, &looks, dice, Stuff::Smoke, pos, normal, 3, 3.0, 1.8, 1.2);
                }
                match hit {
                    Hit::Ground | Hit::Object => {
                        burst(
                            c,
                            &looks,
                            dice,
                            Stuff::Dust,
                            pos,
                            normal,
                            5,
                            5.0 * big,
                            1.6 * big,
                            1.0,
                        );
                    }
                    Hit::Pierced => {
                        burst(
                            c,
                            &looks,
                            dice,
                            Stuff::Flame,
                            pos,
                            normal,
                            4,
                            4.0,
                            0.9 * big,
                            0.18,
                        );
                        burst(
                            c,
                            &looks,
                            dice,
                            Stuff::Spark,
                            pos,
                            normal,
                            8,
                            11.0,
                            0.09 * big,
                            0.35,
                        );
                        burst(
                            c,
                            &looks,
                            dice,
                            Stuff::Smoke,
                            pos,
                            normal,
                            2,
                            2.0,
                            1.2 * big,
                            1.2,
                        );
                    }
                    Hit::Stopped | Hit::Bounced => {
                        burst(
                            c,
                            &looks,
                            dice,
                            Stuff::Spark,
                            pos,
                            normal,
                            7,
                            9.0,
                            0.07 * big,
                            0.3,
                        );
                    }
                }
            }
            Event::Damage {
                tank,
                by,
                reason: Reason::Ram,
                ..
            } => {
                let place = |i: u8| {
                    tanks
                        .list
                        .get(i as usize)
                        .filter(|t| t.known)
                        .map(|t| t.pose.body.pos)
                };
                let Some((a, b)) = place(tank).zip(place(by)) else {
                    continue;
                };
                let at = (a + b) / 2.0 + Vec3::Y;
                let c = &mut commands;
                burst(
                    c,
                    &looks,
                    dice,
                    Stuff::Spark,
                    at,
                    Vec3::Y,
                    14,
                    9.0,
                    0.09,
                    0.4,
                );
                burst(c, &looks, dice, Stuff::Dust, at, Vec3::Y, 4, 4.0, 1.8, 0.9);
            }
            Event::Killed { tank, reason, .. } => {
                let Some(t) = tanks.list.get(tank as usize).filter(|t| t.known) else {
                    continue;
                };
                let at = t.pose.body.pos + Vec3::Y * 1.6;
                let much = if reason == Reason::Ammo { 2 } else { 1 };
                let c = &mut commands;
                burst(
                    c,
                    &looks,
                    dice,
                    Stuff::Flame,
                    at,
                    Vec3::Y,
                    9 * much,
                    8.0,
                    2.8,
                    0.45,
                );
                burst(
                    c,
                    &looks,
                    dice,
                    Stuff::Smoke,
                    at,
                    Vec3::Y,
                    9 * much,
                    5.0,
                    4.0,
                    2.6,
                );
                burst(
                    c,
                    &looks,
                    dice,
                    Stuff::Spark,
                    at,
                    Vec3::Y,
                    16 * much,
                    16.0,
                    0.14,
                    0.9,
                );
            }
            _ => {}
        }
    }
}

fn fly(
    time: Res<Time>,
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    looks: Res<Looks>,
    mut dice: Local<Option<Dice>>,
    mut tracers: Query<(Entity, &mut Tracer, &mut Transform)>,
    mut commands: Commands,
) {
    let dt = time.delta_secs().min(0.1);
    let dice = dice.get_or_insert_with(|| Dice::new(5));
    for (entity, mut t, mut at) in &mut tracers {
        let t = &mut *t;
        t.age += dt;
        if t.held {
            if t.age > 1.0 {
                commands.entity(entity).despawn();
            }
            continue;
        }
        let before = t.pos;
        let way = gunnery::fly(&mut t.pos, &mut t.vel, dt);
        if t.own && meets(&field, &tanks, before, way).is_some() {
            (t.held, t.age) = (true, 0.0);
            at.scale = Vec3::ZERO;
            continue;
        }
        t.trail += dt;
        match t.look {
            Some(GunKind::Flame) => {
                // So close that they run together; it widens on its way.
                let long = way.length();
                let count = (long / 0.9).ceil().min(12.0);
                for i in 0..count as i32 {
                    let at = before + way * ((i as f32 + dice.unit()) / count);
                    let wide = 0.35 + t.age * 2.6;
                    let stray = Vec3::new(dice.bell(), dice.bell(), dice.bell()) * wide * 0.25;
                    let puff = Puff {
                        stuff: Stuff::Fire,
                        vel: t.vel * 0.25 + stray * 4.0,
                        age: 0.0,
                        life: dice.range(0.3, 0.55),
                        size: [wide * 0.7, wide * dice.range(1.2, 2.0)],
                    };
                    spawn_puff(&mut commands, &looks, at + stray, puff);
                }
            }
            Some(_) if t.trail > 0.03 => {
                t.trail = 0.0;
                let life = dice.range(0.5, 0.9);
                let puff = Puff {
                    stuff: Stuff::Smoke,
                    vel: Vec3::ZERO,
                    age: 0.0,
                    life,
                    size: [0.18, 0.7],
                };
                spawn_puff(&mut commands, &looks, t.pos, puff);
            }
            _ => {}
        }
        let spent = t.look == Some(GunKind::Flame) && t.age * t.vel.length() > gunnery::FLAME;
        if spent || t.age > gunnery::LIFE || t.pos.y < -60.0 {
            commands.entity(entity).despawn();
            continue;
        }
        let long = (t.vel.length() * 0.02).min(t.vel.length() * t.age).max(0.3);
        let dir = t.vel.normalize();
        at.translation = t.pos - dir * long / 2.0;
        at.rotation = Quat::from_rotation_arc(Vec3::NEG_Z, dir);
        at.scale = match t.look {
            Some(GunKind::Flame) => Vec3::ZERO,
            Some(_) => Vec3::new(t.size, t.size, 0.7),
            None => Vec3::new(t.size, t.size, long),
        };
    }
}

fn puff(
    time: Res<Time>,
    looks: Res<Looks>,
    mut puffs: Query<(
        Entity,
        &mut Puff,
        &mut Transform,
        &mut MeshMaterial3d<StandardMaterial>,
    )>,
    mut commands: Commands,
) {
    let dt = time.delta_secs();
    for (entity, mut p, mut at, mut worn) in &mut puffs {
        p.age += dt;
        let share = p.age / p.life;
        if share >= 1.0 {
            commands.entity(entity).despawn();
            continue;
        }
        let (slow, rise) = match p.stuff {
            Stuff::Spark => (0.5, -9.8),
            Stuff::Smoke => (2.5, 1.2),
            Stuff::Dust => (3.0, 0.1),
            Stuff::Flame | Stuff::Fire => (3.0, 2.0),
        };
        let vel = p.vel * (1.0 - slow * dt).max(0.0) + Vec3::Y * rise * dt;
        p.vel = vel;
        at.translation += vel * dt;
        at.scale = Vec3::splat(p.size[0].lerp(p.size[1], share.sqrt()));
        let step = ((share * 8.0) as usize).min(7);
        let material = match p.stuff {
            Stuff::Smoke => &looks.smoke[step],
            Stuff::Dust => &looks.dust[step],
            Stuff::Flame => &looks.flame[step],
            Stuff::Fire => &looks.fire[step],
            Stuff::Spark => continue,
        };
        if worn.0 != *material {
            worn.0 = material.clone();
        }
    }
}

/// Smoke from wrecks and burning tanks, and dust behind moving ones.
fn burn(
    time: Res<Time>,
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    looks: Res<Looks>,
    mut since: Local<f32>,
    mut dice: Local<Option<Dice>>,
    mut commands: Commands,
) {
    *since += time.delta_secs();
    if *since < 0.12 {
        return;
    }
    *since = 0.0;
    let dice = dice.get_or_insert_with(|| Dice::new(5));
    for (i, t) in tanks.list.iter().enumerate().filter(|(_, t)| t.known) {
        let shape = &field.tanks[i].0.shape;
        let top = t
            .places
            .hull
            .transform_point3(Vec3::Y * shape.bounds.max.y * 0.8);
        let c = &mut commands;
        if t.burning {
            burst(
                c,
                &looks,
                dice,
                Stuff::Flame,
                top,
                Vec3::Y,
                2,
                2.5,
                1.3,
                0.5,
            );
            burst(
                c,
                &looks,
                dice,
                Stuff::Smoke,
                top,
                Vec3::Y,
                1,
                3.0,
                2.2,
                1.8,
            );
        } else if t.hp == 0 && dice.unit() < 0.35 {
            burst(
                c,
                &looks,
                dice,
                Stuff::Smoke,
                top,
                Vec3::Y,
                1,
                2.2,
                3.0,
                4.0,
            );
        } else if t.hp > 0 && t.pose.body.speed.abs() > 4.0 && dice.unit() < 0.5 {
            let back = shape.tracks.length / 2.0 * t.pose.body.speed.signum();
            let side = if dice.unit() < 0.5 { 0.5 } else { -0.5 } * shape.tracks.gauge;
            let at = t.places.hull.transform_point3(Vec3::new(side, 0.2, back));
            burst(
                c,
                &looks,
                dice,
                Stuff::Dust,
                at,
                Vec3::Y * 0.4,
                1,
                1.0,
                1.5,
                0.9,
            );
        }
    }
}
