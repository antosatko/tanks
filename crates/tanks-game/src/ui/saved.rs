//! The player's saved preferences, kept outside the interface for input and sound.

use bevy::prelude::*;

pub(crate) use crate::preferences::Saved;

pub fn plugin(app: &mut App) {
    crate::preferences::plugin(app);
    crate::setups::plugin(app);
}
