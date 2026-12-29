//! What a map's `look` makes of the sky, the light, the haze and the colours of the ground.

use bevy::prelude::*;
use tanks_core::GroundKind;

#[derive(Clone)]
pub struct Mood {
    /// At the horizon, and overhead.
    pub sky: Color,
    pub zenith: Color,
    /// How much of the sky the clouds take, 0 to 1.
    pub clouds: f32,
    /// Colour and strength (lux) of the sun or moon.
    pub sun: Color,
    pub lux: f32,
    /// The haze round the sun.
    pub flare: Color,
    pub ambient: Color,
    pub brightness: f32,
    /// How far one sees through the haze, in metres; what it takes and what it adds.
    pub haze: f32,
    pub dims: Color,
    pub glows: Color,
    pub water: Color,
    /// Whether the street lamps burn.
    pub lamps: bool,
}

impl Mood {
    /// How much brighter the air is than its colour says: the sky outshines the land.
    pub fn air(&self) -> f32 {
        if self.lamps { 1.0 } else { 1.35 }
    }

    pub fn of(look: &str) -> Self {
        let day = Self {
            sky: Color::srgb(0.62, 0.73, 0.84),
            zenith: Color::srgb(0.17, 0.38, 0.72),
            clouds: 0.5,
            sun: Color::srgb(1.0, 0.95, 0.86),
            lux: 12_500.0,
            flare: Color::srgba(1.0, 0.92, 0.75, 0.35),
            ambient: Color::WHITE,
            brightness: 700.0,
            haze: 1900.0,
            dims: Color::srgb(0.55, 0.62, 0.7),
            glows: Color::srgb(0.7, 0.78, 0.86),
            water: Color::srgba(0.16, 0.25, 0.26, 0.82),
            lamps: false,
        };
        match look {
            "winter" => Self {
                sky: Color::srgb(0.78, 0.83, 0.88),
                zenith: Color::srgb(0.48, 0.6, 0.76),
                clouds: 0.75,
                sun: Color::srgb(1.0, 0.96, 0.92),
                lux: 8_000.0,
                ambient: Color::srgb(0.86, 0.92, 1.0),
                haze: 1300.0,
                dims: Color::srgb(0.7, 0.74, 0.78),
                glows: Color::srgb(0.8, 0.85, 0.9),
                ..day
            },
            "mine" => Self {
                sky: Color::srgb(0.7, 0.71, 0.7),
                zenith: Color::srgb(0.3, 0.44, 0.62),
                clouds: 0.7,
                sun: Color::srgb(1.0, 0.93, 0.82),
                lux: 9_500.0,
                brightness: 800.0,
                haze: 1400.0,
                dims: Color::srgb(0.6, 0.6, 0.58),
                glows: Color::srgb(0.7, 0.7, 0.68),
                water: Color::srgba(0.1, 0.13, 0.12, 0.9),
                ..day
            },
            "evening" => Self {
                sky: Color::srgb(0.86, 0.66, 0.52),
                zenith: Color::srgb(0.27, 0.36, 0.6),
                clouds: 0.55,
                sun: Color::srgb(1.0, 0.76, 0.5),
                lux: 11_500.0,
                flare: Color::srgba(1.0, 0.7, 0.4, 0.5),
                ambient: Color::srgb(0.86, 0.84, 1.0),
                brightness: 620.0,
                haze: 1500.0,
                dims: Color::srgb(0.62, 0.6, 0.6),
                glows: Color::srgb(0.74, 0.74, 0.78),
                ..day
            },
            "desert" => Self {
                sky: Color::srgb(0.72, 0.78, 0.8),
                zenith: Color::srgb(0.22, 0.42, 0.68),
                clouds: 0.2,
                sun: Color::srgb(1.0, 0.95, 0.82),
                lux: 12_500.0,
                ambient: Color::srgb(1.0, 0.95, 0.86),
                haze: 1300.0,
                dims: Color::srgb(0.72, 0.66, 0.56),
                glows: Color::srgb(0.82, 0.78, 0.68),
                water: Color::srgba(0.1, 0.3, 0.3, 0.8),
                ..day
            },
            // Dark enough for the lamps to matter, light enough to find a tank at 300 m.
            "night" => Self {
                sky: Color::srgb(0.1, 0.14, 0.22),
                zenith: Color::srgb(0.018, 0.03, 0.075),
                clouds: 0.4,
                sun: Color::srgb(0.68, 0.79, 1.0),
                lux: 4_200.0,
                flare: Color::srgba(0.6, 0.7, 1.0, 0.12),
                ambient: Color::srgb(0.62, 0.74, 1.0),
                brightness: 750.0,
                haze: 1300.0,
                dims: Color::srgb(0.16, 0.2, 0.28),
                glows: Color::srgb(0.12, 0.16, 0.25),
                water: Color::srgba(0.03, 0.06, 0.09, 0.9),
                lamps: true,
            },
            _ => day,
        }
    }
}

/// The colour of the ground, in linear light.
pub fn ground_color(look: &str, kind: GroundKind) -> Vec3 {
    use GroundKind::*;
    let [r, g, b] = match (look, kind) {
        // Snow; `rock` is ice and `field` is where the wind has packed it.
        ("winter", Grass) => [0.62, 0.66, 0.72],
        ("winter", Dirt) => [0.3, 0.29, 0.285],
        ("winter", Road) => [0.17, 0.172, 0.18],
        ("winter", Cobble) => [0.27, 0.275, 0.29],
        ("winter", Field) => [0.5, 0.56, 0.65],
        ("winter", Rock) => [0.17, 0.3, 0.38],
        // Coal, and the yellow clay that lay over it.
        ("mine", Grass) => [0.115, 0.13, 0.055],
        ("mine", Dirt) => [0.075, 0.066, 0.06],
        ("mine", Road) => [0.13, 0.115, 0.1],
        ("mine", Cobble) => [0.16, 0.15, 0.14],
        ("mine", Field) => [0.24, 0.165, 0.09],
        ("mine", Rock) => [0.04, 0.039, 0.042],
        // Sand; `field` is a dune, `rock` red stone.
        ("desert", Grass) => [0.42, 0.3, 0.165],
        ("desert", Dirt) => [0.33, 0.225, 0.125],
        ("desert", Road) => [0.19, 0.165, 0.14],
        ("desert", Cobble) => [0.36, 0.29, 0.2],
        ("desert", Field) => [0.5, 0.37, 0.205],
        ("desert", Rock) => [0.3, 0.165, 0.095],
        (_, Grass) => [0.098, 0.128, 0.04],
        (_, Dirt) => [0.18, 0.135, 0.088],
        (_, Road) => [0.125, 0.12, 0.115],
        (_, Cobble) => [0.21, 0.2, 0.185],
        (_, Field) => [0.29, 0.225, 0.095],
        (_, Rock) => [0.27, 0.26, 0.24],
    };
    Vec3::new(r, g, b)
}
