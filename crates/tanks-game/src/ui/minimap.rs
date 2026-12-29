//! The map in the corner, drawn from the ground and the houses on it.

use bevy::{
    asset::RenderAssetUsages,
    prelude::*,
    render::render_resource::{Extent3d, TextureDimension, TextureFormat},
};
use tanks_core::GroundKind;
use tanks_sim::{Ground, battle::TOUCH, geom::turn};

use super::theme::*;
use crate::{
    Screen, Step, camera::Rig, mine::Mine, mood::ground_color, session::Battlefield, tanks::Tanks,
    world::team_color,
};

const SIDE: f32 = 230.0;
const PIXELS: u32 = 256;

pub fn plugin(app: &mut App) {
    app.add_systems(OnEnter(Screen::Battle), open).add_systems(
        Update,
        place.in_set(Step::Show).run_if(in_state(Screen::Battle)),
    );
}

#[derive(Component, Clone, Copy, Debug, Default)]
struct Dot(usize);

/// Where the player looks.
#[derive(Component, Clone, Copy, Debug, Default)]
struct View;

/// A circle round the own tank: as far as it sees or, if set, from where the
/// best eyes of the enemy see it in the open.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Ring(bool);

fn open(field: Res<Battlefield>, mut images: ResMut<Assets<Image>>, mut commands: Commands) {
    let picture = images.add(draw(&field.ground));
    let map = &field.ground.map;
    let scale = SIDE / (map.half() * 2.0);
    let mut marks: Vec<Box<dyn Scene>> = Vec::new();
    for (team, def) in map.teams.iter().enumerate() {
        let r = def.base.radius * scale;
        let at = (def.base.pos + Vec2::splat(map.half())) * scale;
        let color = team_color(team == field.team as usize);
        marks.push(Box::new(bsn! {
            Node {
                position_type: PositionType::Absolute,
                left: {px(at.x - r)},
                top: {px(at.y - r)},
                width: {px(r * 2.0)},
                height: {px(r * 2.0)},
                border: UiRect::all(px(2)),
                border_radius: BorderRadius::all(percent(50)),
            }
            BorderColor::all(color)
            Pickable::IGNORE
        }));
    }
    for (seen, color) in [
        (false, INK.with_alpha(0.55)),
        (true, ACCENT.with_alpha(0.9)),
    ] {
        marks.push(Box::new(bsn! {
            Ring(seen)
            Node {
                position_type: PositionType::Absolute,
                border: UiRect::all(px(1)),
                border_radius: BorderRadius::all(percent(50)),
            }
            BorderColor::all(color)
            Visibility::Hidden
            Pickable::IGNORE
        }));
    }
    marks.push(Box::new(bsn! {
        View
        Node { position_type: PositionType::Absolute, width: px(2), height: px(60) }
        BackgroundColor({INK.with_alpha(0.55)})
        Pickable::IGNORE
    }));
    for (i, seat) in field.start.roster.iter().enumerate() {
        let own = Some(i) == field.you;
        let color = if own {
            ACCENT
        } else {
            team_color(seat.team == field.team)
        };
        marks.push(Box::new(bsn! {
            Dot(i)
            Node {
                position_type: PositionType::Absolute,
                width: px(8),
                height: px(8),
                border_radius: BorderRadius::all(px(2)),
            }
            BackgroundColor(color)
            Visibility::Hidden
            Pickable::IGNORE
        }));
    }
    commands.spawn_scene(bsn! {
        Node {
            position_type: PositionType::Absolute,
            right: px(16),
            bottom: px(22),
            width: px(SIDE),
            height: px(SIDE),
            overflow: Overflow::clip(),
        }
        Pickable::IGNORE
        DespawnOnExit::<Screen>(Screen::Battle)
        Children [
            Node { position_type: PositionType::Absolute, width: percent(100), height: percent(100) }
            template(move |_| Ok(ImageNode::new(picture.clone())))
            Pickable::IGNORE
            --
            {marks}
        ]
    });
}

/// The map from above, shaded by its slopes.
fn draw(ground: &Ground) -> Image {
    let map = &ground.map;
    let step = map.half() * 2.0 / PIXELS as f32;
    let at = |i: u32| -map.half() + (i as f32 + 0.5) * step;
    let mut bytes = Vec::with_capacity((PIXELS * PIXELS * 4) as usize);
    for z in 0..PIXELS {
        for x in 0..PIXELS {
            let p = Vec2::new(at(x), at(z));
            let cell = |v: f32| (((v + map.half()) / map.cell).round() as usize).min(map.size - 1);
            let kind: GroundKind =
                map.ground.kinds[map.kinds[cell(p.y) * map.size + cell(p.x)] as usize];
            let slope = ground
                .normal(p)
                .dot(Vec3::new(-0.45, 0.8, -0.4).normalize());
            let mut color = ground_color(&map.look, kind) * (0.5 + slope * 1.3);
            if map.water.is_some_and(|w| ground.height(p) < w) {
                color = Vec3::new(0.05, 0.12, 0.2);
            }
            let c = Color::linear_rgb(color.x, color.y, color.z)
                .to_srgba()
                .to_u8_array();
            bytes.extend(c);
        }
    }
    // Foliage, the darker the better it hides; then houses and walls, as the
    // shells meet them.
    let standing = ground.leaves.iter().filter(|l| !l.lying);
    let leaves = standing.map(|l| {
        let paint = match l.share {
            s if s > 0.6 => [142, 168, 84],
            s if s > 0.4 => [74, 122, 48],
            _ => [24, 66, 32],
        };
        (&l.whole, paint)
    });
    for (block, paint) in leaves.chain(ground.blocks.iter().map(|b| (b, [58, 46, 40]))) {
        let to = |v: f32| ((v + map.half()) / step) as i32;
        let reach = block.half.xz().length();
        let c = block.center;
        for z in to(c.z - reach)..=to(c.z + reach) {
            for x in to(c.x - reach)..=to(c.x + reach) {
                if !(0..PIXELS as i32).contains(&x) || !(0..PIXELS as i32).contains(&z) {
                    continue;
                }
                let p = Vec2::new(at(x as u32), at(z as u32));
                let local = turn(p - c.xz(), block.turn * Vec2::new(1.0, -1.0));
                let (hx, hz) = (block.half.x.max(step / 2.0), block.half.z.max(step / 2.0));
                if local.x.abs() <= hx && local.y.abs() <= hz {
                    let i = (z as usize * PIXELS as usize + x as usize) * 4;
                    bytes[i..i + 3].copy_from_slice(&paint);
                }
            }
        }
    }
    Image::new(
        Extent3d {
            width: PIXELS,
            height: PIXELS,
            depth_or_array_layers: 1,
        },
        TextureDimension::D2,
        bytes,
        TextureFormat::Rgba8UnormSrgb,
        RenderAssetUsages::RENDER_WORLD,
    )
}

#[allow(clippy::type_complexity)]
fn place(
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    rig: Res<Rig>,
    mine: Res<Mine>,
    mut dots: Query<(&Dot, &mut Node, &mut Visibility), (Without<View>, Without<Ring>)>,
    mut view: Query<(&mut Node, &mut UiTransform), With<View>>,
    mut rings: Query<(&Ring, &mut Node, &mut Visibility), Without<View>>,
) {
    let half = field.ground.map.half();
    let at = |p: Vec3| (Vec2::new(p.x, p.z) + Vec2::splat(half)) * (SIDE / (half * 2.0));
    for (Dot(i), mut node, mut visible) in &mut dots {
        let t = &tanks.list[*i];
        let show = t.known && t.hp > 0;
        visible.set_if_neq(if show {
            Visibility::Inherited
        } else {
            Visibility::Hidden
        });
        let p = at(t.pose.body.pos);
        (node.left, node.top) = (px(p.x - 4.0), px(p.y - 4.0));
    }
    let own = field.you.filter(|i| tanks.list[*i].hp > 0);
    let hides = mine.camouflage();
    for (Ring(seen), mut node, mut visible) in &mut rings {
        let reach = own
            .zip(hides)
            .filter(|_| field.start.rules.spotting)
            .map(|(i, hides)| {
                if !seen {
                    return mine
                        .view_range()
                        .unwrap_or(field.tanks[i].0.stats.view_range);
                }
                let foes = (0..tanks.list.len())
                    .filter(|j| field.seat(*j).team != field.team && tanks.list[*j].hp > 0);
                let view = foes
                    .map(|j| {
                        let tank = &field.tanks[j].0;
                        // Whether they stand is not told: the farther of the two.
                        let perks = &tank.perks;
                        tank.stats.view_range * perks.view_still.max(perks.view_moving)
                    })
                    .fold(0.0, f32::max);
                (view * (1.0 - hides)).max(TOUCH)
            });
        visible.set_if_neq(if reach.is_some() {
            Visibility::Inherited
        } else {
            Visibility::Hidden
        });
        if let Some((reach, i)) = reach.zip(own) {
            let r = reach * SIDE / (half * 2.0);
            let p = at(tanks.list[i].pose.body.pos);
            (node.left, node.top) = (px(p.x - r), px(p.y - r));
            (node.width, node.height) = (px(r * 2.0), px(r * 2.0));
        }
    }
    if let (Ok((mut node, mut tilt)), Some(t)) = (view.single_mut(), tanks.list.get(rig.watched)) {
        // The strip starts at the tank: it turns about its own middle.
        let ahead = Vec2::new(-rig.yaw.sin(), -rig.yaw.cos()) * 30.0;
        let p = at(t.pose.body.pos) + ahead;
        (node.left, node.top) = (px(p.x - 1.0), px(p.y - 30.0));
        tilt.rotation = Rot2::radians(-rig.yaw);
    }
}
