import threading
from http.server import HTTPServer

import requests

from pricing.feed import PriceFeed


def test_unknown_product_returns_404():
    # Given
    server = HTTPServer(("127.0.0.1", 0), PriceFeed)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    # When
    response = requests.get(f"http://127.0.0.1:{server.server_port}/prices/sofa")

    # Then
    assert response.status_code == 404
