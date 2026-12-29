//! The garage: which tank is looked at, which is picked, and which of them
//! may play in the next match. Its parts draw that.

mod coat;
pub mod detail;
pub mod list;
pub mod mine;
mod paints;
mod ratings;
mod studio;
mod tree;

use std::sync::Arc;

use bevy::prelude::*;
use tanks_core::{Class, Look, Tank};
use tanks_net::{ClientMsg, LobbyState};

pub use ratings::Ratings;
pub use studio::Pad;

use super::{lobby::roman, saved::Saved};
use crate::{Screen, args::Args, session::Session};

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
        .add_systems(Update, settle.run_if(in_state(Screen::Lobby)))
        .add_plugins((
            studio::plugin,
            coat::plugin,
            list::plugin,
            tree::plugin,
            mine::plugin,
        ));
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
    pub favourites: bool,
    /// Only what may play in the next match.
    pub fitting: bool,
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
    /// Whether a tank has been looked for since the lobby came up.
    pub settled: bool,
}

/// Why a special tank stays out, short enough for its card.
pub const SPECIAL_OFF: &str = "Specials are off";

impl Garage {
    /// Why a tank cannot play in the next match, in a few words.
    pub fn misfit(&self, tank: &Tank, lobby: &LobbyState) -> Option<&'static str> {
        let tiers = lobby.rules.tiers(lobby.tier);
        match tank.shape.tier {
            _ if tank.special && !lobby.rules.special => Some(SPECIAL_OFF),
            _ if self.solo => None,
            t if t < *tiers.start() => Some("Tier too low"),
            t if t > *tiers.end() => Some("Tier too high"),
            _ => None,
        }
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
            saved.tank = id.to_string();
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

/// Finds a tank to start with: the last one, else a medium one that fits.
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
    let fits = |t: &&Arc<Tank>| garage.misfit(t, lobby).is_none();
    let middle = if garage.solo { 4 } else { 1 };
    let known = |id: &str| files.tank(id).filter(fits);
    let tank = (args.tank.as_deref().and_then(known))
        .or_else(|| picked(&session).and_then(known))
        .or_else(|| known(&saved.tank))
        .or_else(|| {
            let mut own = files
                .tanks
                .iter()
                .filter(fits)
                .filter(|t| t.shape.tier >= middle);
            own.clone()
                .find(|t| t.stats.class == Class::Medium)
                .or_else(|| own.next())
        });
    let id = tank.map(|t| t.shape.id.clone());
    garage.settled = true;
    if let Some(id) = id {
        garage.choose(&id, &mut session, &mut saved);
    }
}
