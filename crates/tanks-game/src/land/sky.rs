//! The sky: a dome round the camera, with the sun, clouds and stars.

use bevy::{
    asset::embedded_asset,
    camera::visibility::NoFrustumCulling,
    image::{ImageAddressMode, ImageLoaderSettings, ImageSampler, ImageSamplerDescriptor},
    light::{NotShadowCaster, NotShadowReceiver},
    pbr::{ExtendedMaterial, MaterialExtension},
    prelude::*,
    render::render_resource::{AsBindGroup, ShaderType},
    shader::ShaderRef,
};

use super::Land;
use crate::{Screen, Step, camera::Eye};

/// Within what the camera draws.
const FAR: f32 = 2400.0;

type SkyMaterial = ExtendedMaterial<StandardMaterial, Air>;

#[derive(Asset, AsBindGroup, TypePath, Clone)]
struct Air {
    #[uniform(100)]
    look: AirLook,
    #[texture(101)]
    #[sampler(102)]
    clouds: Handle<Image>,
}

#[derive(Clone, Copy, ShaderType)]
struct AirLook {
    zenith: Vec4,
    /// The colour of the haze, and how much of the sky the clouds take.
    horizon: Vec4,
    /// Towards the sun, and how bright it is.
    sun: Vec4,
    /// Its colour, and whether there are stars.
    glow: Vec4,
}

impl MaterialExtension for Air {
    fn fragment_shader() -> ShaderRef {
        "embedded://tanks_game/land/sky.wesl".into()
    }
}

#[derive(Component)]
struct Dome;

pub fn plugin(app: &mut App) {
    embedded_asset!(app, "sky.wesl");
    app.add_plugins(MaterialPlugin::<SkyMaterial>::default())
        .add_systems(
            Update,
            follow.in_set(Step::Show).run_if(in_state(Screen::Battle)),
        );
}

fn follow(
    eye: Single<&Transform, (With<Eye>, Without<Dome>)>,
    mut domes: Query<&mut Transform, With<Dome>>,
) {
    for mut dome in &mut domes {
        dome.translation = eye.translation;
    }
}

pub fn spawn(world: &mut World, land: &Land) -> Vec<Entity> {
    let mood = &land.mood;
    let clouds = world
        .resource::<AssetServer>()
        .load_builder()
        .with_settings(|settings: &mut ImageLoaderSettings| {
            settings.is_srgb = false;
            settings.sampler = ImageSampler::Descriptor(ImageSamplerDescriptor {
                address_mode_u: ImageAddressMode::Repeat,
                address_mode_v: ImageAddressMode::Repeat,
                ..ImageSamplerDescriptor::linear()
            });
        })
        .load("ground/clouds.png");
    let rgb = |c: Color| c.to_linear().to_vec3();
    let air = mood.air();
    let look = AirLook {
        zenith: (rgb(mood.zenith) * air).extend(1.0),
        horizon: (rgb(mood.sky) * air).extend(mood.clouds),
        sun: land.sun.extend(mood.lux / 11_000.0),
        glow: rgb(mood.sun).extend(f32::from(mood.lamps)),
    };
    let material = world
        .resource_mut::<Assets<SkyMaterial>>()
        .add(SkyMaterial {
            base: StandardMaterial {
                unlit: true,
                fog_enabled: false,
                cull_mode: None,
                ..default()
            },
            extension: Air { look, clouds },
        });
    let ball = Sphere::new(FAR).mesh().ico(6).unwrap();
    let mesh = world.resource_mut::<Assets<Mesh>>().add(ball);
    let dome = (
        Dome,
        Mesh3d(mesh),
        MeshMaterial3d(material),
        NoFrustumCulling,
        NotShadowCaster,
        NotShadowReceiver,
    );
    vec![world.spawn(dome).id()]
}
