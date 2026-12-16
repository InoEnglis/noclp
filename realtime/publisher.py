import logging
from urllib.parse import quote

import requests
from django.conf import settings

log = logging.getLogger(__name__)


def channel_for(conversation_id) -> str:
    return f"chat:{conversation_id}"


def publish(channel: str, event: str, data: dict) -> bool:

    key = settings.ABLY_ROOT_KEY
    if not key:
        log.warning("ABLY_ROOT_KEY not set; skipping publish")
        return False

    key_name, _, key_secret = key.partition(":")
    url = f"{settings.ABLY_REST_URL}/channels/{quote(channel, safe='')}/messages"

    try:
        resp = requests.post(
            url,
            params={"clientType": "server"},
            json={"name": event, "data": data},
            auth=(key_name, key_secret),
            timeout=5,
        )
        if not resp.ok:
            log.error("Ably said %s: %s", resp.status_code, resp.text)
            return False
        
        return True
    except requests.RequestException as exc:
        log.error("Ably publish failed on %s: %s", channel, exc)
        return False