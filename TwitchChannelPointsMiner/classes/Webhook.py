from TwitchChannelPointsMiner.classes.Settings import Events
from TwitchChannelPointsMiner.utils import send_notification


class Webhook(object):
    __slots__ = ["endpoint", "method", "events"]

    def __init__(self, endpoint: str, method: str, events: list):
        self.endpoint = endpoint
        self.method = method
        self.events = [str(e) for e in events]

    def send(self, message: str, event: Events) -> None:
        if str(event) in self.events:
            method = self.method.lower()
            if method not in ("get", "post"):
                raise ValueError("Invalid method, use POST or GET")
            # params= encodes chat text, so it cannot add parameters or be cut at "#"
            send_notification(
                method,
                self.endpoint,
                params={"event_name": str(event), "message": message},
            )
