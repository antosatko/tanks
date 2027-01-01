//! The garage: which tank is looked at, which is picked, and which of them
//! may play in the next match. Its parts draw that.

pub mod detail;
pub mod list;
pub mod mine;
pub mod offer;
mod ratings;
mod studio;
mod tree;

use std::{collections::BTreeMap, sync::Arc};

use bevy::prelude::*;
use tanks_core::{Class, Look, Rules, Tank};
use tanks_net::{ClientMsg, LobbyState};

pub use ratings::Ratings;
pub use studio::Pad;

use super::{lobby::roman, saved::Saved};
use crate::{Screen, account::Account, args::Args, session::Session};

pub fn plugin(app: &mut App) {
    let tanks = app
        .world()
        .resource::<Session>()
        .files
        .as_ref()
        .map(|f| f.tanks.clone());
    app.init_resource::<Garage>()
        .insert_resource(Ratings::start(tanks.unwrap_or_default()))
        .add_systems(OnEnter(Screen::Lobby), |mut g: ResMut<Garage>| {
            g.settled = false
        })
        .add_systems(
            Update,
            (lock, settle.run_if(in_state(Screen::Lobby))).chain(),
        )
        .add_plugins((studio::plugin, list::plugin, tree::plugin, mine::plugin));
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Sort {
    #[default]
    Tier,
    Name,
    Health,
    Damage,
    Speed,
}

impl Sort {
    pub fn next(self) -> Self {
        match self {
            Self::Tier => Self::Name,
            Self::Name => Self::Health,
            Self::Health => Self::Damage,
            Self::Damage => Self::Speed,
            Self::Speed => Self::Tier,
        }
    }
}

/// What the right side of the lobby shows.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Tab {
    #[default]
    Tank,
    Players,
    Rules,
}

#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct Filter {
    /// None chosen means all.
    pub tiers: Vec<u8>,
    pub classes: Vec<Class>,
    /// Only the special tanks.
    pub special: bool,
    /// Only those that the account owns.
    pub owned: bool,
    pub favourites: bool,
    /// Only what may play in the next match.
    pub fitting: bool,
}

/// A test battle in a tank that the account lacks.
#[derive(Clone, Debug, PartialEq)]
pub struct Trial {
    pub tank: String,
    /// The rules of the lobby it was started from, to go back to.
    pub back: Option<Rules>,
}

#[derive(Resource, Default)]
pub struct Garage {
    /// Alone against bots: the match follows the tank, not the other way round.
    pub solo: bool,
    pub viewed: Option<String>,
    pub filter: Filter,
    pub sort: Sort,
    pub tab: Tab,
    pub exact: bool,
    pub more_rules: bool,
    /// Whether the tech tree lies over the lobby.
    pub tree: bool,
    /// The nation the tech tree shows, by its place among all.
    pub nation: usize,
    /// The open page of the player's own garage, which lies over menu and lobby.
    pub mine: Option<mine::Page>,
    /// Which of a look's colours is being changed.
    pub slot: usize,
    /// A look to put on other tanks, and whose it is.
    pub copied: Option<(String, Option<Look>)>,
    /// How many looks have been pasted, as that fills the number anew.
    pub pasted: u32,
    /// Goes to the next or the last tank of the list.
    pub step: i32,
    /// The tanks that the account lacks, and whether each can be unlocked at once.
    pub locked: BTreeMap<String, bool>,
    /// Whether a tank has been looked for since the lobby came up.
    pub settled: bool,
    /// The test battle that is being played or about to start.
    pub trial: Option<Trial>,
    /// The tank to show when the lobby comes up again.
    pub tried: Option<String>,
}

/// Why a special tank stays out, short enough for its card.
pub const SPECIAL_OFF: &str = "Specials are off";

/// Why a tank that the account lacks stays out.
pub const LOCKED: &str = "Locked";
pub const UNLOCKS: &str = "Can be unlocked";

impl Garage {
    /// Whether the account lacks a tank, in a few words.
    pub fn lock(&self, tank: &Tank) -> Option<&'static str> {
        let affords = self.locked.get(&tank.shape.id)?;
        Some(if *affords { UNLOCKS } else { LOCKED })
    }

    /// Why a tank cannot play in the next match, in a few words.
    pub fn misfit(&self, tank: &Tank, lobby: &LobbyState) -> Option<&'static str> {
        if let Some(why) = self.lock(tank) {
            return Some(why);
        }
        let tiers = lobby.rules.tiers(lobby.tier);
        match tank.shape.tier {
            _ if tank.special && !lobby.rules.special => Some(SPECIAL_OFF),
            _ if self.solo => None,
            t if t < *tiers.start() => Some("Tier too low"),
            t if t > *tiers.end() => Some("Tier too high"),
            _ => None,
        }
    }

    /// Whether a test battle can start from here: others are not left waiting for one.
    pub fn tries(&self, session: &Session) -> bool {
        session.lobby.is_none() || self.solo
    }

    /// The lobby whose rules bind; in the player's own garage none do.
    pub fn bound<'a>(&self, session: &'a Session) -> Option<&'a LobbyState> {
        session.lobby.as_ref().filter(|_| self.mine.is_none())
    }

    /// Shows a tank, and picks it if it may play.
    pub fn choose(&mut self, id: &str, session: &mut Session, saved: &mut Saved) {
        self.viewed = Some(id.to_string());
        let Some(tank) = session.files.as_ref().and_then(|f| f.tank(id)).cloned() else {
            return;
        };
        let Some(lobby) = &session.lobby else {
            if self.lock(&tank).is_none() {
                saved.tank = id.to_string();
            }
            return;
        };
        if self.misfit(&tank, lobby).is_some() {
            return;
        }
        let tier = tank.shape.tier;
        if self.solo && lobby.rules.tier != tier {
            let mut rules = lobby.rules.clone();
            rules.tier = tier;
            rules.tier_min = rules.tier_min.min(tier);
            rules.tier_max = rules.tier_max.max(tier);
            session.send(ClientMsg::SetRules(rules.sane()));
        }
        session.send(ClientMsg::Pick(id.to_string()));
        saved.tank = id.to_string();
    }
}

pub fn picked(session: &Session) -> Option<&str> {
    let lobby = session.lobby.as_ref()?;
    lobby
        .players
        .iter()
        .find(|p| p.name == session.name)?
        .tank
        .as_deref()
}

/// The tiers of the next match, in words.
pub fn tiers(lobby: &LobbyState) -> String {
    let t = lobby.rules.tiers(lobby.tier);
    if t.start() == t.end() {
        return format!("tier {}", roman(*t.start()));
    }
    format!("tiers {} to {}", roman(*t.start()), roman(*t.end()))
}

/// Keeps up with what the account owns and can pay.
fn lock(account: Res<Account>, session: Res<Session>, mut garage: ResMut<Garage>) {
    let Some(files) = &session.files else { return };
    if account.is_changed() || garage.is_changed() {
        let ids = files.tanks.iter().map(|t| &t.shape.id);
        let locked = ids
            .filter(|id| !account.owns(id))
            .map(|id| (id.clone(), account.affords(id)));
        let locked = locked.collect();
        if garage.locked != locked {
            garage.locked = locked;
        }
    }
}

/// Finds a tank to start with: the last one, else one of the highest tier that fits,
/// a medium one if there is any.
fn settle(
    args: Res<Args>,
    mut session: ResMut<Session>,
    mut garage: ResMut<Garage>,
    mut saved: ResMut<Saved>,
) {
    if garage.settled {
        return;
    }
    let (Some(files), Some(lobby)) = (&session.files, &session.lobby) else {
        return;
    };
    if let Some(trial) = &garage.trial {
        let pick = ClientMsg::Pick(trial.tank.clone());
        session.send(pick);
        session.send(ClientMsg::StartNow);
        garage.settled = true;
        return;
    }
    let fits = |t: &&Arc<Tank>| garage.misfit(t, lobby).is_none();
    let known = |id: &str| files.tank(id).filter(fits);
    let tank = (args.tank.as_deref().and_then(known))
        .or_else(|| picked(&session).and_then(known))
        .or_else(|| known(&saved.tank))
        .or_else(|| {
            let rank = |t: &&Arc<Tank>| (t.shape.tier, t.stats.class == Class::Medium);
            files.tanks.iter().filter(fits).max_by_key(rank)
        });
    let id = tank.map(|t| t.shape.id.clone());
    garage.settled = true;
    if let Some(id) = id {
        garage.choose(&id, &mut session, &mut saved);
    }
    if let Some(tried) = garage.tried.take() {
        garage.viewed = Some(tried);
    }
}
