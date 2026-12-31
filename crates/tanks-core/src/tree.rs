//! The tech tree: which tanks stand under each other in a line, and which leads
//! to which. It only shows; nothing has to be unlocked.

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
    pub name: String,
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

    #[test]
    fn two_of_a_tier_in_a_line_do_not_cover_each_other() {
        let files = Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap();
        let mut tree = super::Tree::default();
        let all = files.tanks.iter().map(|t| t.shape.id.clone()).collect();
        tree.lines.push(super::Line {
            name: "All".into(),
            nation: "All".into(),
            tanks: all,
        });
        let shown = tree.layout(files.tanks.iter().map(|t| &**t));
        assert!(shown.placed.len() <= 10);
        assert_eq!(shown.placed.len() + shown.apart.len(), files.tanks.len());
    }
}
