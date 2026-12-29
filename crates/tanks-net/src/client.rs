//! A client's connection to a server.

use std::{
    net::{SocketAddr, ToSocketAddrs, UdpSocket},
    time::{Duration, SystemTime, UNIX_EPOCH},
};

use renet::RenetClient;
use renet_netcode::{ClientAuthentication, NetcodeClientTransport};

use crate::protocol::{
    ClientMsg, DEFAULT_PORT, InputMsg, PROTOCOL, QUICK, SURE, ServerMsg, Snapshot, channels, pack,
    unpack,
};

pub struct Client {
    link: RenetClient,
    transport: NetcodeClientTransport,
    hello: Option<ClientMsg>,
}

/// What arrived since the last update.
#[derive(Default)]
pub struct Received {
    pub messages: Vec<ServerMsg>,
    /// Oldest first.
    pub snapshots: Vec<Snapshot>,
}

pub(crate) fn now() -> Duration {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
}

/// Reads "host", "host:port" or an address.
pub fn resolve(server: &str) -> Result<SocketAddr, String> {
    let server = server.trim();
    let found = server
        .to_socket_addrs()
        .or_else(|_| (server, DEFAULT_PORT).to_socket_addrs());
    let mut all = found.map_err(|_| format!("There is no server called \"{server}\"."))?;
    // Servers listen on IPv4 only.
    all.find(SocketAddr::is_ipv4)
        .ok_or_else(|| format!("\"{server}\" has no IPv4 address."))
}

impl Client {
    pub fn connect(server: &str, name: &str, password: &str) -> Result<Self, String> {
        let server_addr = resolve(server)?;
        let socket = UdpSocket::bind("0.0.0.0:0").map_err(|e| e.to_string())?;
        let port = socket.local_addr().map_or(0, |a| a.port()) as u64;
        // Unique enough: the time in nanoseconds with the local port mixed in.
        let client_id = now().as_nanos() as u64 ^ (port << 48);
        let how = ClientAuthentication::Unsecure {
            protocol_id: PROTOCOL,
            client_id,
            server_addr,
            user_data: None,
        };
        let transport =
            NetcodeClientTransport::new(now(), how, socket).map_err(|e| e.to_string())?;
        let hello = ClientMsg::Hello {
            name: name.into(),
            password: password.into(),
        };
        Ok(Self {
            link: RenetClient::new(channels()),
            transport,
            hello: Some(hello),
        })
    }

    pub fn connected(&self) -> bool {
        self.link.is_connected()
    }

    /// Exchanges packets. An error means that the connection is gone.
    pub fn update(&mut self, dt: Duration) -> Result<Received, String> {
        self.link.update(dt);
        let result = self.transport.update(dt, &mut self.link);
        let mut got = Received::default();
        while let Some(bytes) = self.link.receive_message(SURE) {
            got.messages.extend(unpack(&bytes));
        }
        while let Some(bytes) = self.link.receive_message(QUICK) {
            got.snapshots.extend(unpack::<Snapshot>(&bytes));
        }
        got.snapshots.sort_by_key(|s| s.tick);
        if !got.messages.is_empty() {
            return Ok(got);
        }
        if result.is_err() || self.link.is_disconnected() {
            let why = match self.transport.disconnect_reason() {
                Some(why) => format!("The connection ended: {why}."),
                None => "The connection to the server ended.".into(),
            };
            return Err(why);
        }
        if self.link.is_connected()
            && let Some(hello) = self.hello.take()
        {
            self.send(&hello);
        }
        Ok(got)
    }

    pub fn send(&mut self, message: &ClientMsg) {
        self.link.send_message(SURE, pack(message));
    }

    /// The latest inputs, in order; those the server already has do not matter.
    pub fn send_inputs(&mut self, messages: &[InputMsg]) {
        self.link.send_message(QUICK, pack(&messages));
    }

    /// Sends what was queued since the last call.
    pub fn flush(&mut self) {
        // A failure shows as a lost connection in the next update.
        let _ = self.transport.send_packets(&mut self.link);
    }

    /// Milliseconds to the server and back.
    pub fn ping(&self) -> u32 {
        (self.link.rtt() * 1000.0) as u32
    }
}

impl Drop for Client {
    fn drop(&mut self) {
        self.transport.disconnect();
    }
}
