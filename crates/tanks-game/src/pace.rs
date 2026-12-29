//! How fast pictures are drawn: more often than the screen shows them, so that
//! the newest is fresh, but not as often as the computer can.

use std::time::{Duration, Instant};

use bevy::{
    prelude::*,
    window::{Monitor, PrimaryMonitor},
    winit::WinitSettings,
};

use crate::{Screen, Step, args::Args, mine::Mine};

pub fn plugin(app: &mut App) {
    app.add_systems(Last, (measure, wait).chain());
    if app.world().resource::<Args>().shots.is_some() {
        // A hidden window would else be held at 60 pictures a second.
        app.insert_resource(WinitSettings::continuous())
            .init_resource::<Laps>()
            .add_systems(First, |mut l: ResMut<Laps>| l.lap("render"))
            .add_systems(
                PreUpdate,
                (|mut l: ResMut<Laps>| l.lap("fixed")).in_set(Step::Read),
            )
            .add_systems(
                Update,
                (
                    (|mut l: ResMut<Laps>| l.lap("before")).before(Step::Read),
                    (|mut l: ResMut<Laps>| l.lap("read"))
                        .after(Step::Read)
                        .before(Step::Place),
                    (|mut l: ResMut<Laps>| l.lap("place"))
                        .after(Step::Place)
                        .before(Step::Look),
                    (|mut l: ResMut<Laps>| l.lap("look"))
                        .after(Step::Look)
                        .before(Step::Show),
                    (|mut l: ResMut<Laps>| l.lap("show")).after(Step::Show),
                ),
            )
            .add_systems(
                PostUpdate,
                (|mut l: ResMut<Laps>| l.lap("rest")).before(TransformSystems::Propagate),
            )
            .add_systems(Last, (|mut l: ResMut<Laps>| l.lap("post")).before(measure))
            .add_systems(Last, (|mut l: ResMut<Laps>| l.lap("wait")).after(wait));
    }
}

/// Where a frame's time goes, for tests.
#[derive(Resource, Default)]
struct Laps {
    last: Option<Instant>,
    sums: Vec<(&'static str, f32, u32)>,
}

impl Laps {
    fn lap(&mut self, name: &'static str) {
        let now = Instant::now();
        if let Some(last) = self.last.replace(now) {
            let ms = (now - last).as_secs_f32() * 1000.0;
            match self.sums.iter_mut().find(|s| s.0 == name) {
                Some(s) => (s.1, s.2) = (s.1 + ms, s.2 + 1),
                None => self.sums.push((name, ms, 1)),
            }
        }
    }
}

/// Waits before the next frame reads the mouse, not after.
fn wait(
    screen: Res<State<Screen>>,
    monitor: Query<&Monitor, With<PrimaryMonitor>>,
    mut next: Local<Option<Instant>>,
) {
    let hertz = monitor
        .iter()
        .find_map(|m| m.refresh_rate_millihertz)
        .unwrap_or(60_000);
    let hertz = hertz as f64 / 1000.0;
    let rate = if *screen.get() == Screen::Battle {
        (hertz * 2.0).clamp(120.0, 300.0)
    } else {
        hertz
    };
    let gap = Duration::from_secs_f64(1.0 / rate);
    let now = Instant::now();
    let due = next.unwrap_or(now);
    if due > now {
        std::thread::sleep(due - now);
    }
    // After a slow frame it does not hurry to catch up.
    *next = Some(due.max(now) + gap);
}

/// In a test, tells how smooth the garage or the battle ran, and how well the
/// prediction held.
fn measure(
    args: Res<Args>,
    screen: Res<State<Screen>>,
    time: Res<Time<Real>>,
    mine: Res<Mine>,
    laps: Option<Res<Laps>>,
    mut frames: Local<Vec<f32>>,
    mut said: Local<Option<Screen>>,
) {
    if args.shots.is_none() || *screen.get() == Screen::Menu || *said == Some(*screen.get()) {
        return;
    }
    if screen.is_changed() {
        frames.clear();
    }
    frames.push(time.delta_secs() * 1000.0);
    // The first seconds load models.
    if frames.iter().sum::<f32>() < 25_000.0 {
        return;
    }
    *said = Some(*screen.get());
    print!("{:?}: ", screen.get());
    let from = frames.len() / 3;
    let late = &mut frames[from..];
    late.sort_by(f32::total_cmp);
    let at = |share: f32| late[((late.len() - 1) as f32 * share) as usize];
    for (name, sum, n) in laps.iter().flat_map(|l| &l.sums) {
        print!("{name} {:.2}  ", sum / *n as f32);
    }
    println!();
    let c = &mine.checks;
    let n = c.answers.max(1) as f32;
    println!(
        "frame ms: half {:.1}, 99% {:.1}, worst {:.1}; inputs unanswered {:.1}; \
         correction mean {:.3} m, worst {:.2} m; shots {} shown, {} confirmed",
        at(0.5),
        at(0.99),
        at(1.0),
        c.waiting as f32 / n,
        c.slipped / n,
        c.worst,
        c.shots,
        c.confirmed,
    );
}
