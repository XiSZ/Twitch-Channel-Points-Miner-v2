from textwrap import dedent

from TwitchChannelPointsMiner.classes.Settings import Events
from TwitchChannelPointsMiner.utils import send_notification


class Discord(object):
    __slots__ = ["webhook_api", "events"]

    def __init__(self, webhook_api: str, events: list):
        self.webhook_api = webhook_api
        self.events = [str(e) for e in events]

    def send(self, message: str, event: Events) -> None:
        if str(event) in self.events:
            send_notification(
                "post",
                self.webhook_api,
                json={
                    "content": dedent(message),
                    "username": "XiSZ TTV Bot",
                    "avatar_url": (
                        "https://avatars.githubusercontent.com/u/40718990"
                    ),
                    # Chat text ends up here: never let it ping anyone.
                    "allowed_mentions": {"parse": []},
                },
                timeout=10,
            )
