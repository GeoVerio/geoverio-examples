"""Run two local GeoVerio examples. Live traffic requires an explicit opt-in."""
import argparse
import json
import os
from http.client import HTTPSConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import ip_address
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

VERSION = "0.1.1"
ROOT = Path(__file__).parent
SAMPLES = [
    ("100 Main St", "Chico", "CA", "95928", 0.0925),
    ("100 Main St", "Example City", "TX", "75001", 0.0825),
]


def fetch(host, path, key):
    """Only call hosts fixed below. Never follow redirects with the bearer token."""
    connection = HTTPSConnection(host, timeout=8)
    try:
        connection.request("GET", path, headers={"Authorization": "Bearer " + key})
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError("Upstream request failed")
        return json.loads(response.read(1_000_000))
    finally:
        connection.close()


def lookup(route, value, key=None):
    if route == "/demo/address":
        if key:
            payload = fetch("autocomplete.geoverio.com", "/v1/autocomplete?" +
                            urlencode({"q": value}), key)
            rows = [(" ".join(filter(None, [r.get("house"), r.get("street")])),
                     r.get("city"), r.get("state"), r.get("zip"))
                    for r in payload["suggestions"]]
        else:
            rows = [r[:4] for r in SAMPLES if value.lower() in " ".join(r[:4]).lower()]
        return {"suggestions": [dict(address=a, city=c, state=s, zip=z)
                                for a, c, s, z in rows if all([a, c, s, z])][:4]}
    if route == "/demo/tax":
        if key:
            payload = fetch("tax.geoverio.com", "/v1/tax?" +
                            urlencode({"address": value}), key)
            rate = payload["rate"].get("total_rate") if payload["rate"]["status"] == "resolved" else None
        else:
            rate = next((r for a, c, s, z, r in SAMPLES
                         if value == f"{a}, {c}, {s} {z}"), None)
        if type(rate) not in (int, float) or not 0 <= rate <= 1:
            raise ValueError("Unresolved rate")
        return {"rate": rate}
    if route != "/demo/network":
        raise ValueError("Unknown operation")
    address = ip_address(value)
    if "%" in value or not address.is_global or address.is_multicast:
        raise ValueError("Enter a public IP")
    if key:
        data = fetch("ip.geoverio.com", "/v1/ip/" + str(address), key)
    else:
        if value not in ("8.8.8.8", "1.1.1.1"):
            raise ValueError("Unknown example")
        org, asn = ("Google LLC", 15169) if value == "8.8.8.8" else ("Cloudflare", 13335)
        data = {"ip": value, "network": {"org": org, "asn": asn},
                "location": {"scope": "anycast"}, "risk": {"level": "low"}}
    location = data.get("location") or {}
    network = data.get("network") or {}
    return {"ip": data["ip"], "operator": network.get("org"), "asn": network.get("asn"),
            "scope": location.get("scope"), "risk": (data.get("risk") or {}).get("level"),
            "city": None if location.get("scope") == "anycast" else location.get("city")}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Local demo queries may contain addresses.

    def reply(self, result, status=200, html=False):
        content = (result if html else json.dumps(result)).encode()
        self.send_response(status)
        self.send_header("Content-Type", ("text/html" if html else "application/json") + "; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            return self.reply({}, 403)
        if self.headers.get("Sec-Fetch-Site") not in (None, "same-origin", "none"):
            return self.reply({}, 403)
        route = urlsplit(self.path)
        pages = {"/": "checkout.html", "/network": "network.html"}
        if route.path in pages:
            view = (ROOT / pages[route.path]).read_text(encoding="utf8")
            label = "Live API · Uses project quota" if self.server.key else "Offline · Sample data"
            return self.reply(view.replace("{{mode}}", label), html=True)
        params = {"/demo/address": "q", "/demo/tax": "address", "/demo/network": "ip"}
        if route.path not in params:
            return self.reply({}, 404)
        if self.headers.get("X-Demo") != "1":
            return self.reply({}, 403)
        value = parse_qs(route.query).get(params[route.path], [""])[0].strip()
        if not 3 <= len(value) <= 300:
            return self.reply({}, 400)
        try:
            data = lookup(route.path, value, self.server.key)
        except ValueError:
            return self.reply({"error": "No usable result"}, 422)
        except Exception:
            return self.reply({"error": "Service unavailable"}, 502)
        self.reply(data)


def create(port=8376, key=None):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.key = key
    return server


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--live", action="store_true", help="Send billable requests using GEOVERIO_API_KEY")
    cli.add_argument("--port", type=int, default=8376)
    args = cli.parse_args()
    key = os.getenv("GEOVERIO_API_KEY", "").strip() if args.live else None
    if args.live and not key:
        cli.error("Set GEOVERIO_API_KEY in the server environment")
    with create(args.port, key) as app:
        print(f"Open http://127.0.0.1:{app.server_port}/", flush=True)
        app.serve_forever()
