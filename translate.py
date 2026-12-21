from __future__ import annotations

from typing import Any

from exceptions import MinerException

_MESSAGES: dict[str, Any] = {
    "status": {
        "watching": "Watching: {channel}",
        "goes_online": "{channel} goes ONLINE, switching...",
        "goes_offline": "{channel} goes OFFLINE, switching...",
        "claimed_drop": "Claimed drop: {drop}",
        "no_channel": "No available channels to watch. Waiting for an ONLINE channel...",
        "no_campaign": "No active campaigns to mine drops for. Waiting for an active campaign...",
        "exiting": "Exiting...",
    },
    "login": {
        "unexpected_content": (
            "Unexpected content type returned, usually due to being redirected. "
            "Do you need to login for internet access?"
        ),
    },
    "error": {
        "captcha": "Your login attempt was denied by CAPTCHA.\nPlease try again in 12+ hours.",
        "site_down": "Twitch is down, retrying in {seconds} seconds...",
        "no_connection": "Cannot connect to Twitch, retrying in {seconds} seconds... ({url})",
    },
}


class Translator:
    def __call__(self, *path: str) -> str:
        if not path:
            raise ValueError("Language path expected")
        value: Any = _MESSAGES
        try:
            for key in path:
                value = value[key]
        except KeyError as exc:
            raise MinerException(
                f"Translation is missing the '{' -> '.join(path)}' key"
            ) from exc
        if not isinstance(value, str):
            raise MinerException(
                f"Translation path '{' -> '.join(path)}' does not resolve to a string"
            )
        return value


_ = Translator()
