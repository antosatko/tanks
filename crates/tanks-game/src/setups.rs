//! What the player has made of their tanks, kept on this computer: a look and
//! upgrades for each, and which are favourites.

use std::{
    collections::BTreeMap,
    fs,
    io::{self, Write},
    path::{Path, PathBuf},
};

use bevy::prelude::*;
use serde_json::{Map, Value, json};
use tanks_core::Setup;

use crate::{args::Args, preferences};

/// Seconds without a change before it is written, as a slider changes every frame.
const REST: f32 = 0.5;

pub fn plugin(app: &mut App) {
    // Tests neither depend on what the player has made nor change it.
    let test = app.world().resource::<Args>().shots.is_some();
    let file = preferences::folder().map(|f| f.join("setups.json"));
    let (setups, store) = match file.filter(|_| !test) {
        Some(file) => Setups::open(file),
        None => default(),
    };
    app.insert_resource(setups)
        .insert_resource(store)
        .add_systems(Last, write);
}

#[derive(Resource, Clone, Debug, Default, PartialEq)]
pub struct Setups {
    /// By the tank's id. Those of tanks this game does not know are kept, too.
    tanks: BTreeMap<String, Setup>,
    favourites: Vec<String>,
}

/// The file, if changes may be written.
#[derive(Resource, Default)]
struct Store {
    file: Option<PathBuf>,
    /// Seconds since the last change that is not yet written.
    waiting: Option<f32>,
}

impl Setups {
    pub fn of(&self, tank: &str) -> Setup {
        self.tanks.get(tank).cloned().unwrap_or_default()
    }

    pub fn set(&mut self, tank: &str, setup: Setup) {
        let setup = setup.clean();
        if setup == Setup::default() {
            self.tanks.remove(tank);
        } else {
            self.tanks.insert(tank.into(), setup);
        }
    }

    pub fn change(&mut self, tank: &str, change: impl FnOnce(&mut Setup)) {
        let mut setup = self.of(tank);
        change(&mut setup);
        self.set(tank, setup);
    }

    pub fn favourite(&self, tank: &str) -> bool {
        self.favourites.iter().any(|t| t == tank)
    }

    pub fn toggle_favourite(&mut self, tank: &str) {
        if self.favourite(tank) {
            self.favourites.retain(|t| t != tank);
        } else {
            self.favourites.push(tank.into());
        }
    }

    fn text(&self) -> String {
        let all = json!({ "tanks": self.tanks, "favourites": self.favourites });
        format!("{all:#}\n")
    }

    /// What can be read, and whether that was all.
    fn read(text: &str) -> (Self, bool) {
        let mut setups = Self::default();
        let Ok(mut all) = serde_json::from_str::<Map<String, Value>>(text) else {
            return (setups, false);
        };
        let mut whole = true;
        match all.remove("tanks") {
            Some(Value::Object(tanks)) => {
                for (id, setup) in tanks {
                    match serde_json::from_value::<Setup>(setup) {
                        Ok(setup) => setups.set(&id, setup),
                        Err(_) => whole = false,
                    }
                }
            }
            None => {}
            Some(_) => whole = false,
        }
        match all.remove("favourites").map(serde_json::from_value) {
            Some(Ok(favourites)) => setups.favourites = favourites,
            None => {}
            Some(Err(_)) => whole = false,
        }
        (setups, whole)
    }

    /// A damaged file is set aside. If that fails, nothing will be written, so
    /// that what is in it is not lost.
    fn open(file: PathBuf) -> (Self, Store) {
        let mut store = Store::default();
        let setups = match fs::read(&file) {
            Ok(bytes) => {
                let (setups, mut whole) = Self::read(&String::from_utf8_lossy(&bytes));
                whole &= std::str::from_utf8(&bytes).is_ok();
                if whole {
                    store.file = Some(file);
                } else {
                    match set_aside(&file) {
                        Ok(to) => {
                            warn!("{} is damaged; kept as {}", file.display(), to.display());
                            // What could be read of it is written anew.
                            store = Store {
                                file: Some(file),
                                waiting: Some(REST),
                            };
                        }
                        Err(e) => warn!("{} is damaged and in the way: {e}", file.display()),
                    }
                }
                setups
            }
            Err(e) if e.kind() == io::ErrorKind::NotFound => {
                store.file = Some(file);
                Self::default()
            }
            Err(e) => {
                warn!("{} cannot be read: {e}", file.display());
                Self::default()
            }
        };
        (setups, store)
    }
}

/// Renames a file to a name that is free.
pub fn set_aside(file: &Path) -> io::Result<PathBuf> {
    let mut n = 1;
    loop {
        let to = file.with_extension(format!("damaged-{n}.json"));
        if !to.try_exists()? {
            fs::rename(file, &to)?;
            return Ok(to);
        }
        n += 1;
    }
}

/// Whole or not at all: a crash on the way leaves the old file.
pub fn save(file: &Path, text: &str) -> io::Result<()> {
    if let Some(folder) = file.parent() {
        fs::create_dir_all(folder)?;
    }
    let new = file.with_extension("json.new");
    let mut out = fs::File::create(&new)?;
    out.write_all(text.as_bytes())?;
    out.sync_all()?;
    drop(out);
    fs::rename(new, file)
}

fn write(
    time: Res<Time<Real>>,
    setups: Res<Setups>,
    mut store: ResMut<Store>,
    mut exit: MessageReader<AppExit>,
) {
    let leaving = exit.read().count() > 0;
    if setups.is_changed() && !setups.is_added() {
        store.waiting = Some(0.0);
    } else if let Some(waiting) = &mut store.waiting {
        *waiting += time.delta_secs();
    }
    if !store.waiting.is_some_and(|w| leaving || w >= REST) {
        return;
    }
    store.waiting = None;
    let Some(file) = &store.file else { return };
    if let Err(e) = save(file, &setups.text()) {
        warn!("{} cannot be written: {e}", file.display());
        // Another program may hold the file for a moment.
        store.waiting = Some(-5.0);
    }
}

#[cfg(test)]
mod tests {
    use tanks_core::{Look, Pattern};

    use super::*;

    /// An empty folder of its own for each test.
    fn folder(name: &str) -> PathBuf {
        let folder = std::env::temp_dir().join(format!("tanks-{name}-{}", std::process::id()));
        let _ = fs::remove_dir_all(&folder);
        folder
    }

    fn some() -> Setups {
        let mut setups = Setups::default();
        setups.change("t7-skoda-t-40", |s| {
            s.look = Some(Look {
                colors: vec![[1, 2, 3], [4, 5, 6]],
                pattern: Pattern::Splinter,
                number: "Č12".into(),
                ..default()
            });
            s.upgrades = vec!["rammer".into()];
        });
        setups.toggle_favourite("t2-ltl");
        setups
    }

    #[test]
    fn what_is_saved_is_there_after_a_restart() {
        let folder = folder("restart");
        let file = folder.join("deeper").join("setups.json");
        assert_eq!(Setups::open(file.clone()).0, Setups::default());
        save(&file, &some().text()).unwrap();
        // Over an older one, too.
        save(&file, &some().text()).unwrap();
        let (again, store) = Setups::open(file.clone());
        assert_eq!(again, some());
        assert_eq!((store.file, store.waiting), (Some(file.clone()), None));
        assert_eq!(fs::read_dir(file.parent().unwrap()).unwrap().count(), 1);
        fs::remove_dir_all(folder).unwrap();
    }

    #[test]
    fn a_damaged_file_is_set_aside() {
        let folder = folder("damaged");
        fs::create_dir_all(&folder).unwrap();
        let file = folder.join("setups.json");
        for n in 1..=2 {
            fs::write(&file, "{ \"tanks\": {").unwrap();
            let (setups, store) = Setups::open(file.clone());
            assert_eq!(setups, Setups::default());
            assert!(store.file.is_some() && !file.exists());
            let kept = fs::read_to_string(folder.join(format!("setups.damaged-{n}.json")));
            assert_eq!(kept.unwrap(), "{ \"tanks\": {");
        }
        fs::remove_dir_all(folder).unwrap();
    }

    #[test]
    fn one_bad_tank_does_not_cost_the_others() {
        let text = r#"{ "tanks": { "a": { "look": 5 }, "b": { "upgrades": ["x", "x"] } } }"#;
        let (setups, whole) = Setups::read(text);
        assert!(!whole);
        assert_eq!(setups.of("a"), Setup::default());
        assert_eq!(setups.of("b").upgrades, ["x"]);
    }

    #[test]
    fn a_file_that_cannot_be_read_is_left_alone() {
        let folder = folder("held");
        let file = folder.join("setups.json");
        // A folder in its place cannot be read as a file.
        fs::create_dir_all(&file).unwrap();
        assert!(Setups::open(file).1.file.is_none());
        fs::remove_dir_all(folder).unwrap();
    }

    #[test]
    fn a_change_is_written_after_a_rest() {
        let folder = folder("rest");
        let file = folder.join("setups.json");
        let (setups, store) = Setups::open(file.clone());
        let mut app = App::new();
        app.add_message::<AppExit>()
            .init_resource::<Time<Real>>()
            .insert_resource(setups)
            .insert_resource(store)
            .add_systems(Last, write);
        app.update();
        app.world_mut()
            .resource_mut::<Setups>()
            .toggle_favourite("a");
        app.update();
        assert!(!file.exists());
        // Leaving does not wait.
        app.world_mut().write_message(AppExit::Success);
        app.update();
        assert!(Setups::open(file).0.favourite("a"));
        fs::remove_dir_all(folder).unwrap();
    }
}
