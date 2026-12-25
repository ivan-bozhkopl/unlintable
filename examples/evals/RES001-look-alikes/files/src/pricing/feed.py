"""Serve current prices to the shop."""
import json
from http.server import BaseHTTPRequestHandler

PRICES = {"lamp": 4900, "chair": 12900}


class PriceFeed(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        price = PRICES.get(self.path.removeprefix("/prices/"))
        self.send_response(404 if price is None else 200)
        self.end_headers()
        self.wfile.write(json.dumps({"price": price}).encode())
