//! The player's account: silver, experience, the tanks they own and what they
//! did with each. Accounts are kept on this computer, without a password: whoever
//! sits here picks one. The server knows nothing of them.

use std::{
    collections::{BTreeMap, BTreeSet},
    fs, io,
    path::{Path, PathBuf},
};

use bevy::prelude::*;
use serde::{Deserialize, Serialize};
use tanks_core::economy::{Shop, Sum};

use crate::{args::Args, deeds::Deed, preferences, preferences::Saved, session::Session, setups};

/// For the first steps.
const START: u32 = 2_000;
const LONGEST: usize = 24;

/// One account, as it is kept.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(default)]
struct Book {
    silver: u32,
    experience: u32,
    /// Those unlocked; the first ones belong to everybody.
    tanks: BTreeSet<String>,
    /// By the tank's id.
    deeds: BTreeMap<String, Deed>,
}

impl Default for Book {
    fn default() -> Self {
        Self {
            silver: START,
            experience: 0,
            tanks: default(),
            deeds: default(),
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
        }
        if let Some(book) = books.remove(&account.name) {
            account.book = book;
        }
        account.others = books.into_keys().collect();
        account.file = Some(file);
        account
    }

    /// One that pays for tanks and is kept nowhere.
    #[cfg(test)]
    pub fn loose(&self, pay: Sum) -> Self {
        let mut account = Self::open(None, "Ann", self.shop.clone());
        account.earn(pay, "t1-tks", |_| ());
        account
    }

    pub fn silver(&self) -> u32 {
        self.book.silver
    }

    pub fn experience(&self) -> u32 {
        self.book.experience
    }

    pub fn others(&self) -> &[String] {
        &self.others
    }

    pub fn deed(&self, tank: &str) -> Option<&Deed> {
        self.book.deeds.get(tank)
    }

    pub fn owns(&self, tank: &str) -> bool {
        self.all || self.shop.first(tank) || self.book.tanks.contains(tank)
    }

    pub fn price(&self, tank: &str) -> Option<Sum> {
        self.shop.price(tank, |t| self.owns(t))
    }

    /// The tanks of which one has to be unlocked before, if none is.
    pub fn before(&self, tank: &str) -> Vec<&str> {
        if self.shop.open(tank, |t| self.owns(t)) {
            return Vec::new();
        }
        self.shop.from(tank).collect()
    }

    /// Whether a tank could be unlocked at once.
    pub fn affords(&self, tank: &str) -> bool {
        !self.owns(tank)
            && self.shop.open(tank, |t| self.owns(t))
            && self.price(tank).is_some_and(|p| {
                p.silver <= self.book.silver && p.experience <= self.book.experience
            })
    }

    /// How many tanks could be unlocked at once.
    pub fn affordable(&self) -> usize {
        self.shop.all().filter(|t| self.affords(t)).count()
    }

    pub fn unlock(&mut self, tank: &str) -> bool {
        let Some(price) = self.price(tank).filter(|_| self.affords(tank)) else {
            return false;
        };
        self.book.silver -= price.silver;
        self.book.experience -= price.experience;
        self.book.tanks.insert(tank.to_string());
        self.save();
        true
    }

    /// Adds what a battle brought, and what was done in it with a tank.
    pub fn earn<T>(&mut self, pay: Sum, tank: &str, note: impl FnOnce(&mut Deed) -> T) -> T {
        self.book.silver = self.book.silver.saturating_add(pay.silver);
        self.book.experience = self.book.experience.saturating_add(pay.experience);
        let noted = note(self.book.deeds.entry(tank.to_string()).or_default());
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

/// Both parts of a sum in words, leaving out one that is nothing.
pub fn sum(sum: Sum) -> String {
    match (sum.experience, sum.silver) {
        (0, s) => format!("{} silver", number(s)),
        (x, 0) => format!("{} experience", number(x)),
        (x, s) => format!("{} experience and {} silver", number(x), number(s)),
    }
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
        let mut a = Account::open(Some(&folder), " Ann ", shop());
        assert!(a.owns("t1-lt-vz-25") && !a.owns("t2-lt-vz-35"));
        assert!(!a.unlock("t2-lt-vz-35"), "nothing earned yet");
        a.earn(PAY, "t1-lt-vz-25", |deed| deed.battles += 1);
        assert_eq!(a.before("t3-lt-vz-38"), ["t2-lt-vz-35"]);
        assert!(a.unlock("t2-lt-vz-35") && !a.unlock("t2-lt-vz-35"));
        assert_eq!((a.experience(), a.silver()), (100, START + 1_000));
        let again = Account::open(Some(&folder), "Ann", shop());
        assert_eq!(again.book, a.book);
        assert!(again.before("t3-lt-vz-38").is_empty());
        fs::remove_dir_all(folder).unwrap();
    }

    #[test]
    fn accounts_do_not_mix() {
        let folder = folder("mix");
        let mut a = Account::open(Some(&folder), "Ann", shop());
        a.earn(PAY, "t1-tks", |_| ());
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
