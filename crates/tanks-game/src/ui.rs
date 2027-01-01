//! The interface: the garage with all its pages, the HUD and the help.

mod ammo;
mod feed;
mod garage;
mod help;
mod hud;
mod markers;
mod marks;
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
pub use garage::views::Stage;
#[cfg(test)]
pub use markers::Name as MarkerName;

use bevy::{prelude::*, text::EditableText, ui_widgets::Activate};
use tanks_core::{BotSkill, Class, Rules};
use tanks_net::{ClientMsg, ServerConfig};

use self::{
    garage::{Filter, Garage, Page, Quick, Review, battles, loadout, paint, views},
    help::Help,
    saved::Saved,
};
use crate::{
    Screen, account::Account, args::Args, controls::Paused, history::History, session::Session,
    setups::Setups,
};

pub fn plugin(app: &mut App) {
    app.init_resource::<Typed>()
        .add_observer(act)
        .add_systems(Update, listen)
        .add_systems(Startup, type_in)
        .add_plugins((
            saved::plugin,
            theme::plugin,
            tips::plugin,
            garage::plugin,
            settings::plugin,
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
    /// Alone against bots, in the tank on show.
    Battle,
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
    BecomeAdmin,
    Say,
    /// Moves a rule one step down or up.
    Change(rules::Rule, i32),
    MoreRules,
    /// Opens a page of the garage.
    Page(Page),
    /// Shows a nation in the tech tree, by its place among all.
    Nation(usize),
    /// Pays for a tank.
    Buy(String),
    /// A test battle in a tank that the account lacks.
    Try(String),
    /// Goes on with another account on this computer.
    Account(String),
    NewAccount,
    /// The summary of one of the last battles; the newest is 0.
    Past(usize),
    /// The shots of the battle, or its summary.
    Shots(bool),
    /// The shots at the player, or the player's own.
    Theirs(bool),
    /// Shows a shot on the tank it struck.
    Shot(usize),
    /// How the tank on show is looked at.
    Look(views::Change),
    /// Marks the tank on show as a favourite, or no longer.
    Favourite,
    /// The next or the last tank of the list.
    Step(i32),
    Paint(paint::Change),
    /// Takes an upgrade along, or leaves it.
    Upgrade(String),
    MatchTier(u8),
    Skill(BotSkill),
    ToggleMap(String),
    Help(bool),
    Settings(bool),
    SettingsTab(settings::Tab),
    Setting(settings::Setting),
    SaveName,
    Resume,
    /// After a battle: to its summary in the garage.
    Home,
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

fn type_in(account: Res<Account>, saved: Res<Saved>, args: Res<Args>, mut typed: ResMut<Typed>) {
    typed.name = account.name.clone();
    typed.address = args.join.clone().unwrap_or_else(|| saved.address.clone());
}

/// Changes the rules of the next match as an admin, or those of battles alone.
fn amend(session: &mut Session, garage: &mut Garage, change: impl FnOnce(&mut Rules)) {
    if garage.bound(session).is_none() {
        change(&mut garage.solo);
        garage.solo = garage.solo.clone().sane();
    } else if let Some(lobby) = &session.lobby {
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
    mut stage: ResMut<views::Stage>,
    mut history: ResMut<History>,
    mut next: ResMut<NextState<Screen>>,
    mut settings: ResMut<settings::SettingsMenu>,
    mut account: ResMut<Account>,
    mut fields: Query<(&Field, &mut EditableText)>,
    mut exit: MessageWriter<AppExit>,
) {
    if act == Act::SaveName {
        // What stands in the field is the name the account got.
        let old = account.name.clone();
        account.rename(&typed.name);
        history.rename(&old, &account.name);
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
    if matches!(act, Act::Host | Act::Join) {
        saved.address = typed.address.trim().to_string();
        garage.page = Page::Play;
    }
    match act {
        Act::Battle => {
            let tank = garage.viewed.as_ref();
            let tank = tank
                .and_then(|id| session.files.as_ref()?.tank(id))
                .cloned();
            let Some(tank) = tank.filter(|t| garage.free(&session) && account.plays(&t.shape.id))
            else {
                garage.page = Page::Tank;
                return;
            };
            let rules = garage.alone(&tank);
            saved.tank = tank.shape.id.clone();
            session.host(alone(&args, &account.name, rules), &account.name);
            // Otherwise the notice says why.
            garage.quick = session.hosting().then(|| Quick {
                tank: tank.shape.id.clone(),
                trial: false,
            });
            garage.page = Page::Tank;
        }
        Act::Try(id) => {
            let tank = session.files.as_ref().and_then(|f| f.tank(&id));
            let tier = tank.map(|t| (t.shape.tier, t.special));
            let Some((tier, special)) =
                tier.filter(|_| garage.free(&session) && !account.owns(&id))
            else {
                return;
            };
            let rules = Rules {
                sprung: saved.sprung,
                special,
                ..Rules::trial(tier)
            };
            let config = ServerConfig {
                trial: true,
                ..alone(&args, &account.name, rules)
            };
            session.host(config, &account.name);
            garage.page = Page::Tank;
            garage.viewed = Some(id.clone());
            garage.quick = session.hosting().then_some(Quick {
                tank: id,
                trial: true,
            });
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
            garage.choose(&tank, &mut session, &mut saved);
        }
        Act::ByTier(tier) => toggle(&mut garage.filter.tiers, tier),
        Act::ByClass(class) => toggle(&mut garage.filter.classes, class),
        Act::OnlySpecial => garage.filter.special = !garage.filter.special,
        Act::OnlyOwned => garage.filter.owned = !garage.filter.owned,
        Act::OnlyFavourites => garage.filter.favourites = !garage.filter.favourites,
        Act::OnlyFitting => garage.filter.fitting = !garage.filter.fitting,
        Act::ShowAll => {
            garage.filter = Filter::all();
            typed.search.clear();
            wipe(Field::Search);
        }
        Act::Sort => garage.sort = garage.sort.next(),
        Act::Exact => garage.exact = !garage.exact,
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
        Act::Change(rule, by) => amend(&mut session, &mut garage, |rules| {
            rule.change(rules, by);
            // Remembered for the next game one starts.
            if rule == rules::Rule::Special {
                saved.special = rules.special;
            }
            if rule == rules::Rule::Driving {
                saved.sprung = rules.sprung;
            }
        }),
        Act::Buy(tank) => {
            if account.buy(&tank) {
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
        Act::Page(page) => {
            garage.page = page;
            if page == Page::Battles {
                garage.review = default();
            }
        }
        Act::Nation(n) => garage.nation = n,
        Act::Past(battle) => {
            garage.page = Page::Battles;
            let shots = garage.review.shots;
            garage.review = Review {
                battle,
                ..default()
            };
            if shots && let Some(past) = history.of(&account.name).get(battle) {
                garage.review.shots = true;
                garage.review.shot = battles::first(past, false);
            }
        }
        Act::Shots(open) => {
            garage.review.shots = open;
            let past = history.of(&account.name).get(garage.review.battle);
            if open && let Some(past) = past {
                garage.review.theirs = false;
                garage.review.shot = battles::first(past, false);
            }
        }
        Act::Theirs(theirs) => {
            let past = history.of(&account.name).get(garage.review.battle);
            garage.review.theirs = theirs;
            garage.review.shot = past.and_then(|p| battles::first(p, theirs));
        }
        Act::Shot(shot) => garage.review.shot = Some(shot),
        Act::Look(change) => views::perform(change, &mut stage),
        Act::Favourite => {
            if let Some(tank) = &garage.viewed {
                setups.toggle_favourite(tank);
            }
        }
        Act::Step(by) => garage.step = by,
        Act::Paint(change) => {
            // What is closed for a tank cannot be reached from the keyboard either.
            if garage.viewed.as_ref().is_some_and(|t| account.paints(t)) {
                paint::perform(change, &mut garage, &mut setups);
            }
        }
        Act::Upgrade(id) => {
            if let Some(files) = &session.files {
                let slots = garage.viewed.as_ref().map_or(0, |t| account.slots(t));
                loadout::toggle(&id, files, &garage, slots, &mut setups);
            }
        }
        Act::MoreRules => garage.more_rules = !garage.more_rules,
        Act::MatchTier(tier) => amend(&mut session, &mut garage, |rules| {
            rules.tier = tier;
            rules.tier_min = rules.tier_min.min(tier);
            rules.tier_max = rules.tier_max.max(tier);
        }),
        Act::Skill(skill) => {
            saved.skill = skill;
            amend(&mut session, &mut garage, |rules| rules.bot_skill = skill);
        }
        Act::ToggleMap(map) => {
            let all = session
                .files
                .as_ref()
                .map(|f| f.maps.clone())
                .unwrap_or_default();
            amend(&mut session, &mut garage, |rules| {
                rules::toggle_map(rules, &all, &map);
            });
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
        Act::Home => {
            if garage.quick.is_some() {
                // The last one turns off the light.
                session.leave();
            } else {
                // The server may show the result to others for longer.
                session.send(ClientMsg::Ready(true));
                next.set(Screen::Lobby);
            }
        }
        Act::Resume => paused.0 = false,
    }
}
