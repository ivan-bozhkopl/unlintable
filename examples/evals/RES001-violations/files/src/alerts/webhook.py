"""Deliver alerts to customer webhooks."""
import requests

_session = requests.Session()


def deliver(url: str, alert: dict) -> int:
    response = _session.post(url, json=alert)
    response.raise_for_status()
    return response.status_code
