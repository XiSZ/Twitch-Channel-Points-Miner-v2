import logging
from textwrap import dedent
from urllib.parse import quote

from TwitchChannelPointsMiner.classes.Settings import Events
from TwitchChannelPointsMiner.utils import send_notification


class Matrix(object):
    __slots__ = ["access_token", "homeserver", "room_id", "events"]

    def __init__(
        self,
        username: str,
        password: str,
        homeserver: str,
        room_id: str,
        events: list,
    ):
        self.homeserver = homeserver
        self.room_id = quote(room_id)
        self.events = [str(e) for e in events]

        response = send_notification(
            "post",
            f"https://{self.homeserver}/_matrix/client/r0/login",
            json={"user": username, "password": password, "type": "m.login.password"},
        )
        try:
            body = {} if response is None else response.json()
        except ValueError:
            body = {}

        self.access_token = body.get("access_token")

        if not self.access_token:
            logging.getLogger(__name__).info(
                "Matrix login failed. Notifications will not be sent."
            )

    def send(self, message: str, event: Events) -> None:
        if str(event) in self.events:
            send_notification(
                "post",
                f"https://{self.homeserver}/_matrix/client/r0/rooms/{self.room_id}/send/m.room.message",
                headers={"Authorization": f"Bearer {self.access_token}"},
                json={"body": dedent(message), "msgtype": "m.text"},
            )
