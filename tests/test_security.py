"""One test per weakness that was fixed. No network, no real secrets."""

import json
import logging
import os
import pickle
import re
import ssl
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import requests
from flask import Flask

from TwitchChannelPointsMiner import constants, utils
from TwitchChannelPointsMiner.classes import AnalyticsServer
from TwitchChannelPointsMiner.classes.Chat import ClientIRC
from TwitchChannelPointsMiner.classes.Discord import Discord
from TwitchChannelPointsMiner.classes.Matrix import Matrix
from TwitchChannelPointsMiner.classes.Settings import Events, Settings
from TwitchChannelPointsMiner.classes.Twitch import Twitch
from TwitchChannelPointsMiner.classes.TwitchWebSocket import TwitchWebSocket
from TwitchChannelPointsMiner.classes.Webhook import Webhook

ROOT = Path(__file__).resolve().parent.parent
EVENT = Events.DROP_STATUS


class IrcTest(unittest.TestCase):
    def test_login_token_only_travels_over_tls(self):
        client = ClientIRC("me", "FAKETOKEN", "somechannel")
        self.assertEqual(client.servers.peek().port, 6697)
        wrapper = client._SingleServerIRCBot__connect_params["connect_factory"].wrapper
        context = wrapper.func.__self__
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)
        self.assertEqual(wrapper.keywords["server_hostname"], constants.IRC)


class NotificationTest(unittest.TestCase):
    def test_failure_does_not_log_the_secret_address(self):
        error = requests.exceptions.ConnectionError("url: /botSECRET/sendMessage")
        with mock.patch("requests.request", side_effect=error):
            with self.assertLogs(utils.logger, logging.ERROR) as logs:
                Discord("https://x/SECRET", [EVENT]).send("hi", EVENT)
        self.assertNotIn("SECRET", "".join(logs.output))

    def test_discord_cannot_be_made_to_ping(self):
        with mock.patch("requests.request") as request:
            Discord("https://x", [EVENT]).send("@everyone", EVENT)
        body = request.call_args.kwargs["json"]
        self.assertEqual(body["allowed_mentions"], {"parse": []})

    def test_webhook_chat_text_cannot_add_parameters(self):
        with mock.patch("requests.request") as request:
            Webhook("https://x/hook", "GET", [EVENT]).send("a#b&c=d", EVENT)
        self.assertEqual(request.call_args.args, ("get", "https://x/hook"))
        self.assertEqual(request.call_args.kwargs["params"]["message"], "a#b&c=d")

    def test_matrix_token_is_not_in_the_address(self):
        response = mock.Mock()
        response.json.return_value = {"access_token": "SECRET"}
        with mock.patch("requests.request", return_value=response) as request:
            Matrix("u", "p", "h.org", "!r:h.org", [EVENT]).send("hi", EVENT)
        self.assertNotIn("SECRET", request.call_args.args[1])


class Evil:
    def __reduce__(self):
        return (os.getcwd, ())


class CookieTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.file = os.path.join(self.dir.name, "c.pkl")

    def test_existing_cookie_format_still_loads(self):
        cookies = [{"name": "auth-token", "value": "x"}, {"name": "n", "value": 1}]
        utils.write_private_file(self.file, pickle.dumps(cookies))
        self.assertEqual(utils.load_cookie_pickle(self.file), cookies)

    def test_cookie_file_cannot_run_code(self):
        with open(self.file, "wb") as f:
            pickle.dump(Evil(), f)
        with self.assertRaises(pickle.UnpicklingError):
            utils.load_cookie_pickle(self.file)


class LogTest(unittest.TestCase):
    def test_websocket_debug_log_hides_the_token(self):
        socket = TwitchWebSocket.__new__(TwitchWebSocket)
        socket.index = 0
        request = {"type": "LISTEN", "data": {"auth_token": "SECRET"}}
        with mock.patch("websocket.WebSocketApp.send") as send:
            with self.assertLogs(
                "TwitchChannelPointsMiner.classes.TwitchWebSocket", logging.DEBUG
            ) as logs:
                socket.send(request)
        self.assertNotIn("SECRET", "".join(logs.output))
        self.assertIn("SECRET", send.call_args.args[0])

    def test_urllib3_does_not_log_addresses(self):
        self.assertGreaterEqual(logging.getLogger("urllib3").level, logging.ERROR)


class AnalyticsTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        inner = os.path.join(self.dir.name, "analytics")
        os.mkdir(inner)
        Path(self.dir.name, "outside.json").write_text('{"secret": 1}')
        Path(inner, "broken.json").write_text("{")
        patcher = mock.patch.object(Settings, "analytics_path", inner, create=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def get(self, name):
        with Flask(__name__).test_request_context("/"):
            return AnalyticsServer.read_json(name)

    def test_cannot_read_outside_the_analytics_folder(self):
        for name in ("..\\outside", "../outside", "<img src=x>"):
            response = self.get(name)
            self.assertEqual(response.status_code, 404, name)
            self.assertNotIn(b"outside", response.data)
            self.assertNotIn(b"<img", response.data)

    def test_error_text_is_not_sent_to_the_browser(self):
        response = self.get("broken")
        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            json.loads(response.data), {"error": "Invalid analytics data."}
        )


class SpadeUrlTest(unittest.TestCase):
    PAGE = (
        '<meta content="https://static-twitchcdn.net/config/settings.js">'
        '<meta content="https://assets.twitch.tv/config/settings.evil.js">'
        '<script src="https://assets.twitch.tv/config/settings.abc.js"></script>'
    )

    def streamer(self, known=None):
        return SimpleNamespace(
            streamer_url="https://www.twitch.tv/x",
            offline_at=0,
            is_online=False,
            stream=SimpleNamespace(spade_url=known),
        )

    def run_with(self, page, settings):
        streamer = self.streamer()
        responses = [SimpleNamespace(text=page), SimpleNamespace(text=settings)]
        with mock.patch("requests.get", side_effect=responses) as get:
            found = Twitch.get_spade_url(Twitch.__new__(Twitch), streamer)
        self.assertEqual(found, streamer.stream.spade_url is not None)
        return streamer.stream.spade_url, get

    def test_ignores_links_planted_in_a_channel_description(self):
        url, get = self.run_with(
            self.PAGE, '"spade_url":"https://spade.twitch.tv/track"'
        )
        self.assertEqual(url, "https://spade.twitch.tv/track")
        self.assertEqual(
            get.call_args.args[0],
            "https://assets.twitch.tv/config/settings.abc.js",
        )

    def test_rejects_an_address_outside_twitch(self):
        for bad in (
            "http://spade.twitch.tv/track",
            "https://127.0.0.1/",
            "https://evil.test\\\\@spade.twitch.tv/",
            "https://twitch.tv.evil.test/",
            "https://[::",
        ):
            url, _ = self.run_with(self.PAGE, f'"spade_url":"{bad}"')
            self.assertIsNone(url, bad)

    def test_failed_lookup_does_not_announce_offline(self):
        twitch = Twitch.__new__(Twitch)
        streamer = self.streamer()
        streamer.set_offline = mock.Mock()
        with mock.patch("requests.get", return_value=SimpleNamespace(text="")):
            twitch.check_streamer_online(streamer)
        streamer.set_offline.assert_not_called()

    def test_network_error_keeps_the_known_address(self):
        streamer = self.streamer(known="https://spade.twitch.tv/track")
        error = requests.exceptions.ConnectionError()
        with mock.patch("requests.get", side_effect=error):
            self.assertTrue(
                Twitch.get_spade_url(Twitch.__new__(Twitch), streamer)
            )


class CookieDownloadTest(unittest.TestCase):
    def download(self, status):
        # keep a developer's real .env out of the tests
        with mock.patch("dotenv.load_dotenv"):
            import localRunner

        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder, "cookies", "c.pkl")
            info = mock.Mock(status_code=200)
            info.json.return_value = {"name": "c.pkl", "download_url": "u"}
            content = mock.Mock(status_code=status, content=b"new")
            with mock.patch.object(localRunner.Path, "cwd", return_value=Path(folder)):
                with mock.patch("requests.get", side_effect=[info, content]):
                    try:
                        localRunner.download_cookie_from_github("t", "o", "r", "c.pkl")
                    except localRunner.WebRequestError:
                        pass
            return target.read_bytes() if target.exists() else None

    def test_download_is_saved(self):
        self.assertEqual(self.download(200), b"new")

    def test_error_page_is_not_saved_as_cookie(self):
        self.assertIsNone(self.download(500))


class SupplyChainTest(unittest.TestCase):
    def test_dashboard_files_come_from_a_fixed_commit(self):
        self.assertRegex(constants.ASSETS_url, r"/[0-9a-f]{40}/$")

    def test_failed_asset_download_is_reported(self):
        with mock.patch("requests.get", return_value=mock.Mock(status_code=404)):
            self.assertFalse(utils.download_file("assets/x", "unused"))

    def test_every_action_is_pinned_to_a_commit(self):
        for workflow in (ROOT / ".github" / "workflows").glob("*.yml"):
            for used in re.findall(r"^[ -]*uses:\s*(\S+)", workflow.read_text("utf-8"), re.M):
                self.assertRegex(used, r"@[0-9a-f]{40}$", workflow.name)

    def test_docker_image_leaves_secrets_out(self):
        ignored = (ROOT / ".dockerignore").read_text("utf-8").split()
        for entry in ("**/.env", "cookies/", "logs/", ".git/"):
            self.assertIn(entry, ignored)


class DashboardTest(unittest.TestCase):
    def test_log_text_is_never_parsed_as_html(self):
        script = (ROOT / "assets" / "script.js").read_text("utf-8")
        self.assertIn("append(document.createTextNode(data))", script)
        self.assertNotIn("append(data)", script)
