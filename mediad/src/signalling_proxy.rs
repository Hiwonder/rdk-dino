//! WebSocket signalling proxy in front of `webrtcsink`'s built-in signalling server.
//!
//! Modern browsers (Chrome, Edge, Safari, mobile WebViews) hide local LAN/AP IP addresses behind
//! mDNS `.local` hostnames in WebRTC ICE candidates (`<uuid>.local`) unless the user manually
//! disables `#enable-webrtc-hide-local-ips-with-mdns`. On an offline AP hotspot (`192.168.149.1`)
//! or a board without `avahi-daemon`/`libnss-mdns`, GStreamer `libnice` cannot resolve those
//! `.local` candidates, leaving ICE stuck in `Checking` until timeout.
//!
//! Because this proxy terminates the client's TCP/WebSocket connection directly on `--host:--port`,
//! it knows the peer's real IP address from `TcpListener::accept()` and transparently rewrites any
//! `.local` ICE candidate host sent by that client to its real IP before forwarding to
//! `webrtcsink`'s loopback signalling server.

use std::net::{IpAddr, SocketAddr, TcpListener as StdTcpListener};
use std::time::Duration;

use anyhow::{Context, Result};
use futures_util::{SinkExt, StreamExt};
use tokio::net::{TcpListener, TcpStream};
use tokio_tungstenite::tungstenite::Message;

/// Reserve an unused ephemeral loopback port for `webrtcsink`'s internal signalling server.
pub fn pick_local_port(external_port: u32) -> Result<u16> {
    let listener = StdTcpListener::bind("127.0.0.1:0")
        .context("failed to reserve a loopback port for internal signalling")?;
    let port = listener
        .local_addr()
        .context("failed to read reserved loopback port")?
        .port();
    if u32::from(port) == external_port {
        let listener2 = StdTcpListener::bind("127.0.0.1:0")
            .context("failed to reserve a second loopback port for internal signalling")?;
        return Ok(listener2
            .local_addr()
            .context("failed to read second reserved loopback port")?
            .port());
    }
    Ok(port)
}

/// Bind the public WebSocket signalling proxy listener on `host:port`.
pub async fn bind(host: &str, port: u16) -> Result<TcpListener> {
    let addr: SocketAddr = format!("{host}:{port}")
        .parse()
        .with_context(|| format!("invalid signalling proxy bind address {host}:{port}"))?;
    TcpListener::bind(addr)
        .await
        .with_context(|| format!("failed to bind signalling proxy on {addr}"))
}

/// Accept client WebSocket connections on `listener` and proxy them to `ws://127.0.0.1:{upstream_port}`,
/// rewriting `.local` mDNS ICE candidates to each client's real IP address.
pub async fn serve(listener: TcpListener, upstream_port: u16) {
    let upstream_url = format!("ws://127.0.0.1:{upstream_port}");
    loop {
        let (stream, peer_addr) = match listener.accept().await {
            Ok(pair) => pair,
            Err(error) => {
                tracing::warn!(%error, "signalling proxy accept failed");
                tokio::time::sleep(Duration::from_millis(100)).await;
                continue;
            }
        };
        let url = upstream_url.clone();
        tokio::spawn(async move {
            if let Err(error) = handle_client(stream, peer_addr, &url).await {
                tracing::debug!(peer = %peer_addr, %error, "signalling proxy session ended");
            }
        });
    }
}

fn normalize_peer_ip(addr: SocketAddr) -> Option<IpAddr> {
    let ip = match addr.ip() {
        IpAddr::V6(v6) => match v6.to_ipv4_mapped() {
            Some(v4) => IpAddr::V4(v4),
            None => IpAddr::V6(v6),
        },
        IpAddr::V4(v4) => IpAddr::V4(v4),
    };
    if ip.is_loopback() {
        None
    } else {
        Some(ip)
    }
}

async fn connect_upstream_with_retry(
    upstream_url: &str,
) -> Result<tokio_tungstenite::WebSocketStream<tokio_tungstenite::MaybeTlsStream<TcpStream>>> {
    let mut last_err = None;
    for _ in 0..40 {
        match tokio_tungstenite::connect_async(upstream_url).await {
            Ok((ws, _)) => return Ok(ws),
            Err(err) => {
                last_err = Some(err);
                tokio::time::sleep(Duration::from_millis(50)).await;
            }
        }
    }
    Err(anyhow::anyhow!(
        "failed to connect to internal signalling server {upstream_url}: {}",
        last_err.map(|e| e.to_string()).unwrap_or_default()
    ))
}

async fn handle_client(
    stream: TcpStream,
    peer_addr: SocketAddr,
    upstream_url: &str,
) -> Result<()> {
    let _ = stream.set_nodelay(true);
    let peer_ip = normalize_peer_ip(peer_addr);

    let client_ws = tokio_tungstenite::accept_async(stream)
        .await
        .with_context(|| format!("WebSocket handshake failed for {peer_addr}"))?;
    let upstream_ws = connect_upstream_with_retry(upstream_url).await?;

    let (mut client_tx, mut client_rx) = client_ws.split();
    let (mut upstream_tx, mut upstream_rx) = upstream_ws.split();

    let mut rewritten_logged = false;

    loop {
        tokio::select! {
            msg = client_rx.next() => {
                let Some(msg) = msg else {
                    let _ = upstream_tx.close().await;
                    break;
                };
                let msg = msg?;
                let out = match (&msg, peer_ip) {
                    (Message::Text(text), Some(ip)) => {
                        if let Some(rewritten) = rewrite_client_message(text.as_str(), ip) {
                            if !rewritten_logged {
                                tracing::info!(
                                    peer = %ip,
                                    "rewrote .local mDNS ICE candidate to WebSocket peer IP"
                                );
                                rewritten_logged = true;
                            }
                            Message::text(rewritten)
                        } else {
                            msg
                        }
                    }
                    _ => msg,
                };
                let is_close = matches!(out, Message::Close(_));
                upstream_tx.send(out).await?;
                if is_close {
                    break;
                }
            }
            msg = upstream_rx.next() => {
                let Some(msg) = msg else {
                    let _ = client_tx.close().await;
                    break;
                };
                let msg = msg?;
                let is_close = matches!(msg, Message::Close(_));
                client_tx.send(msg).await?;
                if is_close {
                    break;
                }
            }
        }
    }

    Ok(())
}

fn is_mdns_local_host(host: &str) -> bool {
    let trimmed = host.strip_suffix('.').unwrap_or(host);
    trimmed.len() > 6 && trimmed[trimmed.len() - 6..].eq_ignore_ascii_case(".local")
}

/// Rewrite the `<connection-address>` (field index 4) in a single ICE candidate line
/// if it ends with `.local`.
///
/// Format: `[a=]candidate:<foundation> <component> <protocol> <priority> <ip-or-host> <port> typ ...`
pub fn rewrite_candidate_line(line: &str, peer_ip: IpAddr) -> Option<String> {
    let has_cr = line.ends_with('\r');
    let body = line.strip_suffix('\r').unwrap_or(line);

    if !(body.starts_with("candidate:") || body.starts_with("a=candidate:")) {
        return None;
    }

    let bytes = body.as_bytes();
    let mut idx = 0usize;
    let mut field_no = 0usize;

    while idx < bytes.len() {
        while idx < bytes.len() && bytes[idx] == b' ' {
            idx += 1;
        }
        let start = idx;
        while idx < bytes.len() && bytes[idx] != b' ' {
            idx += 1;
        }
        let end = idx;
        if start == end {
            break;
        }
        if field_no == 4 {
            let host = &body[start..end];
            if !is_mdns_local_host(host) {
                return None;
            }
            let ip_str = peer_ip.to_string();
            let mut out = String::with_capacity(body.len() + ip_str.len() + 1);
            out.push_str(&body[..start]);
            out.push_str(&ip_str);
            out.push_str(&body[end..]);
            if has_cr {
                out.push('\r');
            }
            return Some(out);
        }
        field_no += 1;
    }

    None
}

/// Rewrite any `.local` mDNS ICE candidates inside a client→server signalling JSON message.
/// Returns `None` if no rewrite was needed (fast-path for the common case).
pub fn rewrite_client_message(text: &str, peer_ip: IpAddr) -> Option<String> {
    // Fast case-insensitive check to avoid JSON parsing on every normal signalling frame.
    if !text.as_bytes().windows(6).any(|w| w.eq_ignore_ascii_case(b".local")) {
        return None;
    }

    let mut value: serde_json::Value = serde_json::from_str(text).ok()?;
    if value.get("type").and_then(|v| v.as_str()) != Some("peer") {
        return None;
    }

    let mut changed = false;

    // Case 1: Trickle ICE candidate message: {"type":"peer","sessionId":"...","ice":{"candidate":"..."}}
    if let Some(cand) = value
        .pointer("/ice/candidate")
        .and_then(|v| v.as_str())
        .map(str::to_owned)
    {
        if let Some(new_cand) = rewrite_candidate_line(&cand, peer_ip) {
            if let Some(slot) = value.pointer_mut("/ice/candidate") {
                *slot = serde_json::Value::String(new_cand);
                changed = true;
            }
        }
    }

    // Case 2: Non-trickle / embedded candidates inside SDP body: {"type":"peer","sdp":{"sdp":"..."}}
    if let Some(sdp) = value
        .pointer("/sdp/sdp")
        .and_then(|v| v.as_str())
        .map(str::to_owned)
    {
        let mut sdp_changed = false;
        let mut rebuilt = String::with_capacity(sdp.len());
        for (i, line) in sdp.split('\n').enumerate() {
            if i > 0 {
                rebuilt.push('\n');
            }
            if let Some(new_line) = rewrite_candidate_line(line, peer_ip) {
                rebuilt.push_str(&new_line);
                sdp_changed = true;
            } else {
                rebuilt.push_str(line);
            }
        }
        if sdp_changed {
            if let Some(slot) = value.pointer_mut("/sdp/sdp") {
                *slot = serde_json::Value::String(rebuilt);
                changed = true;
            }
        }
    }

    if changed {
        serde_json::to_string(&value).ok()
    } else {
        None
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::net::Ipv4Addr;

    #[test]
    fn rewrites_trickle_mdns_candidate() {
        let msg = r#"{"type":"peer","sessionId":"e73a","ice":{"candidate":"candidate:4023511682 1 udp 2113937151 d1650e34-9be1-4776-a427-ddf2e2cdad51.local 49989 typ host generation 0 ufrag rJJw network-cost 999","sdpMLineIndex":0}}"#;
        let ip = IpAddr::V4(Ipv4Addr::new(192, 168, 149, 221));
        let rewritten = rewrite_client_message(msg, ip).expect("should rewrite .local");
        let parsed: serde_json::Value = serde_json::from_str(&rewritten).unwrap();
        assert_eq!(
            parsed["ice"]["candidate"].as_str().unwrap(),
            "candidate:4023511682 1 udp 2113937151 192.168.149.221 49989 typ host generation 0 ufrag rJJw network-cost 999"
        );
    }

    #[test]
    fn leaves_ipv4_candidate_untouched() {
        let msg = r#"{"type":"peer","sessionId":"0d0c","ice":{"candidate":"candidate:2205599045 1 udp 2113937151 192.168.149.209 59966 typ host generation 0 ufrag CX/n network-cost 999","sdpMLineIndex":0}}"#;
        let ip = IpAddr::V4(Ipv4Addr::new(192, 168, 149, 209));
        assert!(rewrite_client_message(msg, ip).is_none());
    }

    #[test]
    fn rewrites_sdp_embedded_mdns_candidate() {
        let msg = r#"{"type":"peer","sessionId":"abc","sdp":{"type":"answer","sdp":"v=0\r\na=candidate:1 1 udp 2113937151 abcdef12-3456.local 51234 typ host\r\n"}}"#;
        let ip = IpAddr::V4(Ipv4Addr::new(192, 168, 32, 88));
        let rewritten = rewrite_client_message(msg, ip).expect("should rewrite SDP candidate");
        let parsed: serde_json::Value = serde_json::from_str(&rewritten).unwrap();
        assert_eq!(
            parsed["sdp"]["sdp"].as_str().unwrap(),
            "v=0\r\na=candidate:1 1 udp 2113937151 192.168.32.88 51234 typ host\r\n"
        );
    }

    #[test]
    fn ignores_non_peer_and_empty_candidate() {
        let ip = IpAddr::V4(Ipv4Addr::new(192, 168, 149, 221));
        assert!(rewrite_client_message(r#"{"type":"list"}"#, ip).is_none());
        assert!(rewrite_client_message(
            r#"{"type":"peer","sessionId":"x","ice":{"candidate":"","sdpMLineIndex":0}}"#,
            ip
        )
        .is_none());
    }
}
