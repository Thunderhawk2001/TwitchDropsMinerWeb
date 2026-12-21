from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
WEB_DIR = REPO_ROOT / "web"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(WEB_DIR) not in sys.path:
    sys.path.insert(0, str(WEB_DIR))


def _ensure_minimal_import_stubs() -> None:
    """Provide stubs only when optional async deps are absent on the host."""
    if importlib.util.find_spec("aiohttp") is None:
        aiohttp_mod = types.ModuleType("aiohttp")
        aiohttp_mod.WSMsgType = object
        sys.modules.setdefault("aiohttp", aiohttp_mod)
    if importlib.util.find_spec("yarl") is None:
        yarl_mod = types.ModuleType("yarl")
        yarl_mod.URL = str
        sys.modules.setdefault("yarl", yarl_mod)


_ensure_minimal_import_stubs()

import inventory  # noqa: E402
import settings as settings_mod  # noqa: E402
import utils  # noqa: E402

HAS_REAL_WEB_DEPS = all(
    importlib.util.find_spec(mod) is not None
    for mod in ("flask", "jwt", "argon2", "dotenv")
)


class TestCoreLogic(unittest.TestCase):
    def test_json_save_preserves_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            target = root / "data_settings.json"
            target.write_text('{"old": true}', encoding="utf-8")
            link = root / "app_settings.json"
            link.symlink_to(target)

            utils.json_save(link, {"new": True})
            self.assertTrue(link.is_symlink())
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), {"new": True})

    def test_settings_alter_and_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg = pathlib.Path(td) / "settings.json"
            cfg.write_text(json.dumps({"priority": ["ARC Raiders"]}), encoding="utf-8")
            orig = settings_mod.SETTINGS_PATH
            settings_mod.SETTINGS_PATH = cfg
            try:
                s = settings_mod.Settings(types.SimpleNamespace())
                self.assertFalse(s.mine_unlinked_priority)
                s.priority.append("Star Citizen")
                s.alter()
                s.save()
                saved = json.loads(cfg.read_text(encoding="utf-8"))
                self.assertEqual(saved["priority"], ["ARC Raiders", "Star Citizen"])
                self.assertFalse(saved["mine_unlinked_priority"])
            finally:
                settings_mod.SETTINGS_PATH = orig

    def test_campaign_eligibility(self) -> None:
        def make_campaign(game_name: str, linked: bool, drops: list[tuple[int, inventory.BenefitType]], settings_ns):
            c = object.__new__(inventory.DropsCampaign)
            c._twitch = types.SimpleNamespace(settings=settings_ns)
            c.game = types.SimpleNamespace(name=game_name)
            c.linked = linked
            c.timed_drops = {
                str(i): types.SimpleNamespace(
                    required_minutes=req_min,
                    benefits=[types.SimpleNamespace(type=btype)],
                )
                for i, (req_min, btype) in enumerate(drops)
            }
            return c

        entitlement = inventory.BenefitType.DIRECT_ENTITLEMENT
        badge = inventory.BenefitType.BADGE
        emote = inventory.BenefitType.EMOTE

        s_default = types.SimpleNamespace(
            enable_badges_emotes=False,
            mine_unlinked_priority=False,
            priority=["Star Citizen"],
        )
        s_unlinked = types.SimpleNamespace(
            enable_badges_emotes=False,
            mine_unlinked_priority=True,
            priority=["Star Citizen"],
        )
        s_badges = types.SimpleNamespace(
            enable_badges_emotes=True,
            mine_unlinked_priority=True,
            priority=["ARC Raiders"],
        )

        # 0-min sub emote must not gate normal 30-min entitlement drops
        mixed = make_campaign("Game", True, [(30, entitlement), (0, emote)], s_default)
        self.assertFalse(mixed.has_badge_or_emote)
        self.assertTrue(mixed.eligible)

        # 30-min badge requires enable_badges_emotes
        self.assertFalse(make_campaign("ARC Raiders", True, [(30, badge)], s_default).eligible)
        self.assertTrue(make_campaign("ARC Raiders", True, [(30, badge)], s_badges).eligible)

        # Unlinked priority gating
        self.assertFalse(make_campaign("Star Citizen", False, [(30, entitlement)], s_default).eligible)
        self.assertTrue(make_campaign("Star Citizen", False, [(30, entitlement)], s_unlinked).eligible)
        self.assertFalse(make_campaign("Other", False, [(30, entitlement)], s_unlinked).eligible)

    def test_watch_complete_stops_earning_without_faking_claimed(self) -> None:
        camp = object.__new__(inventory.DropsCampaign)
        badge_benefit = types.SimpleNamespace(id="b1", name="ARC Logo", type=inventory.BenefitType.BADGE)
        sub_benefit = types.SimpleNamespace(id="b2", name="ARC Duck", type=inventory.BenefitType.BADGE)

        logo = object.__new__(inventory.TimedDrop)
        logo.campaign = camp
        logo.id = "d_logo"
        logo.benefits = [badge_benefit]
        logo.precondition_drops = []
        logo.is_claimed = False
        logo.required_minutes = 30
        logo.real_current_minutes = 30
        logo.extra_current_minutes = 0
        logo._watch_complete = False
        logo._completed_at = None

        duck = object.__new__(inventory.TimedDrop)
        duck.campaign = camp
        duck.id = "d_duck"
        duck.benefits = [sub_benefit]
        duck.precondition_drops = []
        duck.is_claimed = False
        duck.required_minutes = 0
        duck.real_current_minutes = 0
        duck.extra_current_minutes = 0
        duck._watch_complete = False
        duck._completed_at = None

        camp.timed_drops = {logo.id: logo, duck.id: duck}

        self.assertTrue(logo._base_earn_conditions())
        self.assertFalse(duck._base_earn_conditions())

        logo._watch_complete = True
        self.assertFalse(logo._base_earn_conditions())
        self.assertFalse(logo.is_claimed)

    def test_parsed_args_and_no_gui_imports(self) -> None:
        import logging

        args = settings_mod.ParsedArgs()
        self.assertEqual(args.log_level, 0)
        self.assertEqual(args.debug_ws, logging.NOTSET)
        self.assertEqual(args.debug_gql, logging.NOTSET)

        args._verbose = 5
        self.assertEqual(args.log_level, 4)
        self.assertEqual(args.debug_ws, logging.INFO)
        self.assertEqual(args.debug_gql, logging.INFO)

        args._debug_ws = True
        args._debug_gql = True
        self.assertEqual(args.debug_ws, logging.DEBUG)
        self.assertEqual(args.debug_gql, logging.DEBUG)

        self.assertNotIn("PIL", sys.modules)
        self.assertNotIn("pystray", sys.modules)

    def test_legacy_desktop_settings_are_stripped(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg = pathlib.Path(td) / "settings.json"
            cfg.write_text(
                json.dumps(
                    {
                        "priority": ["ARC Raiders"],
                        "autostart_tray": True,
                        "tray_notifications": True,
                        "dark_mode": True,
                        "gui_enabled": True,
                        "language": "Deutsch",
                    }
                ),
                encoding="utf-8",
            )
            orig = settings_mod.SETTINGS_PATH
            settings_mod.SETTINGS_PATH = cfg
            try:
                s = settings_mod.Settings(settings_mod.ParsedArgs())
                s.save(force=True)
                saved = json.loads(cfg.read_text(encoding="utf-8"))
                for removed_key in (
                    "autostart_tray",
                    "tray_notifications",
                    "dark_mode",
                    "gui_enabled",
                    "language",
                ):
                    self.assertNotIn(removed_key, saved)
                self.assertEqual(saved["priority"], ["ARC Raiders"])
            finally:
                settings_mod.SETTINGS_PATH = orig

    def test_twitch_print_logs_to_logger(self) -> None:
        import twitch as twitch_mod

        client = object.__new__(twitch_mod.Twitch)
        with self.assertLogs("TwitchDrops", level="INFO") as captured:
            client.print("Claimed drop: Test Reward")
        self.assertTrue(any("Claimed drop: Test Reward" in msg for msg in captured.output))

    def test_translate_in_memory_messages(self) -> None:
        from exceptions import MinerException
        from translate import _

        self.assertIn("{drop}", _("status", "claimed_drop"))
        self.assertIn("CAPTCHA", _("error", "captcha"))
        self.assertEqual(_("status", "exiting"), "Exiting...")
        with self.assertRaises(MinerException):
            _("does", "not", "exist")


@unittest.skipUnless(HAS_REAL_WEB_DEPS, "Flask/PyJWT/argon2/dotenv not installed on host")
class TestWebApp(unittest.TestCase):
    def setUp(self) -> None:
        os.environ.setdefault("JWT_SECRET", "unit-test-secret-0123456789abcdef")
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = pathlib.Path(self._tmp.name)

        import auth as auth_mod
        import web.app as webapp

        self.auth = auth_mod
        self.webapp = webapp
        self._orig_creds = auth_mod.CREDENTIALS_PATH
        self._orig_bl = auth_mod.BLACKLIST_PATH
        self._orig_log = webapp.LOG_PATH
        auth_mod.CREDENTIALS_PATH = str(self.tmp_path / "credentials.json")
        auth_mod.BLACKLIST_PATH = str(self.tmp_path / "blacklist.json")
        webapp.LOG_PATH = self.tmp_path / "log.txt"
        webapp._LOGIN_ATTEMPTS.clear()
        self.client = webapp.app.test_client()

    def tearDown(self) -> None:
        self.auth.CREDENTIALS_PATH = self._orig_creds
        self.auth.BLACKLIST_PATH = self._orig_bl
        self.webapp.LOG_PATH = self._orig_log
        self.webapp._LOGIN_ATTEMPTS.clear()
        self._tmp.cleanup()

    def test_extract_access_token(self) -> None:
        ext = self.webapp._extract_access_token
        token = "abc123def456ghi789jkl012"
        self.assertEqual(ext(f"https://www.twitch.tv/#access_token={token}&scope="), token)
        self.assertEqual(ext(f"https://www.twitch.tv/?access_token={token}"), token)
        self.assertEqual(ext(f"OAuth {token}"), token)
        self.assertEqual(ext(f"Bearer {token}"), token)
        self.assertEqual(ext(token), token)
        self.assertIsNone(ext("not-a-token"))

    def test_auth_login_ratelimit_logout_and_log_endpoint(self) -> None:
        # First login completes initial setup and returns cookie with SameSite=Lax and no CORS header
        res = self.client.post("/api/auth/login", json={"username": "admin", "password": "pw"})
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("Access-Control-Allow-Origin", res.headers)
        set_cookie = res.headers.get("Set-Cookie", "")
        self.assertIn("SameSite=Lax", set_cookie)
        token = res.get_json()["token"]

        # /api/log returns parsed miner lines and filters werkzeug noise
        self.webapp.LOG_PATH.write_text(
            "2026-12-20 20:00:00 [INFO] werkzeug: 127.0.0.1 GET /api/status\n"
            "2026-12-20 20:00:05 [INFO] TwitchDrops: Login successful, user ID: 42\n",
            encoding="utf-8",
        )
        log_res = self.client.get("/api/log", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(log_res.status_code, 200)
        entries = log_res.get_json()
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["timestamp"], "2026-12-20 20:00:05")
        self.assertIn("Login successful", entries[0]["message"])

        # Logout revokes Bearer token
        out_res = self.client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(out_res.status_code, 200)
        revoked_res = self.client.get("/api/log", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(revoked_res.status_code, 401)

        # 5 wrong logins -> 401, 6th -> 429
        for _ in range(5):
            bad = self.client.post("/api/auth/login", json={"username": "admin", "password": "bad"})
            self.assertEqual(bad.status_code, 401)
        locked = self.client.post("/api/auth/login", json={"username": "admin", "password": "bad"})
        self.assertEqual(locked.status_code, 429)

    def test_active_drop_and_diagnostic_real_fields(self) -> None:
        from datetime import datetime, timezone

        login_res = self.client.post("/api/auth/login", json={"username": "admin", "password": "pw"})
        token = login_res.get_json()["token"]
        headers = {"Authorization": f"Bearer {token}"}

        ts = datetime(2026, 12, 21, 7, 18, 43, tzinfo=timezone.utc)
        drop = types.SimpleNamespace(
            id="drop-real-123",
            name="PoT Veteran Helm",
            campaign=types.SimpleNamespace(name="Release", game=types.SimpleNamespace(name="Darktide")),
            current_minutes=146,
            required_minutes=180,
            remaining_minutes=34,
            progress_percentage=81,
            benefits=[],
        )

        class _WatchingVal:
            def get_with_default(self, default=None):
                return types.SimpleNamespace(name="Streamer", online=True, game=types.SimpleNamespace(name="Darktide"))

        prev_tdm = self.webapp.tdm_instance
        self.webapp.tdm_instance = types.SimpleNamespace(
            _auth_state=types.SimpleNamespace(user_id=42),
            _session=object(),
            _last_progress_source="WebSocket",
            _last_progress_at=ts,
            watching_channel=_WatchingVal(),
            inventory=[],
            channels={},
            websocket=types.SimpleNamespace(websockets=[]),
            get_active_drop=lambda ch: drop,
        )
        try:
            self.webapp.LOG_PATH.write_text(
                "2026-12-21 07:10:00 [ERROR] TwitchDrops: Sample boom\n",
                encoding="utf-8",
            )
            ad_res = self.client.get("/api/active_drop", headers=headers)
            self.assertEqual(ad_res.status_code, 200)
            ad = ad_res.get_json()
            self.assertEqual(ad["source"], "WebSocket")
            self.assertEqual(ad["drop_id"], "drop-real-123")
            self.assertEqual(ad["current_minutes"], 146)
            self.assertEqual(ad["required_minutes"], 180)
            self.assertEqual(ad["last_update"], ts.isoformat())

            diag_res = self.client.get("/api/diagnostic", headers=headers)
            self.assertEqual(diag_res.status_code, 200)
            sys_info = diag_res.get_json()["system_info"]
            self.assertTrue(sys_info["platform"])
            self.assertTrue(sys_info["python_short"])
            self.assertIn("Sample boom", sys_info["last_error"])
        finally:
            self.webapp.tdm_instance = prev_tdm

    def test_twitch_token_login_validation(self) -> None:
        login_res = self.client.post("/api/auth/login", json={"username": "admin", "password": "pw"})
        token = login_res.get_json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        twitch_token = "abc123def456ghi789jkl012"

        prev_tdm = self.webapp.tdm_instance
        self.webapp.tdm_instance = types.SimpleNamespace(
            _auth_state=types.SimpleNamespace(user_id=0),
            _client_type=types.SimpleNamespace(CLIENT_ID="expected-client-id"),
        )
        try:
            with patch.object(self.webapp, "_validate_twitch_oauth_token", return_value=(401, {})):
                bad_res = self.client.post(
                    "/api/twitch_token_login",
                    headers=headers,
                    json={"token": twitch_token},
                )
                self.assertEqual(bad_res.status_code, 401)

            with patch.object(
                self.webapp,
                "_validate_twitch_oauth_token",
                return_value=(200, {"client_id": "wrong-client-id", "user_id": "42"}),
            ):
                wrong_client_res = self.client.post(
                    "/api/twitch_token_login",
                    headers=headers,
                    json={"token": twitch_token},
                )
                self.assertEqual(wrong_client_res.status_code, 400)
        finally:
            self.webapp.tdm_instance = prev_tdm


if __name__ == "__main__":
    unittest.main()
