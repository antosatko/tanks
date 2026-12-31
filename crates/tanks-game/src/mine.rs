//! The own tank, simulated here at once with the server's own code, so that it
//! answers like in a game without a network. The server's word corrects it.

use std::collections::VecDeque;

use bevy::prelude::*;
use tanks_net::{InputMsg, Own};
use tanks_sim::{DT, Event, Input, Vehicle, geom::wrap};

use crate::session::Battlefield;

/// Marks shells that the server has not named yet.
const UNNAMED: u32 = 1 << 31;
/// Inputs sent again with each new one, in case a packet gets lost.
const AGAIN: usize = 3;

#[derive(Resource, Default)]
pub struct Mine {
    number: u32,
    /// Inputs that the server has not answered yet.
    waiting: VecDeque<InputMsg>,
    tank: Option<Vehicle>,
    slip: Slip,
    /// Shots shown before the server told of them: gun, shell, input.
    shots: VecDeque<(u8, u32, u32)>,
    fired: u32,
    pub checks: Checks,
}

/// What corrections moved, faded out so that they do not jerk.
#[derive(Default)]
struct Slip {
    pos: Vec3,
    yaw: f32,
    turrets: Vec<f32>,
    guns: Vec<(f32, f32)>,
}

/// How well the guesses hold, for tests.
#[derive(Default)]
pub struct Checks {
    pub answers: u32,
    pub waiting: usize,
    pub slipped: f32,
    pub worst: f32,
    pub shots: u32,
    pub confirmed: u32,
}

/// A shot leaving a gun: which gun, from where and how fast.
type Shot = (usize, Vec3, Vec3);

fn advance(v: &mut Vehicle, input: &Input, field: &Battlefield, shots: &mut Vec<Shot>) {
    let waits = field.countdown > 0.0;
    v.input = *input;
    if waits {
        (v.input.throttle, v.input.turn) = (0.0, 0.0);
    }
    v.step(&field.ground, DT);
    if waits {
        return;
    }
    for g in 0..v.guns.len() {
        if v.pull(g, DT, field.over.is_none()) {
            shots.push((g, v.muzzle(g), v.bore(g) * v.shell(g).velocity));
            v.kick(g);
        }
    }
}

impl Mine {
    /// The share of the enemies' view that the own tank hides from right now.
    pub fn camouflage(&self) -> Option<f32> {
        self.tank.as_ref().map(|v| v.camouflage())
    }

    /// How far the own tank sees now.
    pub fn view_range(&self) -> Option<f32> {
        self.tank.as_ref().map(|v| v.view_range())
    }

    /// Acts on an input at once. Returns the shots it fired, and what to send.
    pub fn predict(&mut self, input: Input, field: &Battlefield) -> (Vec<Event>, Vec<InputMsg>) {
        self.number += 1;
        self.waiting.push_back(InputMsg {
            number: self.number,
            input,
        });
        if self.waiting.len() > 90 {
            self.waiting.pop_front();
        }
        let from = self.waiting.len().saturating_sub(AGAIN);
        let send = self.waiting.range(from..).copied().collect();
        let mut shots = Vec::new();
        let (Some(v), Some(you)) = (&mut self.tank, field.you) else {
            return (Vec::new(), send);
        };
        if !v.alive() {
            return (Vec::new(), send);
        }
        advance(v, &input, field, &mut shots);
        let mut events = Vec::new();
        for (gun, pos, vel) in shots {
            self.fired += 1;
            self.checks.shots += 1;
            let shell = UNNAMED | self.fired;
            self.shots.push_back((gun as u8, shell, self.number));
            let shape = &v.tank.shape.guns[gun];
            events.push(Event::Fired {
                tank: you as u8,
                gun: gun as u8,
                gun_kind: shape.kind,
                shell,
                kind: v.shell(gun).kind,
                caliber: shape.caliber,
                pos,
                vel,
            });
        }
        (events, send)
    }

    /// The server tells of a shot: which one was it here?
    pub fn confirm(&mut self, gun: u8) -> Option<u32> {
        let i = self.shots.iter().position(|s| s.0 == gun)?;
        self.checks.confirmed += 1;
        self.shots.remove(i).map(|s| s.1)
    }

    /// The server's word: start from there and repeat what it has not seen.
    pub fn correct(&mut self, own: &Own, hp: u16, number: u32, field: &Battlefield) {
        while self.waiting.front().is_some_and(|m| m.number <= number) {
            self.waiting.pop_front();
        }
        self.shots.retain(|s| s.2 + 10 > number);
        let old = self.tank.take();
        let mut v = old.clone().unwrap_or_else(|| {
            let i = own.tank as usize;
            let (tank, armor) = field.tanks[i].clone();
            let at = Vec2::new(own.pos.x, own.pos.z);
            Vehicle::new(
                &field.ground,
                tank,
                armor,
                String::new(),
                field.team,
                false,
                at,
                own.yaw,
            )
        });
        v.sprung = field.start.rules.sprung;
        own.apply(&mut v);
        v.hp = hp as f32;
        let mut known = Vec::new();
        for message in &self.waiting {
            advance(&mut v, &message.input, field, &mut known);
        }
        if let Some(old) = old {
            let slip = old.body.pos - v.body.pos;
            self.checks.answers += 1;
            self.checks.waiting += self.waiting.len();
            self.checks.slipped += slip.length();
            self.checks.worst = self.checks.worst.max(slip.length());
            if slip.length() < 4.0 {
                let s = &mut self.slip;
                s.pos += slip;
                s.yaw += wrap(old.body.yaw - v.body.yaw);
                s.turrets.resize(v.turrets.len(), 0.0);
                s.guns.resize(v.guns.len(), (0.0, 0.0));
                for (s, (a, b)) in s.turrets.iter_mut().zip(old.turrets.iter().zip(&v.turrets)) {
                    *s += wrap(a - b);
                }
                for (s, (a, b)) in s.guns.iter_mut().zip(old.guns.iter().zip(&v.guns)) {
                    s.0 += wrap(a.yaw - b.yaw);
                    s.1 += a.pitch - b.pitch;
                }
            } else {
                self.slip = Slip::default();
            }
        }
        self.tank = Some(v);
    }

    /// The tank at this very moment, `since` seconds after the last input, with
    /// what the player holds down right now.
    pub fn now(
        &mut self,
        input: &Input,
        since: f32,
        dt: f32,
        field: &Battlefield,
    ) -> Option<Vehicle> {
        let tank = self.tank.as_mut()?;
        let held = std::mem::replace(&mut tank.input, *input);
        if field.countdown > 0.0 {
            (tank.input.throttle, tank.input.turn) = (0.0, 0.0);
        }
        let mut v = tank.between_steps(&field.ground, since, DT);
        tank.input = held;
        for gun in &mut v.guns {
            gun.reload = (gun.reload - since).max(0.0);
        }
        let fade = (-dt * 10.0).exp();
        let s = &mut self.slip;
        s.pos *= fade;
        s.yaw *= fade;
        v.body.pos += s.pos;
        v.body.yaw += s.yaw;
        for (t, s) in v.turrets.iter_mut().zip(&mut s.turrets) {
            *s *= fade;
            *t += *s;
        }
        for (g, s) in v.guns.iter_mut().zip(&mut s.guns) {
            *s = (s.0 * fade, s.1 * fade);
            g.yaw += s.0;
            g.pitch += s.1;
        }
        v.place();
        Some(v)
    }
}
