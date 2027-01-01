//! The player's account: silver, experimental tokens, the tanks they own, and the
//! experience and the record of each. Accounts are kept on this computer, without a password: whoever
//! sits here picks one. The server knows nothing of them.

use std::{
    collections::{BTreeMap, BTreeSet},
    fs, io,
    path::{Path, PathBuf},
};

use bevy::prelude::*;
use serde::{Deserialize, Serialize};
use tanks_core::{
    Setup,
    economy::{Opens, Progress, Shop, Sum},
};

use crate::{args::Args, deeds::Deed, preferences, preferences::Saved, session::Session, setups};

/// For the first steps.
const START: u32 = 2_000;
const LONGEST: usize = 24;

/// One account, as it is kept.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(default)]
struct Book {
    silver: u32,
    /// Experimental tokens, for battles in special tanks.
    tokens: u32,
    /// What belonged to no tank, before each had its own. Nothing is added to it.
    #[serde(skip_serializing_if = "nothing")]
    experience: u32,
    /// Whether each tank has its own experience; false in files from before.
    #[serde(default)]
    parted: bool,
    /// By the tank's id.
    earned: BTreeMap<String, u32>,
    /// Those bought; the first ones belong to everybody.
    tanks: BTreeSet<String>,
    /// By the tank's id.
    deeds: BTreeMap<String, Deed>,
}

fn nothing(n: &u32) -> bool {
    *n == 0
}

impl Default for Book {
    fn default() -> Self {
        Self {
            silver: START,
            tokens: 0,
            experience: 0,
            parted: true,
            earned: default(),
            tanks: default(),
            deeds: default(),
        }
    }
}

impl Book {
    /// Gives each tank what its battles must have brought, and its part of what the
    /// account had together. Does so once.
    fn part(&mut self, shop: &Shop) {
        if std::mem::replace(&mut self.parted, true) {
            return;
        }
        for (tank, deed) in &self.deeds {
            let brought = deed.guess(shop.hp(tank));
            *self.earned.entry(tank.clone()).or_default() += brought;
        }
        let pool = f64::from(std::mem::take(&mut self.experience));
        let mut shares: Vec<(String, f64)> = (self.deeds.iter())
            .filter(|d| d.1.battles > 0)
            .map(|(t, d)| (t.clone(), f64::from(d.battles)))
            .collect();
        if shares.is_empty() {
            let first = shop.all().filter(|t| shop.first(t)).map(String::from);
            shares = first.map(|t| (t, 1.0)).collect();
        }
        let whole: f64 = shares.iter().map(|s| s.1).sum();
        for (tank, share) in shares {
            *self.earned.entry(tank).or_default() += (pool * share / whole).round() as u32;
        }
    }
}

type Books = BTreeMap<String, Book>;

#[derive(Resource, Clone, Debug, Default)]
pub struct Account {
    pub name: String,
    book: Book,
    others: Vec<String>,
    shop: Shop,
    /// Every tank is free, for tests.
    all: bool,
    file: Option<PathBuf>,
}

/// Runs after the interface has read the preferences.
pub fn plugin(app: &mut App) {
    let world = app.world();
    let shop = world.resource::<Session>().files.as_ref().map(|files| {
        let tree = files.tree().unwrap_or_else(|e| {
            warn!("{e}");
            default()
        });
        Shop::new(&files.tanks, &tree)
    });
    let args = world.resource::<Args>();
    // Tests neither depend on what the player has done nor add to it.
    let test = args.shots.is_some();
    let name = args
        .name
        .as_ref()
        .unwrap_or(&world.resource::<Saved>().name);
    let folder = preferences::folder().filter(|_| !test);
    let mut account = Account::open(folder.as_deref(), name, shop.unwrap_or_default());
    account.all = test || args.all_tanks;
    app.insert_resource(account);
}

/// A name as it is kept, unless nothing is left of it.
fn tidy(name: &str) -> Option<String> {
    let short: String = name.trim().chars().take(LONGEST).collect();
    let short = short.trim_end();
    (!short.is_empty()).then(|| short.to_string())
}

fn read(file: &Path) -> io::Result<Books> {
    match fs::read(file) {
        Err(e) if e.kind() == io::ErrorKind::NotFound => Ok(default()),
        Err(e) => Err(e),
        Ok(text) => {
            serde_json::from_slice(&text).map_err(|e| io::Error::new(io::ErrorKind::InvalidData, e))
        }
    }
}

impl Account {
    fn open(folder: Option<&Path>, name: &str, shop: Shop) -> Self {
        let name = tidy(name).unwrap_or_else(|| "Player".into());
        let mut account = Self {
            name,
            shop,
            ..default()
        };
        let Some(folder) = folder else { return account };
        let file = folder.join("accounts.json");
        let mut books = match read(&file) {
            Ok(books) => books,
            // A damaged file is set aside, as that with the setups is.
            Err(e)
                if e.kind() == io::ErrorKind::InvalidData && setups::set_aside(&file).is_ok() =>
            {
                warn!("{} was damaged: {e}", file.display());
                default()
            }
            Err(e) => {
                warn!("{} cannot be read: {e}", file.display());
                return account;
            }
        };
        if books.is_empty() {
            // From before there were accounts.
            let old = fs::read(folder.join("deeds.json")).ok();
            let deeds = old.and_then(|text| serde_json::from_slice(&text).ok());
            account.book.deeds = deeds.unwrap_or_default();
            account.book.parted = account.book.deeds.is_empty();
        }
        // As it was before the experience was given to the tanks.
        let before = folder.join("accounts.before-0.1.10.json");
        if books.values().any(|b| !b.parted)
            && !before.exists()
            && let Err(e) = fs::copy(&file, &before)
        {
            warn!("{} cannot be written: {e}", before.display());
        }
        if let Some(book) = books.remove(&account.name) {
            account.book = book;
        }
        account.book.part(&account.shop);
        account.others = books.into_keys().collect();
        account.file = Some(file);
        account
    }

    /// One that pays for tanks and is kept nowhere.
    #[cfg(test)]
    pub fn loose(&self, pay: Sum, tank: &str, tokens: u32) -> Self {
        let mut account = Self::open(None, "Ann", self.shop.clone());
        account.earn(pay, tokens, tank, |_| ());
        account
    }

    pub fn silver(&self) -> u32 {
        self.book.silver
    }

    pub fn tokens(&self) -> u32 {
        self.book.tokens
    }

    pub fn others(&self) -> &[String] {
        &self.others
    }

    pub fn deed(&self, tank: &str) -> Option<&Deed> {
        self.book.deeds.get(tank)
    }

    pub fn deeds(&self) -> impl Iterator<Item = (&String, &Deed)> {
        self.book.deeds.iter()
    }

    pub fn progress(&self, tank: &str) -> Progress {
        Progress {
            experience: self.book.earned.get(tank).copied().unwrap_or(0),
            whole: self.shop.whole(tank),
        }
    }

    /// Places for upgrades that the tank has open.
    pub fn slots(&self, tank: &str) -> usize {
        if self.all {
            return tanks_core::setup::SLOTS;
        }
        self.progress(tank).slots()
    }

    pub fn paints(&self, tank: &str) -> bool {
        self.all || self.progress(tank).has(Opens::Paint)
    }

    /// Marks on the gun, once the tank has come far enough to wear them.
    pub fn marks(&self, tank: &str) -> usize {
        let wears = self.all || self.progress(tank).has(Opens::Marks);
        let deed = self.deed(tank).filter(|_| wears);
        deed.map_or(0, Deed::marks)
    }

    /// What of a tank's setup it has earned. The rest stays saved for later.
    pub fn allowed(&self, tank: &str, mut setup: Setup) -> Setup {
        setup.upgrades.truncate(self.slots(tank));
        setup.look = setup.look.filter(|_| self.paints(tank));
        setup.marks = self.marks(tank) as u8;
        setup
    }

    pub fn owns(&self, tank: &str) -> bool {
        self.all || self.shop.first(tank) || self.book.tanks.contains(tank)
    }

    /// Tokens for a battle in a special tank. One bought for silver, before there
    /// were tokens, costs none.
    pub fn fare(&self, tank: &str) -> Option<u32> {
        self.shop.fare(tank).filter(|_| !self.owns(tank))
    }

    /// Whether the next battle may be in this tank.
    pub fn plays(&self, tank: &str) -> bool {
        self.owns(tank) || self.fare(tank).is_some_and(|f| f <= self.book.tokens)
    }

    /// Pays for a battle in a special tank, and tells how much.
    pub fn board(&mut self, tank: &str) -> u32 {
        let fare = self.fare(tank).filter(|f| *f <= self.book.tokens);
        let Some(fare) = fare else { return 0 };
        self.book.tokens -= fare;
        self.save();
        fare
    }

    /// Silver to buy a tank; none for special ones.
    pub fn price(&self, tank: &str) -> Option<u32> {
        self.shop.price(tank)
    }

    /// The tanks that this one leads to.
    pub fn next<'a>(&'a self, tank: &'a str) -> impl Iterator<Item = &'a str> {
        self.shop.to(tank)
    }

    fn researched(&self, tank: &str) -> bool {
        self.progress(tank).has(Opens::Research)
    }

    /// The tanks of which one has to be researched before, if none is.
    pub fn before(&self, tank: &str) -> Vec<&str> {
        if self.shop.open(tank, |t| self.researched(t)) {
            return Vec::new();
        }
        self.shop.from(tank).collect()
    }

    /// Whether a tank could be bought at once.
    pub fn affords(&self, tank: &str) -> bool {
        !self.owns(tank)
            && self.shop.open(tank, |t| self.researched(t))
            && self.price(tank).is_some_and(|p| p <= self.book.silver)
    }

    pub fn buy(&mut self, tank: &str) -> bool {
        let Some(price) = self.price(tank).filter(|_| self.affords(tank)) else {
            return false;
        };
        self.book.silver -= price;
        self.book.tanks.insert(tank.to_string());
        self.save();
        true
    }

    /// Adds what a battle in a tank brought, and what was done in it.
    pub fn earn<T>(
        &mut self,
        pay: Sum,
        tokens: u32,
        tank: &str,
        note: impl FnOnce(&mut Deed) -> T,
    ) -> T {
        let book = &mut self.book;
        book.silver = book.silver.saturating_add(pay.silver);
        book.tokens = book.tokens.saturating_add(tokens);
        let earned = book.earned.entry(tank.to_string()).or_default();
        *earned = earned.saturating_add(pay.experience);
        let noted = note(book.deeds.entry(tank.to_string()).or_default());
        self.save();
        noted
    }

    /// Goes on with another account, or begins a new one.
    pub fn change(&mut self, name: &str) {
        let Some(name) = tidy(name).filter(|n| *n != self.name) else {
            return;
        };
        self.save();
        let mut books = match self.file.as_deref().map(read) {
            Some(Ok(books)) => books,
            Some(Err(e)) => {
                warn!("The accounts cannot be read: {e}");
                return;
            }
            None => default(),
        };
        self.book = books.remove(&name).unwrap_or_default();
        self.book.part(&self.shop);
        self.others = books.into_keys().collect();
        self.name = name;
        self.save();
    }

    /// Gives the account another name, unless one has it already.
    pub fn rename(&mut self, name: &str) {
        let Some(name) = tidy(name).filter(|n| *n != self.name && !self.others.contains(n)) else {
            return;
        };
        let old = std::mem::replace(&mut self.name, name);
        self.write(Some(&old));
    }

    fn save(&self) {
        self.write(None);
    }

    /// Other accounts in the file stay as they are, as a second game may be running.
    fn write(&self, without: Option<&str>) {
        let Some(file) = &self.file else { return };
        let written = read(file).and_then(|mut books| {
            without.map(|old| books.remove(old));
            books.insert(self.name.clone(), self.book.clone());
            setups::save(file, &serde_json::to_string_pretty(&books)?)
        });
        if let Err(e) = written {
            warn!("{} cannot be written: {e}", file.display());
        }
    }
}

/// A number with its thousands set apart.
pub fn number(n: u32) -> String {
    let digits = n.to_string();
    let mut out = String::new();
    for (i, d) in digits.chars().enumerate() {
        if i > 0 && (digits.len() - i).is_multiple_of(3) {
            out.push(',');
        }
        out.push(d);
    }
    out
}

#[cfg(test)]
mod tests {
    use tanks_core::Assets;

    use super::*;

    fn shop() -> Shop {
        let files = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
        Shop::new(&files.tanks, &files.tree().unwrap())
    }

    /// An empty folder of a test's own.
    fn folder(name: &str) -> PathBuf {
        let folder =
            std::env::temp_dir().join(format!("tanks-account-{name}-{}", std::process::id()));
        let _ = fs::remove_dir_all(&folder);
        fs::create_dir_all(&folder).unwrap();
        folder
    }

    const PAY: Sum = Sum {
        experience: 700,
        silver: 5_000,
    };

    #[test]
    fn a_tank_is_paid_for_and_kept() {
        let folder = folder("unlock");
        let first = "t1-tancik-vz-33";
        let mut a = Account::open(Some(&folder), " Ann ", shop());
        assert!(a.owns(first) && !a.owns("t2-lt-vz-35"));
        assert!(!a.buy("t2-lt-vz-35"), "nothing earned yet");
        // Another tank's experience does not count.
        a.earn(PAY, 0, "t1-tks", |_| ());
        assert!(!a.affords("t2-lt-vz-35"));
        assert!(a.before("t2-lt-vz-35").contains(&first));
        a.earn(PAY, 0, first, |deed| deed.battles += 1);
        assert!(a.buy("t2-lt-vz-35") && !a.buy("t2-lt-vz-35"));
        // Silver is spent, experience is not.
        assert_eq!(a.silver(), START + 2 * PAY.silver - 4_000);
        assert_eq!(a.progress(first).experience, 700);
        let again = Account::open(Some(&folder), "Ann", shop());
        assert_eq!(again.book, a.book);
        fs::remove_dir_all(folder).unwrap();
    }

    #[test]
    fn a_special_tank_costs_tokens_for_each_battle() {
        let mut a = Account::open(None, "Ann", shop());
        let (small, large) = ("t2-khtz-16", "t8-cihla");
        assert!(!a.plays(small) && !a.affords(small) && a.price(small).is_none());
        a.earn(default(), 2, "t1-tks", |_| ());
        assert!(a.plays(small) && a.plays(large) && !a.owns(small));
        assert_eq!((a.board(small), a.tokens()), (1, 1));
        assert!(!a.plays(large));
        assert_eq!((a.board(large), a.tokens()), (0, 1));
        // Bought for silver once, it stays free.
        a.book.tanks.insert(large.into());
        assert!(a.plays(large) && a.board(large) == 0);
    }

    #[test]
    fn a_setup_counts_as_far_as_it_is_earned() {
        let mut a = Account::open(None, "Ann", shop());
        let tank = "t1-tks";
        let whole = a.progress(tank).whole;
        let setup = Setup {
            look: Some(default()),
            upgrades: ["a", "b", "c"].map(String::from).to_vec(),
            marks: 3,
        };
        let got = |a: &Account| {
            let s = a.allowed(tank, setup.clone());
            (s.upgrades.len(), s.look.is_some(), s.marks)
        };
        assert_eq!(got(&a), (0, false, 0));
        let half = Sum {
            experience: whole.div_ceil(2),
            silver: 0,
        };
        a.earn(half, 0, tank, |_| ());
        assert_eq!(got(&a), (1, true, 0));
        for _ in 0..3 {
            a.earn(half, 0, tank, |_| ());
        }
        assert_eq!(got(&a), (3, true, 0), "no battles, no marks");
    }

    #[test]
    fn experience_from_before_goes_to_the_tanks() {
        let folder = folder("part");
        let old = r#"{"Ann": {"silver": 9, "experience": 900, "tanks": ["t8-cihla"],
            "deeds": {"t1-tks": {"battles": 2, "wins": 2}, "t1-tancik-vz-33": {"battles": 1}}}}"#;
        fs::write(folder.join("accounts.json"), old).unwrap();
        let a = Account::open(Some(&folder), "Ann", shop());
        assert_eq!((a.silver(), a.tokens()), (9, 0));
        assert!(a.plays("t8-cihla"));
        // 60 a battle and half more for a victory, and two thirds of the 900.
        assert_eq!(a.progress("t1-tks").experience, 180 + 600);
        assert_eq!(a.progress("t1-tancik-vz-33").experience, 60 + 300);
        a.save();
        let again = Account::open(Some(&folder), "Ann", shop());
        assert_eq!(again.book, a.book, "only once");
        let kept = fs::read_to_string(folder.join("accounts.before-0.1.10.json")).unwrap();
        assert_eq!(kept, old);
        fs::remove_dir_all(folder).unwrap();
    }

    #[test]
    fn accounts_do_not_mix() {
        let folder = folder("mix");
        let mut a = Account::open(Some(&folder), "Ann", shop());
        a.earn(PAY, 0, "t1-tks", |_| ());
        a.change("Bob");
        assert_eq!((a.silver(), a.others()), (START, &["Ann".to_string()][..]));
        a.rename("Ann");
        assert_eq!(a.name, "Bob", "the name is taken");
        a.rename("Eve");
        a.change("Ann");
        assert_eq!(a.silver(), START + PAY.silver);
        assert_eq!(a.others(), ["Eve"]);
        fs::remove_dir_all(folder).unwrap();
    }

    #[test]
    fn older_records_go_to_the_first_account_only() {
        let folder = folder("older");
        let old = r#"{"t1-tks": {"battles": 7}}"#;
        fs::write(folder.join("deeds.json"), old).unwrap();
        let mut a = Account::open(Some(&folder), "Ann", shop());
        assert_eq!(a.deed("t1-tks").unwrap().battles, 7);
        a.change("Bob");
        assert!(a.deed("t1-tks").is_none());
        fs::remove_dir_all(folder).unwrap();
    }

    #[test]
    fn a_damaged_file_is_not_lost() {
        let folder = folder("damaged");
        fs::write(folder.join("accounts.json"), "{oh").unwrap();
        let a = Account::open(Some(&folder), "Ann", shop());
        assert_eq!(a.silver(), START);
        let kept = fs::read_to_string(folder.join("accounts.damaged-1.json")).unwrap();
        assert_eq!(kept, "{oh");
        fs::remove_dir_all(folder).unwrap();
    }

    #[test]
    fn long_numbers_are_easy_to_read() {
        assert_eq!(
            [0, 999, 1_000, 175_000].map(number),
            ["0", "999", "1,000", "175,000"]
        );
    }
}
