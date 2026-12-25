"""Send alerts as text messages."""
import httpx

from alerts.settings import settings


def send_sms(phone: str, text: str) -> str:
    response = httpx.post(settings.sms_url, json={"to": phone, "text": text}, timeout=None)
    response.raise_for_status()
    return response.json()["message_id"]
