//! All medals: their pictures, how often the account got each, and what for.

use bevy::prelude::*;

use crate::{account::Account, deeds::Medal, ui::theme::*};

/// The picture of a medal. Those that were never earned are dark.
pub fn picture(medal: Medal, size: f32, earned: bool) -> impl Scene {
    let color = if earned {
        Color::WHITE
    } else {
        Color::srgba(0.22, 0.22, 0.2, 0.75)
    };
    bsn! {
        Node { width: px(size), height: px(size), flex_shrink: 0.0 }
        template(move |ctx| {
            let image = ctx.resource::<AssetServer>().load(medal.file());
            Ok(ImageNode::new(image).with_color(color))
        })
        Pickable::IGNORE
    }
}

fn count(account: &Account, medal: Medal) -> u32 {
    let of = account.deeds().filter_map(|d| d.1.medals.get(&medal));
    of.sum()
}

pub fn tokens(medal: Medal) -> String {
    match medal.tokens() {
        0 => String::new(),
        1 => "1 token".into(),
        n => format!("{n} tokens"),
    }
}

pub fn scenes(account: &Account) -> Vec<Box<dyn Scene>> {
    let cards = Medal::ALL.into_iter().map(|medal| -> Box<dyn Scene> {
        let n = count(account, medal);
        let (ink, number) = if n > 0 {
            (INK, format!("x{n}"))
        } else {
            (QUIET, "none yet".into())
        };
        let brings = when(
            medal.tokens() > 0,
            bsn_list! { @figure("token", tokens(medal), 14.0, GOOD) },
        );
        let color = if n > 0 { ACCENT } else { QUIET };
        Box::new(bsn! {
            Node {
                width: px(236),
                height: px(276),
                padding: UiRect::all(px(12)),
                flex_direction: FlexDirection::Column,
                align_items: AlignItems::Center,
                row_gap: px(4),
                border_radius: BorderRadius::all(px(4)),
            }
            BackgroundColor(PANEL)
            Children [
                @picture(medal, 112.0, n > 0)
                --
                @words(medal.name(), 20.0, ink)
                --
                @words(number, 18.0, color)
                --
                @words(medal.about(), 14.0, QUIET)
                template(|_| Ok(TextLayout::justify(Justify::Center)))
                --
                Node { flex_grow: 1.0 }
                --
                {brings}
            ]
        })
    });
    let cards: Vec<Box<dyn Scene>> = cards.collect();
    let all: u32 = Medal::ALL.into_iter().map(|m| count(account, m)).sum();
    let kinds = Medal::ALL.into_iter().filter(|m| count(account, *m) > 0);
    let line = format!(
        "{all} earned, {} of {} kinds. The hard ones bring experimental tokens.",
        kinds.count(),
        Medal::ALL.len()
    );
    vec![
        Box::new(bsn! {
            Node { align_items: AlignItems::Center, column_gap: px(16), padding: UiRect::all(px(8)) }
            Children [ @words("Medals", 26.0, ACCENT) -- @words(line, 16.0, QUIET) ]
        }),
        Box::new(bsn! {
            Node {
                flex_wrap: FlexWrap::Wrap,
                column_gap: px(10),
                row_gap: px(10),
                justify_content: JustifyContent::Center,
            }
            Children [ {cards} ]
        }),
    ]
}
