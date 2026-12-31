//! The tech tree: which tanks stand under each other in a line, and which leads
//! to which. [`crate::economy`] tells from it what a player may unlock.

use serde::Deserialize;

use crate::tank::Tank;

#[derive(Clone, Debug, Default, Deserialize)]
pub struct Tree {
    /// From left to right.
    pub lines: Vec<Line>,
    /// Ids of a tank and of one it leads to.
    pub links: Vec<[String; 2]>,
}

#[derive(Clone, Debug, Default, Deserialize)]
pub struct Line {
    #[serde(default)]
    pub nation: String,
    pub tanks: Vec<String>,
}

/// Where everything stands. Tanks are numbers in the list it was made from.
#[derive(Clone, Debug, Default)]
pub struct Layout {
    /// Tank and line. Its row is its tier.
    pub placed: Vec<(usize, usize)>,
    /// Tanks in no line, such as new ones, in the order of the list.
    pub apart: Vec<usize>,
    pub links: Vec<(usize, usize)>,
}

/// How the line of a link runs: down from the one, across between two rows, and
/// down to the other. So no line passes behind a tank it does not lead to.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Way {
    /// Column and tier.
    pub from: (usize, u8),
    pub to: (usize, u8),
    /// It crosses over below this tier.
    pub below: u8,
    /// Lines beside each other between the same two rows, counted from the top.
    pub lane: usize,
}

/// Lanes for the links between cards, each a column and a tier.
pub fn ways(cards: &[(usize, u8)], links: &[((usize, u8), (usize, u8))]) -> Vec<Way> {
    let free = |column: usize, from: u8, to: u8| {
        !cards
            .iter()
            .any(|c| c.0 == column && c.1 > from && c.1 < to)
    };
    let mut out: Vec<Way> = (links.iter())
        .map(|&(from, to)| {
            // Better right below the first; else down beside what is in the way.
            let late = !free(to.0, from.1, to.1) && free(from.0, from.1, to.1);
            Way {
                from,
                to,
                below: if late { to.1 - 1 } else { from.1 },
                lane: 0,
            }
        })
        .collect();
    // Those from one tank share a line, as do those that cross only above one tank.
    let whose = |w: &Way| if w.below == w.from.1 { w.from } else { w.to };
    let mut groups: Vec<(u8, (usize, u8), usize, usize)> = Vec::new();
    for w in out.iter().filter(|w| w.from.0 != w.to.0) {
        let (left, right) = (w.from.0.min(w.to.0), w.from.0.max(w.to.0));
        match groups
            .iter_mut()
            .find(|g| (g.0, g.1) == (w.below, whose(w)))
        {
            Some(g) => (g.2, g.3) = (g.2.min(left), g.3.max(right)),
            None => groups.push((w.below, whose(w), left, right)),
        }
    }
    groups.sort_by_key(|g| (g.0, g.2));
    let mut lanes: Vec<usize> = Vec::new();
    for (i, g) in groups.iter().enumerate() {
        let meets = |k: &usize| groups[*k].0 == g.0 && groups[*k].3 >= g.2;
        let taken: Vec<usize> = (0..i).filter(meets).map(|k| lanes[k]).collect();
        lanes.push((0..).find(|l| !taken.contains(l)).unwrap_or(0));
    }
    for w in &mut out {
        let group = groups
            .iter()
            .position(|g| (g.0, g.1) == (w.below, whose(w)));
        w.lane = group.map_or(0, |g| lanes[g]);
    }
    out
}

impl Tree {
    /// The nations in the order in which the lines first name them.
    pub fn nations(&self) -> Vec<&str> {
        let mut out: Vec<&str> = Vec::new();
        for line in &self.lines {
            if !out.contains(&line.nation.as_str()) {
                out.push(&line.nation);
            }
        }
        out
    }

    /// A line has room for one tank a tier: any more stand apart. So do tanks
    /// that no line names; ids that no tank has are passed over.
    pub fn layout<'a>(&self, tanks: impl IntoIterator<Item = &'a Tank>) -> Layout {
        let tanks: Vec<&Tank> = tanks.into_iter().collect();
        let find = |id: &String| tanks.iter().position(|t| t.shape.id == *id);
        let mut out = Layout::default();
        let tier = |i: usize| tanks[i].shape.tier;
        for (n, line) in self.lines.iter().enumerate() {
            for i in line.tanks.iter().filter_map(find) {
                let taken = |p: &(usize, usize)| p.0 == i || p.1 == n && tier(p.0) == tier(i);
                if !out.placed.iter().any(taken) {
                    out.placed.push((i, n));
                }
            }
        }
        let placed = |i: usize| out.placed.iter().any(|p| p.0 == i);
        out.apart = (0..tanks.len()).filter(|i| !placed(*i)).collect();
        // A tier moved by hand can turn a link upside down: then it is left out.
        out.links = (self.links.iter())
            .filter_map(|[a, b]| Some((find(a)?, find(b)?)))
            .filter(|(a, b)| placed(*a) && placed(*b) && tier(*a) < tier(*b))
            .collect();
        out
    }
}

#[cfg(test)]
mod tests {
    use crate::Assets;

    #[test]
    fn every_tank_stands_somewhere_once() {
        let files = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
        let tree = files.tree().unwrap();
        let shown = tree.layout(files.tanks.iter().map(|t| &**t));
        assert_eq!(shown.placed.len() + shown.apart.len(), files.tanks.len());
        assert!(shown.placed.len() > shown.apart.len());
        assert!(!shown.links.is_empty());
        let nations = tree.nations();
        assert!(nations.len() > 1 && !nations.contains(&""));
    }

    /// A tier changed by hand turns links upside down, and they are then left out.
    #[test]
    fn a_way_leads_to_every_tank() {
        let files = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
        let tree = files.tree().unwrap();
        let shown = tree.layout(files.tanks.iter().map(|t| &**t));
        assert_eq!(
            shown.links.len(),
            tree.links.len(),
            "links that do not rise"
        );
        let tier = |i: usize| files.tanks[i].shape.tier;
        let nation = |n: usize| tree.lines[n].nation.as_str();
        for &(i, n) in &shown.placed {
            // Those of small nations stand side by side and need no common start.
            let lowest = (shown.placed.iter())
                .filter(|p| nation(p.1) == nation(n))
                .all(|p| tier(p.0) >= tier(i));
            let led = shown.links.iter().any(|l| l.1 == i);
            let id = &files.tanks[i].shape.id;
            assert!(led || lowest || nation(n) == "Other nations", "{id}");
        }
    }

    #[test]
    fn no_line_runs_behind_another_tank() {
        let files = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
        let tree = files.tree().unwrap();
        let shown = tree.layout(files.tanks.iter().map(|t| &**t));
        let tier = |i: usize| files.tanks[i].shape.tier;
        for nation in tree.nations() {
            let columns: Vec<usize> = (0..tree.lines.len())
                .filter(|n| tree.lines[*n].nation == nation)
                .collect();
            let spot = |i: usize| {
                let line = shown.placed.iter().find(|p| p.0 == i)?.1;
                Some((columns.iter().position(|c| *c == line)?, tier(i)))
            };
            let cards: Vec<_> = shown.placed.iter().filter_map(|p| spot(p.0)).collect();
            let links: Vec<_> = (shown.links.iter())
                .filter_map(|l| Some((spot(l.0)?, spot(l.1)?)))
                .collect();
            for w in super::ways(&cards, &links) {
                let behind = |c: &&(usize, u8)| {
                    c.0 == w.from.0 && c.1 > w.from.1 && c.1 <= w.below
                        || c.0 == w.to.0 && c.1 > w.below && c.1 < w.to.1
                };
                assert_eq!(cards.iter().find(behind), None, "{nation}: {w:?}");
                assert!(w.lane < 3, "{nation}: {w:?}");
            }
        }
    }

    #[test]
    fn two_of_a_tier_in_a_line_do_not_cover_each_other() {
        let files = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
        let mut tree = super::Tree::default();
        let all = files.tanks.iter().map(|t| t.shape.id.clone()).collect();
        tree.lines.push(super::Line {
            nation: "All".into(),
            tanks: all,
        });
        let shown = tree.layout(files.tanks.iter().map(|t| &**t));
        assert!(shown.placed.len() <= 10);
        assert_eq!(shown.placed.len() + shown.apart.len(), files.tanks.len());
    }
}
