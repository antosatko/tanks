//! Finds and reads the asset files.

use std::{
    fmt, fs,
    path::{Path, PathBuf},
    sync::Arc,
};

use serde::de::DeserializeOwned;

use crate::{
    map::MapDef,
    tank::Tank,
    tree::Tree,
    upgrades::{self, Upgrade},
};

#[derive(Debug)]
pub struct LoadError {
    pub path: PathBuf,
    pub why: String,
}

impl fmt::Display for LoadError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}: {}", self.path.display(), self.why)
    }
}

impl std::error::Error for LoadError {}

/// The game's data. Tanks are all kept in memory; maps are read when played.
#[derive(Clone, Debug)]
pub struct Assets {
    root: PathBuf,
    /// Sorted by tier, then name.
    pub tanks: Vec<Arc<Tank>>,
    pub maps: Vec<String>,
    pub upgrades: Vec<Upgrade>,
}

impl Assets {
    /// The `assets` folder: `TANKS_ASSETS`, or beside the program, or in the
    /// folder it was started from.
    pub fn folder() -> PathBuf {
        if let Some(set) = std::env::var_os("TANKS_ASSETS") {
            return set.into();
        }
        let beside = std::env::current_exe()
            .ok()
            .and_then(|exe| Some(exe.parent()?.join("assets")));
        beside
            .filter(|p| p.is_dir())
            .unwrap_or_else(|| "assets".into())
    }

    pub fn load(root: impl Into<PathBuf>) -> Result<Self, LoadError> {
        let root = root.into();
        let ids: Vec<String> = json(&root.join("tanks/index.json"))?;
        let odd = Self::specials(&root)?;
        let mut tanks = Vec::new();
        for id in ids {
            let shape = json(&root.join(format!("tanks/{id}.json")))?;
            let path = root.join(format!("tanks/{id}.stats.json"));
            let tank = Tank::new(shape, json(&path)?, odd.contains(&id));
            check(&tank).map_err(|why| LoadError { path, why })?;
            tanks.push(Arc::new(tank));
        }
        tanks.sort_by(|a, b| (a.shape.tier, &a.shape.name).cmp(&(b.shape.tier, &b.shape.name)));
        let maps = json(&root.join("maps/index.json"))?;
        let upgrades = Self::read_upgrades(&root)?;
        Ok(Self {
            root,
            tanks,
            maps,
            upgrades,
        })
    }

    /// Without the file there are none.
    fn read_upgrades(root: &Path) -> Result<Vec<Upgrade>, LoadError> {
        let path = root.join("upgrades.json");
        if !path.is_file() {
            return Ok(Vec::new());
        }
        let all: Vec<Upgrade> = json(&path)?;
        match all.iter().try_for_each(Upgrade::check) {
            Ok(()) => Ok(all),
            Err(why) => Err(LoadError { path, why }),
        }
    }

    /// A tank with those of the upgrades that it can carry together. The server
    /// and every player's game get the same tank from the same ids.
    pub fn equip(&self, tank: &Arc<Tank>, ids: &[String]) -> Arc<Tank> {
        let chosen = upgrades::choose(&self.upgrades, tank, ids);
        let chosen: Vec<Upgrade> = chosen.into_iter().cloned().collect();
        upgrades::apply(tank, &chosen)
    }

    /// The ids of the special tanks; without the file there are none.
    pub fn specials(root: &Path) -> Result<Vec<String>, LoadError> {
        let path = root.join("tanks/special.json");
        if path.is_file() {
            json(&path)
        } else {
            Ok(Vec::new())
        }
    }

    /// The tech tree; without its file all tanks stand apart.
    pub fn tree(&self) -> Result<Tree, LoadError> {
        let path = self.root.join("tanks/tree.json");
        if path.is_file() {
            json(&path)
        } else {
            Ok(Tree::default())
        }
    }

    pub fn tank(&self, id: &str) -> Option<&Arc<Tank>> {
        self.tanks.iter().find(|t| t.shape.id == id)
    }

    pub fn map(&self, id: &str) -> Result<MapDef, LoadError> {
        let folder = self.root.join("maps");
        let path = folder.join(format!("{id}.json"));
        let mut map: MapDef = json(&path)?;
        let bytes = read(&folder.join(format!("{id}.height")))?;
        let mut heights = Vec::with_capacity(bytes.len() / 4);
        heights.extend(
            bytes
                .chunks_exact(4)
                .map(|b| f32::from_le_bytes([b[0], b[1], b[2], b[3]])),
        );
        map.heights = heights;
        map.kinds = read(&folder.join(&map.ground.file))?;
        let cells = map.size * map.size;
        let fail = |why: &str| {
            Err(LoadError {
                path: path.clone(),
                why: why.into(),
            })
        };
        if map.size < 2 || map.heights.len() != cells || map.kinds.len() != cells {
            return fail("the height or ground file does not match the size");
        }
        if map
            .kinds
            .iter()
            .any(|k| *k as usize >= map.ground.kinds.len())
        {
            return fail("the ground file names a kind that is not listed");
        }
        if map.teams.len() != 2 || map.teams.iter().any(|t| t.spawns.is_empty()) {
            return fail("a map needs two teams with spawns");
        }
        Ok(map)
    }
}

fn check(tank: &Tank) -> Result<(), String> {
    if tank.shape.guns.is_empty() || tank.shape.guns.len() != tank.stats.guns.len() {
        return Err("the stats' guns do not match the shape's".into());
    }
    if tank.stats.guns.iter().any(|g| g.shells.is_empty()) {
        return Err("a gun has no shells".into());
    }
    let turrets = tank.shape.turrets.len() as i32;
    // Parents come first, so that placing them needs one pass.
    let parents = tank
        .shape
        .turrets
        .iter()
        .enumerate()
        .all(|(i, t)| t.parent < i as i32);
    if !parents || tank.shape.guns.iter().any(|g| g.turret >= turrets) {
        return Err("a gun or turret stands on one that does not exist or comes later".into());
    }
    Ok(())
}

fn read(path: &Path) -> Result<Vec<u8>, LoadError> {
    fs::read(path).map_err(|e| LoadError {
        path: path.into(),
        why: e.to_string(),
    })
}

fn json<T: DeserializeOwned>(path: &Path) -> Result<T, LoadError> {
    serde_json::from_slice(&read(path)?).map_err(|e| LoadError {
        path: path.into(),
        why: e.to_string(),
    })
}
