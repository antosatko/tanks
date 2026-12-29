//! The upgrades as they are in `assets/upgrades.json`, on the real tanks.

use std::sync::Arc;

use tanks_core::{
    Assets, GunKind, ModuleKind, Rules, ShellKind, Tank,
    setup::SLOTS,
    upgrades::{self, apply, choose, draw, figures},
};

fn assets() -> Assets {
    Assets::load(concat!(env!("CARGO_MANIFEST_DIR"), "/../../assets")).unwrap()
}

fn tank(a: &Assets, id: &str) -> Arc<Tank> {
    a.tank(id).unwrap_or_else(|| panic!("no {id}")).clone()
}

fn ids(list: &[&str]) -> Vec<String> {
    list.iter().map(|s| s.to_string()).collect()
}

#[test]
fn each_gives_something_costs_something_and_fits_some_tank() {
    let a = assets();
    assert!((20..=25).contains(&a.upgrades.len()));
    for (i, u) in a.upgrades.iter().enumerate() {
        assert!(!u.gains().is_empty(), "{} gives nothing", u.id);
        assert!(!u.costs().is_empty(), "{} costs nothing", u.id);
        assert!(a.upgrades[..i].iter().all(|o| o.id != u.id), "{}", u.id);
        let on = a.tanks.iter().filter(|t| u.fits(t));
        let mut any = false;
        for t in on {
            any = true;
            let changed = apply(t, std::slice::from_ref(u));
            assert_eq!(changed.upgrades, [u.id.clone()]);
            assert_eq!(changed.stock().shape.id, t.shape.id);
        }
        assert!(any, "{} fits no tank", u.id);
    }
}

#[test]
fn what_does_not_go_together_is_dropped() {
    let a = assets();
    let t = tank(&a, "t7-skoda-t-40");
    let pick = |list: &[&str]| -> Vec<String> {
        let chosen = choose(&a.upgrades, &t, &ids(list));
        chosen.iter().map(|u| u.id.clone()).collect()
    };
    // Unknown, and for other tanks.
    assert!(pick(&["", "x", "rocket-motor", "off-road-tyres", "recoil-spades"]).is_empty());
    // Doubled, and two of a kind.
    assert_eq!(pick(&["fine-sight", "fine-sight"]), ["fine-sight"]);
    assert_eq!(pick(&["stabiliser", "fine-sight"]), ["stabiliser"]);
    let many = ["supercharger", "stabiliser", "ready-rack", "repair-kit"];
    assert_eq!(pick(&many), many[..SLOTS]);
    // What is left over is the tank itself.
    assert!(Arc::ptr_eq(&a.equip(&t, &ids(&["x"])), &t));
}

#[test]
fn upgrades_replace_those_before_and_never_add_up() {
    let a = assets();
    let t = tank(&a, "t7-skoda-t-40");
    let once = a.equip(&t, &ids(&["supercharger"]));
    let twice = a.equip(&once, &ids(&["supercharger"]));
    assert!((once.stats.power / t.stats.power - 1.2).abs() < 1e-4);
    assert_eq!(once.stats.power, twice.stats.power);
    assert!(Arc::ptr_eq(&a.equip(&once, &[]), &t));
    for t in &a.tanks {
        let hidden = a.equip(t, &ids(&["camouflage-net", "stripped-hull"]));
        assert!(hidden.stats.concealment.still <= 0.6);
    }
}

#[test]
fn a_weapons_upgrade_changes_that_weapon_only() {
    let a = assets();
    let t = tank(&a, "t9-bvp-78");
    let fast = a.equip(&t, &ids(&["rocket-motor"]));
    for (i, gun) in t.shape.guns.iter().enumerate() {
        let speed = |t: &Tank| t.stats.guns[i].shells[0].velocity;
        assert_eq!(speed(&fast) > speed(&t), gun.kind == GunKind::Rocket);
    }
    let t = tank(&a, "t8-152-mm-shkh-435-675-tvp");
    let full = a.equip(&t, &ids(&["heavy-filling"]));
    for (old, new) in t.stats.guns[0]
        .shells
        .iter()
        .zip(&full.stats.guns[0].shells)
    {
        assert_eq!(new.damage > old.damage, old.kind == ShellKind::He);
    }
    // One more round, and in proportion longer to load.
    let t = tank(&a, "t10-praga-tj-100");
    let drum = &a.equip(&t, &ids(&["large-drum"])).stats.guns[0];
    let old = &t.stats.guns[0];
    assert_eq!(drum.burst, old.burst + 1);
    assert!(drum.reload > old.reload * 1.2);
}

#[test]
fn a_casemates_gun_swings_farther_and_skirts_get_thicker() {
    let a = assets();
    let t = tank(&a, "t4-katzchen-76");
    let wide = a.equip(&t, &ids(&["wide-mount"]));
    let far = |t: &Tank| {
        let turret = t.shape.turrets.first().map_or(0.0, |t| t.yaw[1]);
        t.shape.guns[0].yaw[1] + turret
    };
    assert!(far(&wide) > far(&t) + 3.0);

    let t = tank(&a, "t10-praga-tj-120");
    let thick = a.equip(&t, &ids(&["thick-skirts"]));
    for (old, new) in t.shape.armor.iter().zip(&thick.shape.armor) {
        let more = new.tris[0].3 > old.tris[0].3;
        assert_eq!(more, old.layer == tanks_core::Layer::Spaced);
    }
    assert_eq!(
        t.stats.modules[&ModuleKind::Fuel],
        thick.stats.modules[&ModuleKind::Fuel]
    );
}

#[test]
fn the_interface_gets_words_and_figures() {
    let a = assets();
    let t = tank(&a, "t7-skoda-t-40");
    let engine = a.upgrades.iter().find(|u| u.id == "supercharger").unwrap();
    let gain = &engine.gains()[0];
    assert_eq!((gain.name, gain.amount.as_str()), ("Engine power", "+20%"));
    let list = figures(&t, &apply(&t, std::slice::from_ref(engine)));
    let power = list.iter().find(|f| f.name == "Engine power").unwrap();
    assert!(power.better && power.before == "780 kW" && power.after == "936 kW");
    assert!(figures(&t, &t).is_empty());
}

#[test]
fn bots_draw_what_they_can_carry() {
    let a = assets();
    let mut n = 0usize;
    for t in &a.tanks {
        let mut seen = std::collections::BTreeSet::new();
        for _ in 0..20 {
            let drawn = draw(&a.upgrades, t, |below| {
                n = n.wrapping_mul(1_103_515_245).wrapping_add(12_345) & 0x7fff_ffff;
                (n >> 8) % below
            });
            assert_eq!(a.equip(t, &drawn).upgrades, drawn, "{}", t.shape.id);
            assert_eq!(drawn.len(), SLOTS);
            seen.extend(drawn);
        }
        assert!(seen.len() > SLOTS, "always the same on {}", t.shape.id);
    }
    assert!(Rules::default().upgrades);
    assert!(upgrades::draw(&[], &a.tanks[0], |_| 0).is_empty());
}
