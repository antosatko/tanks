//! The interface: the menu, the lobby with its garage, the HUD and the help.

mod ammo;
mod feed;
mod garage;
mod help;
mod hud;
mod lobby;
mod markers;
mod marks;
mod menu;
mod minimap;
mod press;
mod report;
mod result;
mod rules;
mod saved;
mod settings;
mod sight;
mod status;
mod strikes;
mod theme;
mod tips;

#[cfg(test)]
pub use markers::Name as MarkerName;

use bevy::{prelude::*, text::EditableText, ui_widgets::Activate};
use tanks_core::{BotSkill, Class, Rules};
use tanks_net::{ClientMsg, ServerConfig};

use self::{
    garage::{Garage, Tab, Trial, mine},
    help::Help,
    saved::Saved,
};
use crate::{
    Screen, account::Account, args::Args, controls::Paused, session::Session, setups::Setups,
};

pub fn plugin(app: &mut App) {
    app.init_resource::<Typed>()
        .add_observer(act)
        .add_systems(Update, listen)
        .add_systems(OnExit(Screen::Battle), end_trial)
        .add_plugins((
            saved::plugin,
            theme::plugin,
            tips::plugin,
            garage::plugin,
            settings::plugin,
            menu::plugin,
            lobby::plugin,
            help::plugin,
            press::plugin,
        ))
        .add_plugins((
            hud::plugin,
            ammo::plugin,
            sight::plugin,
            feed::plugin,
            marks::plugin,
            status::plugin,
            result::plugin,
            report::plugin,
            markers::plugin,
            minimap::plugin,
        ));
}

/// What a button does.
#[derive(Component, Clone, Debug, PartialEq)]
enum Act {
    /// Alone against bots.
    Play,
    Host,
    Join,
    Quit,
    Leave,
    Ready(bool),
    StartNow,
    EndMatch,
    /// Shows a tank, and picks it if the next match takes it.
    View(String),
    ByTier(u8),
    ByClass(Class),
    OnlySpecial,
    OnlyOwned,
    OnlyFavourites,
    OnlyFitting,
    ShowAll,
    Sort,
    Exact,
    Show(Tab),
    BecomeAdmin,
    Say,
    /// Moves a rule one step down or up.
    Change(rules::Rule, i32),
    MoreRules,
    /// Opens or closes the tech tree.
    Tree(bool),
    /// Shows a nation in the tech tree, by its place among all.
    Nation(usize),
    /// Pays for a tank.
    Unlock(String),
    /// A test battle in a tank that the account lacks.
    Try(String),
    /// Goes on with another account on this computer.
    Account(String),
    NewAccount,
    /// Opens a page of the player's own garage, or closes it.
    Mine(Option<mine::Page>),
    /// Marks the tank on show as a favourite, or no longer.
    Favourite,
    /// The next or the last tank of the list.
    Step(i32),
    Paint(mine::paint::Change),
    /// Takes an upgrade along, or leaves it.
    Upgrade(String),
    MatchTier(u8),
    Skill(BotSkill),
    /// Plays this map only, or all in turn.
    OnlyMap(Option<String>),
    ToggleMap(String),
    Help(bool),
    Settings(bool),
    SettingsTab(settings::Tab),
    Setting(settings::Setting),
    SaveName,
    Resume,
    /// After a battle: the page about the own tank, or that of all.
    Own(bool),
}

/// Which of the texts a field edits.
#[derive(Component, Clone, Copy, Debug, PartialEq, Eq)]
enum Field {
    Name,
    Address,
    Password,
    Admin,
    Chat,
    Search,
    Number,
    /// The name of a new account.
    Account,
}

/// What stands in the text fields, kept while they are off the screen.
#[derive(Resource, Default)]
struct Typed {
    name: String,
    address: String,
    password: String,
    admin: String,
    chat: String,
    search: String,
    number: String,
    account: String,
}

impl Typed {
    fn of(&mut self, field: Field) -> &mut String {
        match field {
            Field::Name => &mut self.name,
            Field::Address => &mut self.address,
            Field::Password => &mut self.password,
            Field::Admin => &mut self.admin,
            Field::Chat => &mut self.chat,
            Field::Search => &mut self.search,
            Field::Number => &mut self.number,
            Field::Account => &mut self.account,
        }
    }
}

fn listen(
    keys: Res<ButtonInput<KeyCode>>,
    focus: Res<bevy::input_focus::InputFocus>,
    mut typed: ResMut<Typed>,
    fields: Query<(&Field, &EditableText), Changed<EditableText>>,
    all: Query<&Field>,
    mut commands: Commands,
) {
    for (field, text) in &fields {
        if text.pending_edits.is_empty() {
            let now = text.value().to_string();
            // The cursor's blinking counts as a change, too.
            if *typed.bypass_change_detection().of(*field) != now {
                *typed.of(*field) = now;
            }
        }
    }
    if keys.just_pressed(KeyCode::Enter)
        && let Some(field) = focus.get().and_then(|f| all.get(f).ok())
    {
        let act = match field {
            Field::Chat => Act::Say,
            Field::Admin => Act::BecomeAdmin,
            Field::Address => Act::Join,
            Field::Account => Act::NewAccount,
            Field::Name | Field::Password | Field::Search | Field::Number => return,
        };
        commands.queue(move |world: &mut World| world.run_system_cached_with(perform, act));
    }
}

fn act(activate: On<Activate>, acts: Query<&Act>, mut commands: Commands) {
    if let Ok(act) = acts.get(activate.entity) {
        let act = act.clone();
        commands.queue(move |world: &mut World| world.run_system_cached_with(perform, act));
    }
}

/// Puts something into a list or takes it out.
fn toggle<T: PartialEq>(list: &mut Vec<T>, what: T) {
    match list.iter().position(|w| *w == what) {
        Some(at) => {
            list.remove(at);
        }
        None => list.push(what),
    }
}

/// Changes the rules of the next match as an admin.
fn amend(session: &mut Session, change: impl FnOnce(&mut Rules)) {
    if let Some(lobby) = &session.lobby {
        let mut rules = lobby.rules.clone();
        change(&mut rules);
        session.send(ClientMsg::SetRules(rules.sane()));
    }
}

/// A port nobody uses, for playing alone: another game may be hosted here.
fn free_port() -> Option<u16> {
    let socket = std::net::UdpSocket::bind("0.0.0.0:0").ok()?;
    socket.local_addr().ok().map(|a| a.port())
}

/// A game for one player, whom nobody else can join.
fn alone(args: &Args, name: &str, rules: Rules) -> ServerConfig {
    let mut config = ServerConfig {
        name: format!("{name}'s game"),
        max_players: 1,
        rules,
        ..default()
    };
    config.port = free_port().unwrap_or(config.port);
    if args.shots.is_some() {
        // Nobody drives in a test.
        config.records.clear();
    }
    config
}

/// After a test battle, back to where it was started, with its tank still on show.
fn end_trial(
    args: Res<Args>,
    account: Res<Account>,
    mut session: ResMut<Session>,
    mut garage: ResMut<Garage>,
) {
    let Some(trial) = garage.trial.take() else {
        return;
    };
    session.leave();
    if let Some(rules) = trial.back {
        garage.tried = Some(trial.tank);
        session.host(alone(&args, &account.name, rules), &account.name);
    } else {
        garage.viewed = Some(trial.tank);
        garage.mine = Some(mine::Page::Tank);
    }
}

#[allow(clippy::too_many_arguments)]
fn perform(
    In(act): In<Act>,
    args: Res<Args>,
    mut session: ResMut<Session>,
    mut garage: ResMut<Garage>,
    mut saved: ResMut<Saved>,
    mut setups: ResMut<Setups>,
    mut typed: ResMut<Typed>,
    mut paused: ResMut<Paused>,
    mut help: ResMut<Help>,
    mut own: ResMut<result::Own>,
    mut settings: ResMut<settings::SettingsMenu>,
    mut account: ResMut<Account>,
    mut fields: Query<(&Field, &mut EditableText)>,
    mut exit: MessageWriter<AppExit>,
) {
    if act == Act::SaveName {
        // What stands in the field is the name the account got.
        account.rename(&typed.name);
        saved.name = account.name.clone();
        let name = account.name.clone();
        for (field, mut text) in &mut fields {
            if *field == Field::Name {
                text.editor_mut().set_text(&name);
                text.pending_edits.clear();
            }
        }
    }
    let mut wipe = |which: Field| {
        for (field, mut text) in &mut fields {
            if *field == which {
                text.clear();
            }
        }
    };
    if matches!(act, Act::Play | Act::Host | Act::Join) {
        saved.address = typed.address.trim().to_string();
        *garage = Garage {
            solo: act == Act::Play,
            locked: std::mem::take(&mut garage.locked),
            ..default()
        };
        typed.search.clear();
    }
    match act {
        Act::Play => {
            let rules = Rules {
                special: saved.special,
                sprung: saved.sprung,
                lobby_time: 0,
                bot_skill: saved.skill,
                ..default()
            };
            session.host(alone(&args, &account.name, rules), &account.name);
        }
        Act::Try(id) => {
            let tank = session.files.as_ref().and_then(|f| f.tank(&id));
            let tier = tank.map(|t| t.shape.tier);
            let Some(tier) = tier.filter(|_| garage.tries(&session) && !account.owns(&id)) else {
                return;
            };
            let back = session.lobby.as_ref().map(|l| l.rules.clone());
            let rules = Rules {
                sprung: saved.sprung,
                ..Rules::trial(tier)
            };
            let config = ServerConfig {
                trial: true,
                ..alone(&args, &account.name, rules)
            };
            session.host(config, &account.name);
            if session.hosting() {
                // The own garage lies over the lobby until the battle begins.
                garage.mine = Some(mine::Page::Tank);
                garage.viewed = Some(id.clone());
                (garage.tree, garage.settled) = (false, false);
                garage.trial = Some(Trial { tank: id, back });
            } else {
                // Lets the menu say why.
                garage.mine = None;
            }
        }
        Act::Host => {
            let mut config = ServerConfig {
                name: format!("{}'s game", account.name),
                ..default()
            };
            if args.shots.is_some() {
                // Nobody drives in a test, and the usual port is for real games.
                config.records.clear();
                config.port += 100;
            }
            config.rules.special = saved.special;
            config.rules.sprung = saved.sprung;
            // Whoever hosts starts the match, not the clock.
            config.rules.lobby_time = 0;
            config.password = typed.password.clone();
            // Of a tier for which the host has a tank; the rules change it.
            let own = session.files.as_ref().and_then(|f| f.tank(&saved.tank));
            let own = own.filter(|t| account.owns(&t.shape.id));
            config.rules.tier = own.map_or(1, |t| t.shape.tier);
            session.host(config, &account.name);
        }
        Act::Join => session.join(&typed.address, &account.name, &typed.password),
        Act::Quit => {
            exit.write(AppExit::Success);
        }
        Act::Leave => session.leave(),
        Act::Ready(ready) => session.send(ClientMsg::Ready(ready)),
        Act::StartNow => session.send(ClientMsg::StartNow),
        Act::EndMatch => {
            session.send(ClientMsg::EndMatch);
            paused.0 = false;
        }
        Act::View(tank) => {
            garage.tab = Tab::Tank;
            garage.choose(&tank, &mut session, &mut saved);
        }
        Act::ByTier(tier) => toggle(&mut garage.filter.tiers, tier),
        Act::ByClass(class) => toggle(&mut garage.filter.classes, class),
        Act::OnlySpecial => garage.filter.special = !garage.filter.special,
        Act::OnlyOwned => garage.filter.owned = !garage.filter.owned,
        Act::OnlyFavourites => garage.filter.favourites = !garage.filter.favourites,
        Act::OnlyFitting => garage.filter.fitting = !garage.filter.fitting,
        Act::ShowAll => {
            garage.filter = default();
            typed.search.clear();
            wipe(Field::Search);
        }
        Act::Sort => garage.sort = garage.sort.next(),
        Act::Exact => garage.exact = !garage.exact,
        Act::Show(tab) => garage.tab = tab,
        Act::BecomeAdmin => {
            session.send(ClientMsg::Admin(std::mem::take(&mut typed.admin)));
            wipe(Field::Admin);
        }
        Act::Say => {
            if !typed.chat.trim().is_empty() {
                session.send(ClientMsg::Chat(std::mem::take(&mut typed.chat)));
            }
            wipe(Field::Chat);
        }
        Act::Change(rule, by) => amend(&mut session, |rules| {
            rule.change(rules, by);
            // Remembered for the next game one starts.
            if rule == rules::Rule::Special {
                saved.special = rules.special;
            }
            if rule == rules::Rule::Driving {
                saved.sprung = rules.sprung;
            }
        }),
        Act::Unlock(tank) => {
            if account.unlock(&tank) {
                garage.locked.remove(&tank);
                garage.choose(&tank, &mut session, &mut saved);
            }
        }
        Act::Account(name) => {
            account.change(&name);
            saved.name = account.name.clone();
            typed.name = account.name.clone();
        }
        Act::NewAccount => {
            account.change(&std::mem::take(&mut typed.account));
            wipe(Field::Account);
            saved.name = account.name.clone();
            typed.name = account.name.clone();
        }
        Act::Tree(open) => garage.tree = open,
        Act::Nation(n) => garage.nation = n,
        Act::Mine(page) => garage.mine = page,
        Act::Favourite => {
            if let Some(tank) = &garage.viewed {
                setups.toggle_favourite(tank);
            }
        }
        Act::Step(by) => garage.step = by,
        Act::Paint(change) => mine::paint::perform(change, &mut garage, &mut setups),
        Act::Upgrade(id) => {
            if let Some(files) = &session.files {
                mine::loadout::toggle(&id, files, &garage, &mut setups);
            }
        }
        Act::MoreRules => garage.more_rules = !garage.more_rules,
        Act::MatchTier(tier) => amend(&mut session, |rules| {
            rules.tier = tier;
            rules.tier_min = rules.tier_min.min(tier);
            rules.tier_max = rules.tier_max.max(tier);
        }),
        Act::Skill(skill) => {
            saved.skill = skill;
            amend(&mut session, |rules| rules.bot_skill = skill);
        }
        Act::OnlyMap(map) => {
            amend(&mut session, |rules| rules.maps = map.into_iter().collect());
        }
        Act::ToggleMap(map) => {
            let all = session
                .files
                .as_ref()
                .map(|f| f.maps.clone())
                .unwrap_or_default();
            amend(&mut session, |rules| rules::toggle_map(rules, &all, &map));
        }
        Act::Settings(open) => settings.open = open,
        Act::SettingsTab(tab) => settings.tab = tab,
        Act::SaveName => typed.name = account.name.clone(),
        Act::Setting(setting) => match setting {
            settings::Setting::Hints => saved.hinted = !saved.hinted,
            settings::Setting::MasterVolume(value) => saved.master_volume = value.min(100),
            settings::Setting::EffectsVolume(value) => saved.effects_volume = value.min(100),
            settings::Setting::Sensitivity(value) => saved.sensitivity = value.clamp(50, 200),
            settings::Setting::InvertLook => saved.invert_look = !saved.invert_look,
        },
        Act::Help(open) => help.0 = open,
        Act::Own(open) => own.0 = open,
        Act::Resume => paused.0 = false,
    }
}
