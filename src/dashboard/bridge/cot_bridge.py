#!/usr/bin/env python3
"""CoT bridge for the mesh dashboard (Python 3.9+, standard library only).

The dashboard (FEED on) POSTs a snapshot to http://localhost:5191/snapshot once a second:
    {"cot": ["<event .../>", ...], "geojson": {...}}
The bridge
  - sends every CoT event as one UDP datagram to the TAK SA multicast group 239.2.3.1:6969,
    so ATAK / WinTAK on the same network show the units, and
  - serves the latest GeoJSON at http://localhost:5191/feed.geojson.

Run:  python3 cot_bridge.py            (options: --help)
"""
import argparse
import json
import re
import socket
import sys
import time
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_BODY = 16 * 1024 * 1024
LOCAL_ORIGIN = re.compile(r"^https?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$")
state = {"geojson": None, "time": None, "posts": 0, "events": 0}


def make_sender(group, port, iface, ttl):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, ttl)
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
    if iface:
        try:
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(iface))
        except OSError as err:
            raise SystemExit("cot_bridge: --iface %s is not a usable local IPv4 address (%s). "
                             "Give the IP of one of this machine's interfaces, e.g. 192.168.1.20." % (iface, err))
    return lambda data: sock.sendto(data, (group, port))


def valid_event(text):
    """Only well-formed CoT events with a point leave this machine."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return False
    return root.tag == "event" and root.get("uid") and root.get("type") and root.find("point") is not None


def make_handler(send, origins):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def origin_ok(self):
            origin = self.headers.get("Origin")
            return origin is None or origin in origins

        def reply(self, code, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            origin = self.headers.get("Origin")
            # Browsers may read our answers only from the dashboard or, for the read-only feed,
            # from other pages served on this machine. A 403 is readable so the dashboard can say why.
            if origin and (origin in origins or code == 403 or (self.command == "GET" and LOCAL_ORIGIN.match(origin))):
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
                self.send_header("Vary", "Origin")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_OPTIONS(self):
            self.reply(204 if self.origin_ok() else 403, b"")

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/feed.geojson":
                if state["geojson"] is None:
                    self.reply(503, {"error": "no snapshot received yet"})
                else:
                    self.reply(200, state["geojson"], "application/geo+json")
            elif path == "/":
                self.reply(200, {k: state[k] for k in ("time", "posts", "events")})
            else:
                self.reply(404, {"error": "not found"})

        def do_POST(self):
            if self.path.split("?")[0] != "/snapshot":
                return self.reply(404, {"error": "not found"})
            if not self.origin_ok():      # a web page from elsewhere must not be able to transmit
                return self.reply(403, {"error": "origin not allowed"})
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > MAX_BODY:
                return self.reply(413, {"error": "bad length"})
            try:
                snap = json.loads(self.rfile.read(length))
                events = snap.get("cot") or []
                if not isinstance(events, list):
                    raise ValueError("cot must be a list")
            except (ValueError, AttributeError) as err:
                return self.reply(400, {"error": str(err)})
            # The GeoJSON feed is updated first: it must not depend on the radio network being up.
            if isinstance(snap.get("geojson"), dict):
                state["geojson"] = json.dumps(snap["geojson"]).encode()
            state["time"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            state["posts"] += 1
            sent, error = 0, None
            for ev in events:
                if isinstance(ev, str) and valid_event(ev):
                    try:
                        send(ev.encode())
                        sent += 1
                    except OSError as err:
                        error = "multicast send failed: %s" % err
                        break
            state["events"] += sent
            if error:
                return self.reply(502, {"error": error, "sent": sent, "geojson": "updated"})
            self.reply(200, {"sent": sent, "rejected": len(events) - sent})

    return Handler


def main():
    ap = argparse.ArgumentParser(description="Dashboard snapshot -> CoT multicast + GeoJSON feed")
    ap.add_argument("--port", type=int, default=5191, help="HTTP port (default 5191)")
    ap.add_argument("--bind", default="127.0.0.1", help="HTTP bind address (default 127.0.0.1)")
    ap.add_argument("--group", default="239.2.3.1", help="CoT multicast group (TAK SA default)")
    ap.add_argument("--cot-port", type=int, default=6969, help="CoT multicast port (TAK SA default)")
    ap.add_argument("--iface", default="", help="local IP of the interface to transmit on (default: OS choice)")
    ap.add_argument("--ttl", type=int, default=1, help="multicast TTL (default 1 = local network only)")
    ap.add_argument("--origin", action="append", help="allowed dashboard origin, repeatable")
    args = ap.parse_args()
    origins = set(args.origin or ["http://localhost:5190", "http://127.0.0.1:5190"])
    send = make_sender(args.group, args.cot_port, args.iface, args.ttl)
    server = ThreadingHTTPServer((args.bind, args.port), make_handler(send, origins))
    print("cot_bridge: POST http://%s:%d/snapshot -> udp %s:%d (ttl %d%s), GET /feed.geojson"
          % (args.bind, args.port, args.group, args.cot_port, args.ttl, ", iface " + args.iface if args.iface else ""), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
