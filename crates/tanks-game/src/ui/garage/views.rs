//! What the tank on show is made of: its armour by thickness, what a shell from
//! where one looks would do to it, and its modules. And the shell that struck it, when
//! a battle is looked at again. `studio.rs` holds the camera and the painted model.

use std::{collections::HashMap, sync::Arc};

use bevy::{
    asset::RenderAssetUsages,
    image::{ImageAddressMode, ImageSampler, ImageSamplerDescriptor},
    light::NotShadowCaster,
    mesh::PrimitiveTopology,
    picking::hover::HoverMap,
    prelude::*,
    render::render_resource::{Extent3d, TextureDimension, TextureFormat},
    tasks::{AsyncComputeTaskPool, Task, futures::check_ready},
    window::PrimaryWindow,
};
use tanks_core::{Layer, Look, ModuleKind, ShellKind, Tank};
use tanks_sim::{
    armor::{self, Armor, Node as Holder, Places, Thing, Verdict},
    combat::burst,
    geom::{into_frame, ray_box},
};

use super::{
    Pad, detail,
    studio::{Eye, Prop, Shown},
};
use crate::{
    Screen, tanks,
    ui::{Act, hud, theme::*},
};

/// Pieces that the armour is cut into, about, to be judged one by one.
const PIECES: f32 = 9000.0;
/// Behind a broken plate the tank goes on: how far a shell is followed.
const BEHIND: f32 = 12.0;
/// Parts the pieces are judged in, side by side.
const HANDS: usize = 4;

pub fn plugin(app: &mut App) {
    app.init_resource::<Stage>()
        .init_resource::<Body>()
        .init_gizmo_group::<Through>()
        .add_systems(Startup, |mut store: ResMut<GizmoConfigStore>| {
            let config = store.config_mut::<Through>().0;
            (config.depth_bias, config.line.width) = (-1.0, 3.0);
        })
        .add_systems(
            Update,
            (make, judge_all, lines, point, legend)
                .chain()
                .after(super::studio::look)
                .run_if(not(in_state(Screen::Battle))),
        );
}

/// Lines that no armour hides.
#[derive(Default, Reflect, GizmoConfigGroup)]
struct Through;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum View {
    /// As it is painted.
    #[default]
    Classic,
    Armour,
    /// What the chosen shell would do, fired from where one looks.
    Effective,
    Modules,
}

impl View {
    const ALL: [(Self, &str); 4] = [
        (Self::Classic, "Classic"),
        (Self::Armour, "Armour"),
        (Self::Effective, "Effective armour"),
        (Self::Modules, "Modules"),
    ];
}

/// A shell to try the armour with.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Round {
    pub kind: ShellKind,
    /// In millimetres, as the calibre.
    pub pen: f32,
    pub caliber: f32,
}

impl Default for Round {
    fn default() -> Self {
        Self {
            kind: ShellKind::Ap,
            pen: 100.0,
            caliber: 75.0,
        }
    }
}

impl Round {
    /// Those of a tank's main gun.
    pub fn of(tank: &Tank) -> Vec<Self> {
        let caliber = tank.shape.guns[0].caliber;
        let shells = tank.stats.guns[0].shells.iter();
        let round = |s: &tanks_core::tank::ShellStats| Self {
            kind: s.kind,
            pen: s.pen[0],
            caliber,
        };
        shells.map(round).collect()
    }
}

/// A shell that struck a tank, to be shown on it.
#[derive(Clone, Debug, PartialEq)]
pub struct Struck {
    pub tank: String,
    pub upgrades: Vec<String>,
    pub look: Option<Look>,
    pub turrets: Vec<f32>,
    /// Yaw and pitch.
    pub guns: Vec<(f32, f32)>,
    /// Where, and the way it flew, both as seen from the hull.
    pub at: Vec3,
    pub way: Vec3,
    pub kind: ShellKind,
    pub caliber: f32,
    pub pen: f32,
    pub pierced: bool,
}

/// What is on show besides the tank looked at, and where there is room for it.
#[derive(Resource, Clone, Debug)]
pub struct Stage {
    pub view: View,
    pub shell: Round,
    /// Shown instead of the tank looked at.
    pub struck: Option<Struck>,
    /// The share of the window's width that the panels leave free.
    pub free: f32,
    /// The same of its height.
    pub tall: f32,
    /// The middle of the free part: -1 is the window's left or lower edge, 1 the other.
    pub middle: Vec2,
    /// The shells of the tank on show.
    pub own: Vec<Round>,
}

impl Default for Stage {
    fn default() -> Self {
        Self {
            view: View::Classic,
            shell: default(),
            struck: None,
            free: 0.43,
            tall: 0.54,
            middle: Vec2::ZERO,
            own: Vec::new(),
        }
    }
}

#[derive(Clone, Debug, PartialEq)]
pub enum Change {
    View(View),
    Kind(ShellKind),
    Pen(i32),
    Caliber(i32),
}

pub fn perform(change: Change, stage: &mut Stage) {
    let shell = &mut stage.shell;
    let step = |v: f32, by: i32, low: f32, high: f32| (v.round() + by as f32).clamp(low, high);
    match change {
        Change::View(view) => stage.view = view,
        // The tank's own shell of the kind, if it has one.
        Change::Kind(kind) => match stage.own.iter().find(|r| r.kind == kind) {
            Some(own) => *shell = *own,
            None => shell.kind = kind,
        },
        Change::Pen(by) => shell.pen = step(shell.pen, by, 5.0, 600.0),
        Change::Caliber(by) => shell.caliber = step(shell.caliber, by, 7.0, 420.0),
    }
}

// --- what a shell would do -----------------------------------------------------

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Fate {
    Through,
    Even,
    Stopped,
    Bounces,
    /// Nothing there that hurts the tank.
    Nothing,
}

impl Fate {
    const ALL: [(Self, &str); 4] = [
        (Self::Through, "goes through"),
        (Self::Even, "may go through"),
        (Self::Stopped, "stopped"),
        (Self::Bounces, "bounces"),
    ];

    /// Told apart by the colour-blind, too.
    fn color(self) -> Color {
        match self {
            Self::Through => Color::srgb(0.0, 0.64, 0.46),
            Self::Even => Color::srgb(0.95, 0.88, 0.28),
            Self::Stopped => Color::srgb(0.85, 0.37, 0.05),
            Self::Bounces => Color::srgb(0.56, 0.36, 0.76),
            Self::Nothing => Color::srgb(0.3, 0.31, 0.29),
        }
    }
}

#[derive(Clone, Debug, PartialEq)]
pub struct Judged {
    pub fate: Fate,
    /// What the shell had to beat, at the angle it came.
    pub armor: f32,
    /// The plates on its way as they are, up to the one that decided.
    pub plates: Vec<f32>,
}

/// Follows a shell from `eye` through `at`, by the battle's own rules.
pub fn judge(armor: &Armor, places: &Places, eye: Vec3, at: Vec3, shell: Round) -> Judged {
    let way = at - eye;
    let dir = way.normalize_or(Vec3::NEG_Z);
    let met = armor.trace(places, eye, dir, way.length() + BEHIND);
    let out = armor::resolve(&met, dir, shell.kind, shell.caliber, shell.pen);
    let share = shell.pen / out.armor.max(1.0);
    let fate = match out.verdict {
        Verdict::Missed => Fate::Nothing,
        // What has a filling bursts where others glance off.
        Verdict::Bounced if burst(shell.kind) > 0.0 => Fate::Stopped,
        Verdict::Bounced => Fate::Bounces,
        // It goes off on the outside, however thin that is.
        Verdict::Stopped if share > 1.0 => Fate::Stopped,
        _ if share > 1.12 => Fate::Through,
        _ if share > 0.88 => Fate::Even,
        _ => Fate::Stopped,
    };
    let plates = met.iter().take_while(|m| m.distance <= out.distance + 1e-3);
    let plates = plates.filter_map(|m| match m.what {
        Thing::Plate { thick, .. } => Some(thick),
        _ => None,
    });
    Judged {
        fate,
        armor: out.armor,
        plates: plates.collect(),
    }
}

/// A plate cut small, in the tank's place.
struct Piece {
    corners: [Vec3; 3],
    /// Which place it is judged at.
    spot: u32,
}

struct Spot {
    at: Vec3,
    normal: Vec3,
    main: bool,
}

#[derive(Default)]
struct Pieces {
    all: Vec<Piece>,
    spots: Vec<Spot>,
}

/// Where a plate stands: its corners in the world, its thickness and its layer.
fn plates<'a>(
    tank: &'a Tank,
    places: &'a Places,
) -> impl Iterator<Item = ([Vec3; 3], f32, bool)> + 'a {
    tank.shape.armor.iter().flat_map(|p| {
        let place = places.of(Holder::parse(&p.node));
        let points: Vec<Vec3> = (p.points.iter().map(|q| place.transform_point3(*q))).collect();
        let main = p.layer == Layer::Main;
        p.tris.iter().filter_map(move |(a, b, c, thick)| {
            let at = |i: &u32| points.get(*i as usize).copied().unwrap_or_default();
            let corners = [at(a), at(b), at(c)];
            (cross(&corners).length_squared() > 1e-10).then_some((corners, *thick, main))
        })
    })
}

fn cross([a, b, c]: &[Vec3; 3]) -> Vec3 {
    (b - a).cross(c - a)
}

fn cut(tank: &Tank, places: &Places) -> Pieces {
    let area: f32 = plates(tank, places)
        .map(|p| cross(&p.0).length() / 2.0)
        .sum();
    let whole = plates(tank, places).count();
    let mut long = (area * 2.8 / PIECES).sqrt().clamp(0.07, 0.3);
    loop {
        // Narrow plates take more pieces than their area tells.
        let out = cut_to(tank, places, long);
        if out.all.len() < whole + 2 * PIECES as usize || long > 0.5 {
            return out;
        }
        long *= 1.3;
    }
}

/// Into pieces no longer than `long`.
fn cut_to(tank: &Tank, places: &Places, long: f32) -> Pieces {
    let mut out = Pieces::default();
    // Crumbs beside each other that face one way are judged as one.
    let mut known: HashMap<([i32; 3], [i8; 3], bool), u32> = HashMap::new();
    for (corners, _, main) in plates(tank, places) {
        let normal = cross(&corners).normalize();
        let mut todo = vec![corners];
        while let Some([a, b, c]) = todo.pop() {
            let sides = [(a, b, c), (b, c, a), (c, a, b)];
            let most = |s: &(Vec3, Vec3, Vec3)| s.0.distance_squared(s.1);
            let (p, q, r) = sides
                .into_iter()
                .max_by(|s, t| most(s).total_cmp(&most(t)))
                .unwrap_or(sides[0]);
            // What is narrower than one can see may stay longer.
            let narrow = cross(&[a, b, c]).length() < 0.15 * long * long;
            if p.distance(q) > long && !narrow {
                let half = p.midpoint(q);
                todo.extend([[p, half, r], [half, q, r]]);
                continue;
            }
            let at = (a + b + c) / 3.0;
            let key = (
                (at / (long * 0.5)).round().as_ivec3().to_array(),
                (normal * 4.0).round().to_array().map(|v| v as i8),
                main,
            );
            let spot = *known.entry(key).or_insert_with(|| {
                out.spots.push(Spot { at, normal, main });
                out.spots.len() as u32 - 1
            });
            let corners = [a, b, c];
            out.all.push(Piece { corners, spot });
        }
    }
    out
}

fn judge_spots(spots: &[Spot], armor: &Armor, places: &Places, eye: Vec3, by: Round) -> Vec<Fate> {
    let judge = |s: &Spot| {
        // What looks away is hidden anyway.
        if s.main && s.normal.dot(eye - s.at) <= 0.0 {
            return Fate::Nothing;
        }
        judge(armor, places, eye, s.at, by).fate
    };
    spots.iter().map(judge).collect()
}

// --- colours ---------------------------------------------------------------------

/// From thin to thick.
const SCALE: [Vec3; 5] = [
    Vec3::new(0.27, 0.34, 0.66),
    Vec3::new(0.16, 0.49, 0.62),
    Vec3::new(0.13, 0.66, 0.52),
    Vec3::new(0.5, 0.82, 0.32),
    Vec3::new(0.99, 0.91, 0.15),
];

fn shade(share: f32) -> Color {
    let at = share.clamp(0.0, 1.0) * (SCALE.len() - 1) as f32;
    let low = (at as usize).min(SCALE.len() - 2);
    let [r, g, b] = SCALE[low].lerp(SCALE[low + 1], at - low as f32).to_array();
    Color::srgb(r, g, b)
}

/// The thickness with the strongest colour: only a few plates of the body are
/// thicker, as a single thick one would make all others look alike. And the thickest.
fn range(tank: &Tank, places: &Places) -> (f32, f32) {
    let mut all: Vec<(f32, f32)> = plates(tank, places)
        .filter(|p| p.2)
        .map(|p| (p.1, cross(&p.0).length()))
        .collect();
    all.sort_by(|a, b| a.0.total_cmp(&b.0));
    let whole: f32 = all.iter().map(|p| p.1).sum();
    let mut sum = 0.0;
    let top = all.iter().find(|p| {
        sum += p.1;
        sum >= whole * 0.96
    });
    let most = all.last().map_or(10.0, |p| p.0);
    (top.map_or(most, |p| p.0).max(8.0), most)
}

fn module_color(kind: ModuleKind) -> Color {
    match kind {
        ModuleKind::Engine => Color::srgb(0.9, 0.6, 0.0),
        ModuleKind::Ammo => Color::srgb(0.87, 0.25, 0.12),
        ModuleKind::Fuel => Color::srgb(0.95, 0.9, 0.3),
        ModuleKind::TurretRing => Color::srgb(0.35, 0.7, 0.92),
        ModuleKind::Gun => Color::srgb(0.0, 0.64, 0.46),
        ModuleKind::Optics => Color::srgb(0.84, 0.5, 0.7),
        ModuleKind::TrackL | ModuleKind::TrackR => Color::srgb(0.6, 0.6, 0.56),
    }
}

/// A colour with a little light from above, as nothing else lights these meshes.
fn lit(color: Color, normal: Vec3) -> [f32; 4] {
    const SUN: Vec3 = Vec3::new(-0.37, 0.8, -0.47);
    let light = 0.7 + 0.3 * normal.dot(SUN).max(0.0);
    let c = color.to_linear();
    [c.red * light, c.green * light, c.blue * light, c.alpha]
}

/// Triangles with colours that stand alone.
#[derive(Default)]
struct Sheet {
    points: Vec<Vec3>,
    colors: Vec<[f32; 4]>,
    /// Of the hatching; empty where there is none.
    places: Vec<Vec2>,
}

impl Sheet {
    fn add(&mut self, corners: [Vec3; 3], color: [f32; 4]) {
        self.points.extend(corners);
        self.colors.extend([color; 3]);
    }

    fn mesh(self) -> Mesh {
        let normals: Vec<Vec3> = (self.points.chunks(3))
            .flat_map(|c| [cross(&[c[0], c[1], c[2]]).normalize_or(Vec3::Y); 3])
            .collect();
        let mut mesh = Mesh::new(
            PrimitiveTopology::TriangleList,
            RenderAssetUsages::default(),
        )
        .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, self.points)
        .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, normals)
        .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, self.colors);
        if !self.places.is_empty() {
            mesh.insert_attribute(Mesh::ATTRIBUTE_UV_0, self.places);
        }
        mesh
    }
}

/// The body's plates, and those outside it, which are hatched.
fn by_thickness(tank: &Tank, places: &Places, top: f32) -> [Sheet; 2] {
    /// Metres from stripe to stripe.
    const STRIPE: f32 = 0.1;
    let mut out = [Sheet::default(), Sheet::default()];
    for (corners, thick, main) in plates(tank, places) {
        let normal = cross(&corners).normalize();
        let sheet = &mut out[usize::from(!main)];
        sheet.add(corners, lit(shade(thick / top), normal));
        if !main {
            let (right, up) = normal.any_orthonormal_pair();
            let flat = |p: Vec3| Vec2::new(p.dot(right), p.dot(up)) / STRIPE;
            sheet.places.extend(corners.map(flat));
        }
    }
    out
}

fn by_fate(pieces: &Pieces, fates: &[Fate]) -> Vec<[f32; 4]> {
    let color = |p: &Piece| {
        let fate = fates.get(p.spot as usize).copied();
        let color = fate.unwrap_or(Fate::Nothing).color();
        [lit(color, pieces.spots[p.spot as usize].normal); 3]
    };
    pieces.all.iter().flat_map(color).collect()
}

/// The modules as boxes, but for the tracks: those would hide the others.
fn boxes(armor: &Armor, places: &Places) -> Sheet {
    let mut out = Sheet::default();
    for (kind, node, min, max) in armor.modules.iter().filter(|m| !m.0.is_track()) {
        let place = places.of(*node);
        let (middle, half) = ((min + max) / 2.0, (max - min) / 2.0);
        for axis in 0..3 {
            for side in [-1.0, 1.0] {
                let mut out_ = Vec3::ZERO;
                out_[axis] = side;
                let (mut u, mut v) = (Vec3::ZERO, Vec3::ZERO);
                u[(axis + 1) % 3] = 1.0;
                v[(axis + 2) % 3] = side;
                let at =
                    |x: f32, y: f32| place.transform_point3(middle + (out_ + u * x + v * y) * half);
                let color = lit(module_color(*kind), place.transform_vector3(out_));
                let [a, b, c, d] = [at(-1., -1.), at(1., -1.), at(1., 1.), at(-1., 1.)];
                out.add([a, b, c], color);
                out.add([a, c, d], color);
            }
        }
    }
    out
}

/// Stripes with gaps, through which one sees what is behind.
fn hatching() -> Image {
    const SIZE: u32 = 32;
    let dot = |i: u32| {
        let on = (i % SIZE + i / SIZE) % SIZE < SIZE * 5 / 8;
        [255, 255, 255, if on { 255 } else { 0 }]
    };
    let mut image = Image::new(
        Extent3d {
            width: SIZE,
            height: SIZE,
            depth_or_array_layers: 1,
        },
        TextureDimension::D2,
        (0..SIZE * SIZE).flat_map(dot).collect(),
        TextureFormat::Rgba8UnormSrgb,
        RenderAssetUsages::RENDER_WORLD,
    );
    image.sampler = ImageSampler::Descriptor(ImageSamplerDescriptor {
        address_mode_u: ImageAddressMode::Repeat,
        address_mode_v: ImageAddressMode::Repeat,
        ..ImageSamplerDescriptor::linear()
    });
    image
}

// --- on show ---------------------------------------------------------------------

/// A mesh of one of the views, or the shell that struck.
#[derive(Component)]
struct Part;

/// What the meshes on show were made from.
#[derive(Resource, Default)]
struct Body {
    made: Option<(View, u32)>,
    armor: Option<Arc<Armor>>,
    places: Arc<Places>,
    /// The thickness with the strongest colour, and the thickest.
    range: (f32, f32),
    wheeled: bool,
    pieces: Arc<Pieces>,
    mesh: Handle<Mesh>,
    /// From where, and with what, the pieces were judged last.
    judged: Option<(Vec3, Round)>,
    work: Vec<Work>,
}

enum Work {
    Going(Task<Vec<Fate>>),
    Done(Vec<Fate>),
}

#[allow(clippy::too_many_arguments)]
fn make(
    stage: Res<Stage>,
    shown: Res<Shown>,
    old: Query<Entity, With<Part>>,
    mut body: ResMut<Body>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut materials: ResMut<Assets<StandardMaterial>>,
    mut images: ResMut<Assets<Image>>,
    mut commands: Commands,
) {
    let Some(tank) = &shown.tank else { return };
    let now = Some((stage.view, shown.count));
    if body.made == now {
        return;
    }
    for part in &old {
        commands.entity(part).despawn();
    }
    // Work still going on is given up with this.
    *body = Body {
        made: now,
        wheeled: tank.shape.tracks.wheeled(),
        ..default()
    };
    if let Some(struck) = &shown.struck {
        shell(struck, &mut meshes, &mut materials, &mut commands);
    }
    if stage.view == View::Classic {
        return;
    }
    let places = &shown.places;
    let armor = Arc::new(Armor::new(&tank.shape));
    body.places = Arc::new(places.clone());
    body.range = range(tank, places);
    let plain = StandardMaterial {
        unlit: true,
        cull_mode: None,
        ..default()
    };
    let mut put = |mesh: Handle<Mesh>, material: StandardMaterial| {
        let material = MeshMaterial3d(materials.add(material));
        commands.spawn((Prop, Part, NotShadowCaster, Mesh3d(mesh), material));
    };
    match stage.view {
        View::Classic => {}
        View::Armour => {
            let [main, spaced] = by_thickness(tank, places, body.range.0);
            put(meshes.add(main.mesh()), plain.clone());
            if !spaced.points.is_empty() {
                let hatched = StandardMaterial {
                    base_color_texture: Some(images.add(hatching())),
                    alpha_mode: AlphaMode::Mask(0.5),
                    ..plain
                };
                put(meshes.add(spaced.mesh()), hatched);
            }
        }
        View::Effective => {
            let pieces = cut(tank, places);
            let sheet = Sheet {
                points: pieces.all.iter().flat_map(|p| p.corners).collect(),
                colors: by_fate(&pieces, &[]),
                ..default()
            };
            body.mesh = meshes.add(sheet.mesh());
            body.pieces = Arc::new(pieces);
            put(body.mesh.clone(), plain);
        }
        View::Modules => {
            put(meshes.add(boxes(&armor, places).mesh()), plain.clone());
            let [mut main, _] = by_thickness(tank, places, body.range.0);
            for (color, c) in main.colors.iter_mut().zip(
                main.points
                    .chunks(3)
                    .flat_map(|c| [cross(&[c[0], c[1], c[2]]).normalize_or(Vec3::Y); 3]),
            ) {
                *color = lit(Color::srgba(0.75, 0.78, 0.7, 0.13), c);
            }
            let glass = StandardMaterial {
                alpha_mode: AlphaMode::Blend,
                cull_mode: Some(bevy::render::render_resource::Face::Back),
                ..plain
            };
            put(meshes.add(main.mesh()), glass);
        }
    }
    body.armor = Some(armor);
}

/// The shell on its way, and a mark where it struck.
fn shell(
    struck: &Struck,
    meshes: &mut Assets<Mesh>,
    materials: &mut Assets<StandardMaterial>,
    commands: &mut Commands,
) {
    let way = struck.way.normalize_or(Vec3::NEG_Z);
    let wide = (struck.caliber / 2000.0).clamp(0.02, 0.09);
    let (head, long) = (wide * 7.0, 4.5);
    let paint = |c: Color| StandardMaterial {
        base_color: c,
        unlit: true,
        ..default()
    };
    let steel = materials.add(paint(ACCENT));
    let mark = materials.add(paint(if struck.pierced { BAD } else { INK }));
    let turn = Quat::from_rotation_arc(Vec3::Y, way);
    let place = |back: f32| Transform::from_translation(struck.at - way * back).with_rotation(turn);
    let parts = [
        (
            meshes.add(Cone::new(wide * 2.2, head)),
            &steel,
            place(head / 2.0),
        ),
        (
            meshes.add(Cylinder::new(wide * 0.8, long)),
            &steel,
            place(head + long / 2.0),
        ),
        (
            meshes.add(Sphere::new(wide * 1.5)),
            &mark,
            Transform::from_translation(struck.at),
        ),
    ];
    for (mesh, material, place) in parts {
        let material = MeshMaterial3d(material.clone());
        commands.spawn((Prop, Part, NotShadowCaster, Mesh3d(mesh), material, place));
    }
}

/// Keeps the colours of the pieces right for where one looks from. The last ones
/// stay until the new ones are there.
fn judge_all(
    stage: Res<Stage>,
    eye: Query<&Transform, With<Eye>>,
    mut body: ResMut<Body>,
    mut meshes: ResMut<Assets<Mesh>>,
) {
    let (Some(armor), Ok(eye)) = (body.armor.clone(), eye.single()) else {
        return;
    };
    if stage.view != View::Effective || body.pieces.spots.is_empty() {
        return;
    }
    if !body.work.is_empty() {
        for work in &mut body.work {
            if let Work::Going(task) = work
                && let Some(fates) = check_ready(task)
            {
                *work = Work::Done(fates);
            }
        }
        if body.work.iter().any(|w| matches!(w, Work::Going(_))) {
            return;
        }
        let fates = std::mem::take(&mut body.work).into_iter();
        let fates: Vec<Fate> = fates
            .flat_map(|w| match w {
                Work::Done(fates) => fates,
                Work::Going(_) => Vec::new(),
            })
            .collect();
        if let Some(mut mesh) = meshes.get_mut(&body.mesh) {
            mesh.insert_attribute(Mesh::ATTRIBUTE_COLOR, by_fate(&body.pieces, &fates));
        }
    }
    let (eye, by) = (eye.translation, stage.shell);
    if (body.judged).is_some_and(|(e, b)| b == by && e.distance_squared(eye) < 4e-4) {
        return;
    }
    body.judged = Some((eye, by));
    let count = body.pieces.spots.len();
    let pool = AsyncComputeTaskPool::get();
    let work = (0..HANDS).map(|i| {
        let (pieces, places, armor) = (body.pieces.clone(), body.places.clone(), armor.clone());
        let part = count * i / HANDS..count * (i + 1) / HANDS;
        Work::Going(
            pool.spawn(async move { judge_spots(&pieces.spots[part], &armor, &places, eye, by) }),
        )
    });
    body.work = work.collect();
}

/// The tracks, and the way of a shell inside the tank.
fn lines(body: Res<Body>, shown: Res<Shown>, mut plain: Gizmos, mut through: Gizmos<Through>) {
    if let Some(struck) = &shown.struck {
        let way = struck.way.normalize_or(Vec3::NEG_Z);
        let inside = if struck.pierced { 9 } else { 0 };
        for i in 0..inside {
            let from = struck.at + way * (i as f32 * 0.2 + 0.05);
            through.line(from, from + way * 0.1, BAD);
        }
        // Where it struck, whatever stands before it.
        let (right, up) = way.any_orthonormal_pair();
        for side in [right, up] {
            through.line(struck.at - side * 0.16, struck.at + side * 0.16, INK);
        }
    }
    let Some(armor) = &body.armor else { return };
    for (kind, node, min, max) in armor.modules.iter().filter(|m| m.0.is_track()) {
        let size = Transform::from_translation((min + max) / 2.0).with_scale(max - min);
        let place = tanks::transform(body.places.of(*node));
        plain.cube(place * size, module_color(*kind).with_alpha(0.6));
    }
}

// --- the bar below it ------------------------------------------------------------

/// What the colours mean, and the shell to choose; made anew with the view.
#[derive(Component, Clone, Debug, Default)]
struct Legend(Option<String>);

/// Tells about what the pointer is on.
#[derive(Component, Clone, Copy, Debug, Default)]
struct Readout;

/// The views to choose from. About 400 wide, and up to 540 with what belongs to them.
pub fn bar() -> impl Scene {
    let views: Vec<Box<dyn Scene>> = (View::ALL.into_iter())
        .map(|(view, name)| -> Box<dyn Scene> {
            Box::new(small(name, Act::Look(Change::View(view)), false))
        })
        .collect();
    bsn! {
        Node {
            flex_direction: FlexDirection::Column,
            align_items: AlignItems::Center,
            row_gap: px(5),
            flex_shrink: 0.0,
        }
        Pickable::IGNORE
        Children [
            @words("", 15.0, INK)
            Readout
            template(|_| Ok(shadow()))
            --
            Legend(None)
            Node {
                flex_direction: FlexDirection::Column,
                align_items: AlignItems::Center,
                row_gap: px(5),
                padding: UiRect::axes(px(10), px(6)),
                border_radius: BorderRadius::all(px(4)),
                display: Display::None,
            }
            BackgroundColor(PANEL)
            --
            Node { column_gap: px(4) }
            Pickable::IGNORE
            Children [ {views} ]
        ]
    }
}

fn swatch(color: Color, text: String) -> Box<dyn Scene> {
    Box::new(bsn! {
        Node { align_items: AlignItems::Center, column_gap: px(5), flex_shrink: 0.0 }
        Pickable::IGNORE
        Children [
            Node { width: px(13), height: px(13), border_radius: BorderRadius::all(px(2)) }
            BackgroundColor(color)
            Pickable::IGNORE
            --
            @words(text, 14.0, INK)
        ]
    })
}

fn line(contents: Vec<Box<dyn Scene>>) -> Box<dyn Scene> {
    Box::new(bsn! {
        Node {
            align_items: AlignItems::Center,
            justify_content: JustifyContent::Center,
            flex_wrap: FlexWrap::Wrap,
            column_gap: px(11),
            row_gap: px(3),
            max_width: px(520),
        }
        Pickable::IGNORE
        Children [ {contents} ]
    })
}

fn steps(name: &str, value: f32, act: fn(i32) -> Change) -> Box<dyn Scene> {
    let value = format!("{value:.0} mm");
    let name = name.to_string();
    let step = |(text, by): (&str, i32)| -> Box<dyn Scene> {
        Box::new(small(text, Act::Look(act(by)), false))
    };
    let less: Vec<_> = [("-10", -10), ("-", -1)].map(step).into();
    let more: Vec<_> = [("+", 1), ("+10", 10)].map(step).into();
    Box::new(bsn! {
        Node { align_items: AlignItems::Center, column_gap: px(3) }
        Pickable::IGNORE
        Children [
            @words(name, 14.0, QUIET)
            Node { margin: UiRect::right(px(3)) }
            --
            {less}
            --
            Node { width: px(54), justify_content: JustifyContent::Center }
            Pickable::IGNORE
            Children [ @words(value, 14.0, ACCENT) ]
            --
            {more}
        ]
    })
}

fn explain(stage: &Stage, body: &Body) -> Vec<Box<dyn Scene>> {
    match stage.view {
        View::Classic => Vec::new(),
        View::Armour => {
            let (top, most) = body.range;
            let last = SCALE.len() - 1;
            let mark = |i: usize| {
                let share = i as f32 / last as f32;
                let more = if i == last && most > top + 1.0 {
                    " or more"
                } else {
                    ""
                };
                swatch(shade(share), format!("{:.0} mm{more}", top * share))
            };
            vec![
                line((0..=last).map(mark).collect()),
                Box::new(words(
                    "Hatched: outside the body, it only takes strength off a shell",
                    13.0,
                    QUIET,
                )),
            ]
        }
        View::Effective => {
            let fates = Fate::ALL.map(|(f, name)| swatch(f.color(), name.into()));
            let kinds = [
                ShellKind::Ap,
                ShellKind::Apcr,
                ShellKind::Aphe,
                ShellKind::Heat,
                ShellKind::He,
                ShellKind::Hesh,
            ];
            // Flame is only for tanks that throw it.
            let flame = stage.own.iter().any(|r| r.kind == ShellKind::Flame);
            let kinds = kinds.into_iter().chain(flame.then_some(ShellKind::Flame));
            let kinds = kinds.map(|k| -> Box<dyn Scene> {
                let act = Act::Look(Change::Kind(k));
                Box::new(small(detail::shell(k), act, stage.shell.kind == k))
            });
            vec![
                line(fates.into()),
                Box::new(bsn! {
                    Node { column_gap: px(4) }
                    Pickable::IGNORE
                    Children [ {kinds.collect::<Vec<_>>()} ]
                }),
                line(vec![
                    steps("Penetration", stage.shell.pen, Change::Pen),
                    steps("Calibre", stage.shell.caliber, Change::Caliber),
                ]),
            ]
        }
        View::Modules => {
            let has = |k: &ModuleKind| {
                let mut all = body.armor.iter().flat_map(|a| &a.modules);
                all.any(|m| m.0 == *k)
            };
            let kinds = ModuleKind::ALL.into_iter().filter(has);
            let marks = kinds.map(|k| match k {
                ModuleKind::TrackL | ModuleKind::TrackR if body.wheeled => (k, "Wheels"),
                ModuleKind::TrackL | ModuleKind::TrackR => (k, "Tracks"),
                _ => (k, hud::module(k, body.wheeled)),
            });
            let mut marks: Vec<_> = marks.map(|(k, name)| (module_color(k), name)).collect();
            marks.dedup_by_key(|m| m.1);
            let marks = marks.into_iter().map(|(c, name)| swatch(c, name.into()));
            vec![line(marks.collect())]
        }
    }
}

#[allow(clippy::type_complexity)]
fn legend(
    stage: Res<Stage>,
    body: Res<Body>,
    mut places: Query<(Entity, &mut Legend, &mut Node)>,
    mut buttons: Query<(&Act, &mut Chosen)>,
    mut commands: Commands,
) {
    for (act, mut chosen) in &mut buttons {
        if let Act::Look(Change::View(view)) = act
            && chosen.0 != (*view == stage.view)
        {
            chosen.0 = *view == stage.view;
        }
    }
    let key = match stage.view {
        View::Effective => format!("{:?}{:?}", stage.shell, stage.own),
        view => format!("{view:?}{:?}", body.made),
    };
    for (place, mut made, mut node) in &mut places {
        if made.0.as_ref() == Some(&key) {
            continue;
        }
        made.0 = Some(key.clone());
        node.display = if stage.view == View::Classic {
            Display::None
        } else {
            Display::Flex
        };
        refill(&mut commands, place, explain(&stage, &body));
    }
}

/// What a ray meets, in words.
fn tell(
    view: View,
    body: &Body,
    armor: &Armor,
    eye: Vec3,
    dir: Vec3,
    shell: Round,
) -> Option<String> {
    if view == View::Modules {
        let met = armor.modules.iter().filter_map(|(kind, node, min, max)| {
            let (p, d) = into_frame(body.places.of(*node), eye, dir);
            let (near, _) = ray_box(p, d, *min, *max)?;
            Some((kind.is_track(), near, *kind))
        });
        // The tracks are only drawn as frames: what is behind them comes first.
        let first = met.min_by(|a, b| a.0.cmp(&b.0).then(a.1.total_cmp(&b.1)))?;
        return Some(hud::module(first.2, body.wheeled).into());
    }
    let met = armor.trace(&body.places, eye, dir, 100.0);
    let first = met.first()?.distance;
    let judged = judge(armor, &body.places, eye, eye + dir * first, shell);
    let name = detail::shell(shell.kind);
    let plates: Vec<String> = judged.plates.iter().map(|p| format!("{p:.0}")).collect();
    let plates = plates.join(" + ");
    let against = format!("{name} with {:.0} mm", shell.pen);
    let end = match judged.fate {
        Fate::Nothing if plates.is_empty() => return Some("Nothing behind it to go into".into()),
        Fate::Nothing => return Some(format!("{plates} mm, with nothing behind it")),
        Fate::Bounces => return Some(format!("{plates} mm, too steep: {name} bounces")),
        Fate::Through => "goes through",
        Fate::Even => "may go through",
        Fate::Stopped => "is stopped",
    };
    let armor = judged.armor;
    Some(match plates.is_empty() {
        true => format!("{armor:.0} mm: {against} {end}"),
        false => format!("{plates} mm, {armor:.0} mm at this angle: {against} {end}"),
    })
}

#[allow(clippy::too_many_arguments, clippy::type_complexity)]
fn point(
    stage: Res<Stage>,
    body: Res<Body>,
    hovers: Res<HoverMap>,
    pads: Query<(), With<Pad>>,
    window: Query<&Window, With<PrimaryWindow>>,
    eye: Query<(&Camera, &Transform), With<Eye>>,
    mut texts: Query<&mut Text, With<Readout>>,
    mut last: Local<Option<(Ray3d, Round, Option<(View, u32)>)>>,
) {
    let free = (hovers.values()).any(|over| over.keys().any(|e| pads.contains(*e)));
    let at = window.single().ok().and_then(Window::cursor_position);
    let ray = at.filter(|_| free).and_then(|at| {
        let (camera, place) = eye.single().ok()?;
        let place = GlobalTransform::from(*place);
        camera.viewport_to_world(&place, at).ok()
    });
    let now = ray.map(|r| (r, stage.shell, body.made));
    if *last == now && now.is_some() {
        return;
    }
    *last = now;
    let said = (ray.zip(body.armor.as_ref())).and_then(|(r, armor)| {
        tell(
            stage.view,
            &body,
            armor,
            r.origin,
            *r.direction,
            stage.shell,
        )
    });
    let said = said.unwrap_or_default();
    for mut text in &mut texts {
        if text.0 != said {
            text.0.clone_from(&said);
        }
    }
}

#[cfg(test)]
mod tests {
    use bevy::math::Affine3A;
    use tanks_core::Assets as Files;
    use tanks_sim::drive;

    use super::*;
    use crate::{
        session::Session,
        tests::{bare, until_true},
    };

    fn files() -> Files {
        Files::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap()
    }

    /// With its turrets and guns turned off their places.
    fn turned(tank: &Tank) -> (Vec<f32>, Vec<(f32, f32)>) {
        let turrets = (0..tank.shape.turrets.len()).map(|i| 0.7 - i as f32);
        (turrets.collect(), vec![(0.05, 0.1); tank.shape.guns.len()])
    }

    fn posed(tank: &Tank) -> Places {
        let (turrets, guns) = turned(tank);
        drive::places(tank, Affine3A::IDENTITY, &turrets, &guns)
    }

    const EYE: Vec3 = Vec3::new(3.0, 3.0, -9.0);

    #[test]
    fn pieces_tell_what_the_battle_would() {
        let files = files();
        let id = ["t6-smk", "t7-skoda-t-40", "t10-t-55a"];
        for tank in id.map(|id| files.tank(id).unwrap()) {
            let (places, armor) = (posed(tank), Armor::new(&tank.shape));
            let pieces = cut(tank, &places);
            let mut met = [0; 2];
            for shell in Round::of(tank) {
                let fates = judge_spots(&pieces.spots, &armor, &places, EYE, shell);
                let seen = pieces.spots.iter().zip(&fates).step_by(7);
                for (spot, fate) in seen.filter(|s| *s.1 != Fate::Nothing) {
                    let way = spot.at - EYE;
                    let dir = way.normalize();
                    let met_ = armor.trace(&places, EYE, dir, way.length() + BEHIND);
                    let out = armor::resolve(&met_, dir, shell.kind, shell.caliber, shell.pen);
                    match fate {
                        Fate::Through => assert_eq!(out.verdict, Verdict::Pierced),
                        Fate::Bounces => assert_eq!(out.verdict, Verdict::Bounced),
                        Fate::Stopped => assert_ne!(out.verdict, Verdict::Pierced),
                        _ => assert!((0.88..1.13).contains(&(shell.pen / out.armor))),
                    }
                    met[usize::from(*fate == Fate::Through)] += 1;
                }
            }
            assert!(met.iter().all(|n| *n > 20), "{}: {met:?}", tank.shape.id);
        }
    }

    #[test]
    fn no_tank_is_cut_too_small() {
        for tank in &files().tanks {
            let places = posed(tank);
            let pieces = cut(tank, &places);
            let (all, plates) = (pieces.all.len(), plates(tank, &places).count());
            let id = &tank.shape.id;
            assert!(all < 25_000 + plates, "{id}: {all} of {plates}");
            assert!(pieces.spots.len() < 20_000, "{id}: {}", pieces.spots.len());
            let (top, most) = range(tank, &places);
            assert!(top <= most.max(8.0) && top > 0.0);
        }
    }

    #[test]
    fn plates_turn_with_the_turret() {
        let files = files();
        let tank = files.tank("t6-smk").unwrap();
        let places = posed(tank);
        let armor = Armor::new(&tank.shape);
        // Every mark of the armour lies on a plate that is drawn.
        let drawn: Vec<Vec3> = plates(tank, &places)
            .map(|(c, ..)| (c[0] + c[1] + c[2]) / 3.0)
            .collect();
        for (node, at, _) in armor.marks.iter().step_by(5) {
            let at = places.of(*node).transform_point3(*at);
            assert!(drawn.iter().any(|d| d.distance(at) < 1e-3));
        }
    }

    #[test]
    fn a_shell_is_chosen() {
        let own = Round {
            kind: ShellKind::Heat,
            pen: 90.0,
            caliber: 75.0,
        };
        let mut stage = Stage {
            own: vec![own],
            ..default()
        };
        perform(Change::Kind(ShellKind::Heat), &mut stage);
        assert_eq!(stage.shell, own);
        perform(Change::Kind(ShellKind::He), &mut stage);
        perform(Change::Pen(-100), &mut stage);
        assert_eq!((stage.shell.kind, stage.shell.pen), (ShellKind::He, 5.0));
        perform(Change::View(View::Modules), &mut stage);
        assert_eq!(stage.view, View::Modules);
    }

    #[test]
    fn every_view_of_a_tank_comes_up() {
        let mut app = bare();
        // No graphics card tells the camera how large its picture is, so none moves it.
        app.update();
        app.world_mut()
            .spawn_scene(bsn! { Node { width: percent(100) } Children [ @bar() ] })
            .unwrap();
        for id in ["t6-smk", "t4-tatra-tt-vz-35", "t10-t-55a"] {
            let world = app.world_mut();
            world.resource_mut::<super::super::Garage>().viewed = Some(id.into());
            for view in [View::Armour, View::Effective, View::Modules, View::Classic] {
                let change = Act::Look(Change::View(view));
                let mut buttons = app.world_mut().query::<(Entity, &Act)>();
                let button = buttons.iter(app.world()).find(|b| *b.1 == change);
                let entity = button.unwrap().0;
                app.world_mut()
                    .trigger(bevy::ui_widgets::Activate { entity });
                until_true(&mut app, |world| {
                    let body = world.resource::<Body>();
                    let count = world.resource::<Shown>().count;
                    let done = body.made == Some((view, count))
                        && (view != View::Effective || body.judged.is_some())
                        && body.work.is_empty();
                    let mut parts = world.query_filtered::<(), With<Part>>();
                    let parts = parts.iter(world).count();
                    done && (parts > 0) == (view != View::Classic)
                });
            }
            let world = app.world();
            assert_eq!(world.resource::<Stage>().own.len(), {
                let files = world.resource::<Session>().files.as_ref().unwrap();
                files.tank(id).unwrap().stats.guns[0].shells.len()
            });
        }
    }

    #[test]
    fn a_strike_is_shown_on_the_tank_as_it_stood() {
        let mut app = bare();
        let files = files();
        let tank = files.tank("t6-smk").unwrap();
        let (turrets, guns) = turned(tank);
        let struck = Struck {
            tank: "t6-smk".into(),
            upgrades: Vec::new(),
            look: None,
            turrets,
            guns,
            at: Vec3::new(0.0, 1.2, -3.0),
            way: Vec3::Z,
            kind: ShellKind::Ap,
            caliber: 76.0,
            pen: 81.0,
            pierced: true,
        };
        app.update();
        let mut stage = app.world_mut().resource_mut::<Stage>();
        stage.view = View::Modules;
        stage.struck = Some(struck);
        let places = posed(tank);
        // The model's parts stand where the battle had them.
        until_true(&mut app, |world| {
            let mut all = world.query::<(&Name, &GlobalTransform)>();
            let stands = |name: &str, place: &Affine3A| {
                let mut all = all.iter(world).filter(|n| n.0.as_str() == name);
                all.any(|n| n.1.affine().abs_diff_eq(*place, 2e-3))
            };
            let mut stands = stands;
            stands("turret-1", &places.turrets[1]) && stands("gun-0", &places.guns[0])
        });
        let stage = app.world().resource::<Stage>();
        assert_eq!((stage.view, stage.shell.pen), (View::Armour, 81.0));
        app.world_mut().resource_mut::<Stage>().struck = None;
        app.update();
        app.update();
        assert_eq!(app.world().resource::<Stage>().view, View::Modules);
        assert!(app.world().resource::<Shown>().struck.is_none());
    }

    #[test]
    fn marks_go_round_the_barrel() {
        let mut app = bare();
        app.update();
        app.world_mut()
            .resource_mut::<super::super::Garage>()
            .viewed = Some("t7-skoda-t-40".into());
        let mut account =
            app.world()
                .resource::<crate::account::Account>()
                .loose(default(), "t1-tks", 0);
        let far = tanks_core::economy::Sum {
            experience: 1_000_000,
            silver: 0,
        };
        let deed = r#"{"battles": 9, "recent": [2.0, 2.0, 2.0, 2.0, 2.0]}"#;
        let deed = serde_json::from_str(deed).unwrap();
        account.earn(far, 0, "t7-skoda-t-40", |d| *d = deed);
        app.insert_resource(account);
        until_true(&mut app, |world| {
            let mut rings = world.query::<(&crate::rings::Ring, &ChildOf)>();
            let gun = rings.iter(world).next().map(|r| r.1.parent());
            gun.and_then(|g| world.get::<Name>(g))
                .is_some_and(|n| n.as_str() == "gun-0")
        });
    }
}
