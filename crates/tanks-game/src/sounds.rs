//! Sounds. The files' licence keeps them out of the repository, so a clone is
//! silent: see `assets/audio/CREDITS.md`.

use std::time::Duration;

use bevy::{audio::Volume, prelude::*};
use tanks_core::GunKind;
use tanks_sim::{Event, Hit, Reason, geom::Dice};

use crate::{
    Screen, Step,
    camera::Eye,
    preferences::Saved,
    session::{Battlefield, Happened},
    tanks::{Model, Tanks},
};

pub fn plugin(app: &mut App) {
    app.init_resource::<Bank>()
        .add_message::<Cue>()
        .add_systems(
            Update,
            react.in_set(Step::Show).run_if(in_state(Screen::Battle)),
        )
        .add_systems(
            Update,
            (found, chime)
                .chain()
                .in_set(Step::Show)
                .run_if(in_state(Screen::Battle)),
        )
        .add_systems(
            Update,
            engines.in_set(Step::Show).run_if(in_state(Screen::Battle)),
        );
}

/// The sounds in the program itself. Their licence forbids handing them out as files.
#[cfg(not(feature = "sealed"))]
const SEALED: &[(&str, &[u8])] = &[];
#[cfg(feature = "sealed")]
const SEALED: &[(&str, &[u8])] = &{
    macro_rules! sounds {
        ($($name:literal)*) => {
            [$(($name, include_bytes!(concat!("../../../assets/audio/", $name)) as &[u8])),*]
        };
    }
    sounds!("explosion-0.ogg" "explosion-1.ogg" "explosion-2.ogg" "explosion-3.ogg" "explosion-4.ogg" "far-gun-0.ogg" "far-gun-1.ogg" "far-gun-2.ogg" "hit-metal-0.ogg" "hit-metal-1.ogg" "hit-metal-2.ogg" "hit-metal-3.ogg" "hit-metal-4.ogg" "machine-gun-0.ogg" "machine-gun-1.ogg" "machine-gun-2.ogg" "machine-gun-3.ogg" "machine-gun-4.ogg" "naval-gun-0.ogg" "naval-gun-1.ogg" "naval-gun-2.ogg" "tank-engine.ogg" "tank-gun-0.ogg" "tank-gun-1.ogg" "tank-gun-2.ogg")
};

#[derive(Resource)]
struct Bank {
    cannon: Vec<Handle<AudioSource>>,
    big: Vec<Handle<AudioSource>>,
    far: Vec<Handle<AudioSource>>,
    machine_gun: Vec<Handle<AudioSource>>,
    metal: Vec<Handle<AudioSource>>,
    explosion: Vec<Handle<AudioSource>>,
    engine: Option<Handle<AudioSource>>,
}

impl FromWorld for Bank {
    fn from_world(world: &mut World) -> Self {
        // Tests make no noise.
        let silent = world.resource::<crate::args::Args>().shots.is_some();
        let folder = tanks_core::Assets::folder().join("audio");
        let server = world.resource::<AssetServer>();
        let load = |name: String| {
            if let Some((_, bytes)) = SEALED.iter().find(|(n, _)| *n == name) {
                let bytes = (*bytes).into();
                return (!silent).then(|| server.add(AudioSource { bytes }));
            }
            let there = !silent && folder.join(&name).is_file();
            there.then(|| server.load::<AudioSource>(format!("audio/{name}")))
        };
        let all = |name: &str| {
            (0..8)
                .filter_map(|i| load(format!("{name}-{i}.ogg")))
                .collect()
        };
        Self {
            cannon: all("tank-gun"),
            big: all("naval-gun"),
            far: all("far-gun"),
            machine_gun: all("machine-gun"),
            metal: all("hit-metal"),
            explosion: all("explosion"),
            engine: load("tank-engine.ogg".into()),
        }
    }
}

fn react(
    mut events: MessageReader<Happened>,
    bank: Res<Bank>,
    saved: Res<Saved>,
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    eye: Single<&Transform, With<Eye>>,
    mut dice: Local<Option<Dice>>,
    mut commands: Commands,
) {
    let dice = dice.get_or_insert_with(|| Dice::new(9));
    let ears = eye.translation;
    let mut left = 10;
    for Happened(event) in events.read() {
        let (sounds, at, loud, reach) = match *event {
            Event::Fired {
                gun_kind,
                caliber,
                pos,
                tank,
                ..
            } => {
                let own = field.you == Some(tank as usize);
                let base = if own { 0.75 } else { 0.9 };
                match gun_kind {
                    GunKind::Cannon if pos.distance(ears) > 220.0 => (&bank.far, pos, 0.8, 260.0),
                    GunKind::Cannon if caliber >= 85.0 => (&bank.big, pos, base, 90.0),
                    GunKind::Cannon => (&bank.cannon, pos, base * (0.5 + caliber / 150.0), 70.0),
                    GunKind::Rocket => (&bank.cannon, pos, base * 0.45, 60.0),
                    // There is no sound for it yet, and a gun's would be wrong.
                    GunKind::Flame => continue,
                    _ => (&bank.machine_gun, pos, 0.4, 40.0),
                }
            }
            Event::Impact {
                pos,
                hit: Hit::Pierced | Hit::Stopped | Hit::Bounced,
                ..
            } => (&bank.metal, pos, 0.8, 45.0),
            Event::Damage {
                tank,
                amount,
                reason: Reason::Ram,
                ..
            } => {
                let Some(t) = tanks.list.get(tank as usize).filter(|t| t.known) else {
                    continue;
                };
                (
                    &bank.metal,
                    t.pose.body.pos,
                    0.7 + (amount / 300.0).min(0.6),
                    80.0,
                )
            }
            Event::Killed { tank, .. } => {
                let Some(t) = tanks.list.get(tank as usize) else {
                    continue;
                };
                (&bank.explosion, t.pose.body.pos, 1.0, 110.0)
            }
            _ => continue,
        };
        if sounds.is_empty() || left == 0 {
            continue;
        }
        left -= 1;
        // Quieter with distance; the side it comes from is Bevy's part.
        let distance = at.distance(ears);
        let volume = loud / (1.0 + (distance / reach).powi(2)) * saved.master() * saved.effects();
        if volume < 0.02 {
            continue;
        }
        let near = ears + (at - ears).normalize_or(Vec3::NEG_Z);
        commands.spawn((
            AudioPlayer(sounds[dice.below(sounds.len())].clone()),
            PlaybackSettings::DESPAWN
                .with_spatial(true)
                .with_volume(Volume::Linear(volume))
                .with_speed(dice.range(0.93, 1.07)),
            Transform::from_translation(near),
            DespawnOnExit(Screen::Battle),
        ));
    }
}

/// News that a few notes tell the player, besides what the battle itself sounds like.
#[derive(Message, Clone, Copy, Debug, PartialEq, Eq)]
pub enum Cue {
    /// The enemy has found the own tank.
    Spotted,
    Kill,
    /// A part of the own tank.
    Broken,
    Mended,
}

impl Cue {
    /// Two notes, in hertz: good news and warnings rise, losses fall.
    fn notes(self) -> [f32; 2] {
        match self {
            Self::Spotted => [620.0, 930.0],
            Self::Kill => [784.0, 1175.0],
            Self::Broken => [330.0, 220.0],
            Self::Mended => [440.0, 554.0],
        }
    }
}

/// Notices when the enemy finds the own tank.
fn found(
    field: Res<Battlefield>,
    tanks: Res<Tanks>,
    mut was: Local<bool>,
    mut cues: MessageWriter<Cue>,
) {
    let own = field.you.and_then(|i| tanks.list.get(i));
    let seen = own.is_some_and(|t| t.spotted && t.hp > 0);
    if seen && !std::mem::replace(&mut *was, seen) {
        cues.write(Cue::Spotted);
    }
    *was = seen;
}

/// Plays the notes of the last news, the second a little after the first.
fn chime(
    mut cues: MessageReader<Cue>,
    saved: Res<Saved>,
    time: Res<Time>,
    args: Res<crate::args::Args>,
    mut second: Local<Option<(f32, f32)>>,
    mut pitches: ResMut<Assets<Pitch>>,
    mut commands: Commands,
) {
    let cue = cues.read().last();
    if args.shots.is_some() {
        return;
    }
    let mut note = |tone: f32| {
        commands.spawn((
            AudioPlayer(pitches.add(Pitch::new(tone, Duration::from_millis(110)))),
            PlaybackSettings::DESPAWN
                .with_volume(Volume::Linear(0.16 * saved.master() * saved.effects())),
            DespawnOnExit(Screen::Battle),
        ));
    };
    if let Some(cue) = cue {
        let [first, next] = cue.notes();
        note(first);
        *second = Some((0.15, next));
    }
    if let Some((left, tone)) = &mut *second {
        *left -= time.delta_secs();
        if *left <= 0.0 {
            note(*tone);
            *second = None;
        }
    }
}

#[derive(Component)]
struct Engine(usize);

fn engines(
    bank: Res<Bank>,
    saved: Res<Saved>,
    tanks: Res<Tanks>,
    eye: Single<&Transform, (With<Eye>, Without<Engine>)>,
    models: Query<&Model>,
    mut running: Query<(&Engine, &mut AudioSink)>,
    mut started: Local<usize>,
    mut commands: Commands,
    new: Query<(), Added<Eye>>,
) {
    let Some(sound) = &bank.engine else { return };
    if !new.is_empty() {
        *started = 0;
    }
    if *started < models.iter().count() {
        commands.spawn((
            Engine(*started),
            AudioPlayer(sound.clone()),
            PlaybackSettings::LOOP.with_volume(Volume::SILENT),
            DespawnOnExit(Screen::Battle),
        ));
        *started += 1;
    }
    for (Engine(i), mut sink) in &mut running {
        let Some(t) = tanks.list.get(*i) else {
            continue;
        };
        let distance = t.pose.body.pos.distance(eye.translation);
        let on = t.known && t.hp > 0;
        let work = (t.pose.body.speed.abs() / 12.0).min(1.0);
        let loud = if on {
            (0.16 + 0.2 * work) / (1.0 + (distance / 14.0).powi(2))
                * saved.master()
                * saved.effects()
        } else {
            0.0
        };
        sink.set_volume(Volume::Linear(loud));
        sink.set_speed(0.75 + 0.5 * work);
    }
}
