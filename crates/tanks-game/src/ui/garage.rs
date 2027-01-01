//! The garage, where the game begins and where every battle ends: which tank is
//! looked at, which is picked, and which of them may play. Its parts draw that.

pub mod accounts;
pub mod battles;
pub mod detail;
pub mod frame;
pub mod list;
pub mod loadout;
pub mod medals;
pub mod offer;
pub mod paint;
pub mod play;
mod ratings;
mod studio;
mod tree;
pub mod views;

use std::{collections::BTreeMap, sync::Arc};

use bevy::prelude::*;
use tanks_core::{Class, Look, Rules, Tank};
use tanks_net::{ClientMsg, LobbyState};

pub use ratings::Ratings;
pub use studio::Pad;

use super::{saved::Saved, theme::roman};
use crate::{
    Screen,
    account::{Account, number},
    args::Args,
    session::{Battlefield, Session},
    setups::Setups,
};

pub fn plugin(app: &mut App) {
    let tanks = app
        .world()
        .resource::<Session>()
        .files
        .as_ref()
        .map(|f| f.tanks.clone());
    app.init_resource::<Garage>()
        .insert_resource(Ratings::start(tanks.unwrap_or_default()))
        .add_systems(Startup, begin)
        .add_systems(OnEnter(Screen::Lobby), |mut g: ResMut<Garage>| {
            g.settled = false
        })
        .add_systems(OnExit(Screen::Battle), come_home)
        .add_systems(
            Update,
            (lock, settle.run_if(in_state(Screen::Lobby))).chain(),
        )
        .add_plugins((
            studio::plugin,
            list::plugin,
            tree::plugin,
            frame::plugin,
            paint::plugin,
            play::plugin,
        ));
}

/// Makes the parts of a page anew; what fills them in comes after it.
#[derive(SystemSet, Clone, Copy, Debug, PartialEq, Eq, Hash)]
struct Made;

/// What the garage shows.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Page {
    /// The tank on show, and all others under it.
    #[default]
    Tank,
    Upgrades,
    Paint,
    Tree,
    Medals,
    Battles,
    /// Bots, hosting and joining, or the match one has joined.
    Play,
    Account,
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

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Filter {
    /// None chosen means all.
    pub tiers: Vec<u8>,
    pub classes: Vec<Class>,
    /// Only the special tanks.
    pub special: bool,
    /// Only those that the account can play.
    pub owned: bool,
    pub favourites: bool,
    /// Only what may play in the next match.
    pub fitting: bool,
}

impl Default for Filter {
    fn default() -> Self {
        Self {
            tiers: Vec::new(),
            classes: Vec::new(),
            special: false,
            owned: true,
            favourites: false,
            fitting: false,
        }
    }
}

impl Filter {
    /// One that lets every tank through.
    pub fn all() -> Self {
        Self {
            owned: false,
            ..default()
        }
    }
}

/// A battle against bots that is about to start or being played.
#[derive(Clone, Debug, PartialEq)]
pub struct Quick {
    pub tank: String,
    /// A test battle in a tank that the account lacks.
    pub trial: bool,
}

/// Which of the last battles is looked at, and what of it.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Review {
    /// The newest is 0.
    pub battle: usize,
    /// The shots, instead of the summary.
    pub shots: bool,
    /// Those of others at the player, instead of the player's own.
    pub theirs: bool,
    /// The one shown, by its place among all in the report.
    pub shot: Option<usize>,
}

/// Why the account cannot play a tank.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Lock {
    /// No tank that leads to it is researched.
    Research,
    /// It can be bought at once.
    Sale,
    /// Silver that is missing.
    Silver(u32),
    /// A special one, and too few tokens; so many are needed.
    Tokens(u32),
}

impl Lock {
    pub fn words(self) -> String {
        match self {
            Self::Research => "Locked".into(),
            Self::Sale => "You can buy it".into(),
            Self::Silver(n) => format!("{} short", number(n)),
            Self::Tokens(1) => "Needs a token".into(),
            Self::Tokens(n) => format!("Needs {n} tokens"),
        }
    }

    fn of(tank: &str, account: &Account) -> Option<Self> {
        if account.plays(tank) {
            return None;
        }
        if let Some(fare) = account.fare(tank) {
            return Some(Self::Tokens(fare));
        }
        let price = account.price(tank).unwrap_or(0);
        Some(match price.checked_sub(account.silver()) {
            _ if !account.before(tank).is_empty() => Self::Research,
            Some(short @ 1..) => Self::Silver(short),
            _ => Self::Sale,
        })
    }
}

#[derive(Resource, Default)]
pub struct Garage {
    pub page: Page,
    /// The rules of a battle alone against bots. Its tier is that of the tank.
    pub solo: Rules,
    pub viewed: Option<String>,
    pub filter: Filter,
    pub sort: Sort,
    pub exact: bool,
    pub more_rules: bool,
    /// The nation the tech tree shows, by its place among all.
    pub nation: usize,
    /// Which of a look's colours is being changed.
    pub slot: usize,
    /// A look to put on other tanks, and whose it is.
    pub copied: Option<(String, Option<Look>)>,
    /// How many looks have been pasted, as that fills the number anew.
    pub pasted: u32,
    /// Goes to the next or the last tank of the list.
    pub step: i32,
    /// The tanks that the account cannot play.
    pub locked: BTreeMap<String, Lock>,
    /// Whether a tank has been looked for since the last connection.
    pub settled: bool,
    pub quick: Option<Quick>,
    pub review: Review,
}

/// Why a special tank stays out, short enough for its card.
pub const SPECIAL_OFF: &str = "Specials are off";

impl Garage {
    pub fn lock(&self, tank: &Tank) -> Option<Lock> {
        self.locked.get(&tank.shape.id).copied()
    }

    /// Why a tank cannot play in the next match, in a few words.
    pub fn misfit(&self, tank: &Tank, lobby: &LobbyState) -> Option<String> {
        if let Some(why) = self.lock(tank) {
            return Some(why.words());
        }
        let tiers = lobby.rules.tiers(lobby.tier);
        let why = match tank.shape.tier {
            _ if tank.special && !lobby.rules.special => SPECIAL_OFF,
            t if t < *tiers.start() => "Tier too low",
            t if t > *tiers.end() => "Tier too high",
            _ => return None,
        };
        Some(why.into())
    }

    /// Whether a battle against bots can start from here: others are not left
    /// waiting for one.
    pub fn free(&self, session: &Session) -> bool {
        session.lobby.is_none() && self.quick.is_none()
    }

    /// The lobby whose rules bind: that of a match with others.
    pub fn bound<'a>(&self, session: &'a Session) -> Option<&'a LobbyState> {
        session.lobby.as_ref().filter(|_| self.quick.is_none())
    }

    /// The rules for a battle against bots in a tank.
    pub fn alone(&self, tank: &Tank) -> Rules {
        let (mut rules, tier) = (self.solo.clone(), tank.shape.tier);
        rules.tier = tier;
        rules.tier_min = rules.tier_min.min(tier);
        rules.tier_max = rules.tier_max.max(tier);
        rules.special |= tank.special;
        rules.lobby_time = 0;
        rules.sane()
    }

    /// Shows a tank, and picks it if it may play.
    pub fn choose(&mut self, id: &str, session: &mut Session, saved: &mut Saved) {
        self.viewed = Some(id.to_string());
        let Some(tank) = session.files.as_ref().and_then(|f| f.tank(id)).cloned() else {
            return;
        };
        let out = match self.bound(session) {
            Some(lobby) => self.misfit(&tank, lobby).is_some(),
            None => self.lock(&tank).is_some(),
        };
        if out {
            return;
        }
        if self.bound(session).is_some() {
            session.send(ClientMsg::Pick(id.to_string()));
        }
        saved.tank = id.to_string();
    }
}

/// Whether the page with the paints is open.
fn painting(garage: Res<Garage>) -> bool {
    garage.page == Page::Paint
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

/// The tank of the last time is on show from the first moment.
fn begin(
    args: Res<Args>,
    session: Res<Session>,
    saved: Res<Saved>,
    account: Res<Account>,
    mut garage: ResMut<Garage>,
) {
    garage.solo = Rules {
        special: saved.special,
        sprung: saved.sprung,
        bot_skill: saved.skill,
        ..default()
    };
    let Some(files) = &session.files else { return };
    let known = |id: &&String| files.tank(id).is_some();
    let asked = args.tank.as_ref().filter(known);
    let last = Some(&saved.tank).filter(known).filter(|t| account.plays(t));
    let mut all = files.tanks.iter().map(|t| &t.shape.id);
    let own = all.find(|t| account.owns(t));
    garage.viewed = asked.or(last).or(own).cloned();
}

/// Keeps up with what the account owns and can pay.
fn lock(account: Res<Account>, session: Res<Session>, mut garage: ResMut<Garage>) {
    let Some(files) = &session.files else { return };
    if account.is_changed() || garage.is_changed() {
        let ids = files.tanks.iter().map(|t| &t.shape.id);
        let locked = ids.filter_map(|id| Some((id.clone(), Lock::of(id, &account)?)));
        let locked = locked.collect();
        if garage.locked != locked {
            garage.locked = locked;
        }
    }
}

/// Once connected: starts a battle against bots at once; for a match with others it
/// finds a tank: the last one, else one of the highest tier that fits, a medium one
/// if there is any.
#[allow(clippy::too_many_arguments)]
fn settle(
    args: Res<Args>,
    account: Res<Account>,
    setups: Res<Setups>,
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
    if let Some(quick) = &garage.quick {
        let setup = account.allowed(&quick.tank, setups.of(&quick.tank));
        session.pick(&quick.tank, setup);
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
            // Tokens are only spent on purpose.
            let own = files.tanks.iter().filter(|t| account.owns(&t.shape.id));
            own.filter(fits).max_by_key(rank)
        });
    let id = tank.map(|t| t.shape.id.clone());
    garage.settled = true;
    if let Some(id) = id {
        garage.choose(&id, &mut session, &mut saved);
    }
}

/// After a battle its summary comes up. One against bots leaves its server behind.
fn come_home(
    field: Option<Res<Battlefield>>,
    mut session: ResMut<Session>,
    mut garage: ResMut<Garage>,
) {
    if let Some(quick) = garage.quick.take() {
        session.leave();
        garage.viewed = Some(quick.tank);
    }
    let told = field.is_some_and(|f| f.over.is_some() && f.you.is_some() && f.report.is_some());
    garage.page = if told { Page::Battles } else { Page::Tank };
    garage.review = default();
}
