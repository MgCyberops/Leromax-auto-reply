"""Run with: python -m unittest"""
import asyncio
import os
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

os.environ["BOT_TOKEN"] = "1:test"
os.environ["OWNER_ID"] = "999"

from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.methods import GetBusinessConnection, SendMessage
from aiogram.types import BusinessBotRights, BusinessConnection, Update, User

import main

OWNER, STRANGER, CUSTOMER = 999, 555, 100


class FakeSession(BaseSession):
    def __init__(self):
        super().__init__()
        self.accounts = {"mine": OWNER, "theirs": STRANGER}
        self.sent = []
        self.lookups = 0
        self.fail_lookup = False
        self.lookup_delays = []
        self.is_enabled = True
        self.rights = BusinessBotRights(can_reply=True)

    async def make_request(self, bot, method, timeout=None):
        if isinstance(method, GetBusinessConnection):
            self.lookups += 1
            if self.lookup_delays:
                await asyncio.sleep(self.lookup_delays.pop(0))
            if self.fail_lookup:
                raise RuntimeError("lookup failed")
            user_id = self.accounts[method.business_connection_id]
            return BusinessConnection(
                id=method.business_connection_id,
                user=User(id=user_id, is_bot=False, first_name="a"),
                user_chat_id=user_id,
                date=int(time.time()),
                is_enabled=self.is_enabled,
                rights=self.rights,
            )
        assert isinstance(method, SendMessage)
        self.sent.append(method)

    async def close(self):
        pass

    async def stream_content(self, *args, **kwargs):
        yield b""


class OwnerRestrictionTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        main.last_reply_at.clear()
        main.connections.clear()
        main.connection_lock = asyncio.Lock()
        self.session = FakeSession()
        self.bot = Bot("1:test", session=self.session)

    async def receive(self, connection, sender=CUSTOMER, chat=CUSTOMER, **extra):
        await main.dp.feed_update(self.bot, Update.model_validate({
            "update_id": 1,
            "business_message": {
                "message_id": 1,
                "date": int(time.time()),
                "business_connection_id": connection,
                "chat": {"id": chat, "type": "private"},
                "from": {"id": sender, "is_bot": False, "first_name": "a"},
                "text": "hi",
                **extra,
            },
        }))

    async def test_replies_for_owner_connection(self):
        await self.receive("mine")
        self.assertEqual(
            [(m.business_connection_id, m.chat_id) for m in self.session.sent],
            [("mine", CUSTOMER)],
        )

    async def test_rejects_other_accounts(self):
        await self.receive("theirs")
        await self.receive("theirs", sender=STRANGER)
        self.assertEqual(self.session.sent, [])
        self.assertEqual(main.last_reply_at, {})

    async def test_owner_messaging_a_strangers_account_is_rejected(self):
        await self.receive("theirs", sender=OWNER, chat=OWNER)
        self.assertEqual(self.session.sent, [])

    async def test_failed_lookup_sends_nothing_and_is_retried(self):
        self.session.fail_lookup = True
        with self.assertRaises(RuntimeError):
            await self.receive("mine")
        self.assertEqual(self.session.sent, [])
        self.session.fail_lookup = False
        await self.receive("mine")
        self.assertEqual(len(self.session.sent), 1)

    async def test_looks_up_each_connection_once(self):
        for connection in ("mine", "mine", "theirs", "theirs"):
            await self.receive(connection)
        self.assertEqual(self.session.lookups, 2)

    async def test_slow_first_lookup_keeps_messages_in_order(self):
        # Queued after a restart: your reply, then the customer's message.
        self.session.lookup_delays = [0.05]
        await asyncio.gather(
            self.receive("mine", sender=OWNER),
            self.receive("mine"),
        )
        self.assertEqual(self.session.sent, [])

    async def test_manual_reply_starts_cooldown_for_that_customer_only(self):
        await self.receive("mine", sender=OWNER)
        await self.receive("mine")
        self.assertEqual(self.session.sent, [])
        await self.receive("mine", sender=200, chat=200)
        self.assertEqual(len(self.session.sent), 1)


    async def test_manual_reply_counts_even_if_lookups_fail(self):
        self.session.fail_lookup = True
        try:
            await self.receive("mine", sender=OWNER)
        except RuntimeError:
            pass
        self.session.fail_lookup = False
        await self.receive("mine")
        self.assertEqual(self.session.sent, [])

    async def test_revocation_during_a_lookup_wins(self):
        self.session.lookup_delays = [0.05]
        await asyncio.gather(
            self.receive("mine", sender=200, chat=200),
            self.change_connection(rights={"can_reply": False}),
        )
        self.session.sent.clear()
        await self.receive("mine")
        self.assertEqual(self.session.sent, [])

    async def change_connection(self, is_enabled=True, rights=None, user_id=OWNER):
        await main.dp.feed_update(self.bot, Update.model_validate({
            "update_id": 2,
            "business_connection": {
                "id": "mine",
                "user": {"id": user_id, "is_bot": False, "first_name": "a"},
                "user_chat_id": user_id,
                "date": int(time.time()),
                "is_enabled": is_enabled,
                "rights": rights,
            },
        }))

    async def test_rejects_connection_without_permission_to_reply(self):
        cases = {
            "inactive": (False, BusinessBotRights(can_reply=True)),
            "no rights": (True, None),
            "can_reply missing": (True, BusinessBotRights()),
            "can_reply false": (True, BusinessBotRights(can_reply=False)),
        }
        for name, (is_enabled, rights) in cases.items():
            with self.subTest(name):
                main.connections.clear()
                self.session.is_enabled = is_enabled
                self.session.rights = rights
                await self.receive("mine")
                self.assertEqual(self.session.sent, [])
                self.assertEqual(main.last_reply_at, {})

    async def test_follows_permission_changes(self):
        await self.change_connection(rights={"can_reply": False})
        await self.receive("mine")
        self.assertEqual(self.session.sent, [])
        await self.change_connection(rights={"can_reply": True})
        await self.receive("mine")
        self.assertEqual(len(self.session.sent), 1)
        await self.change_connection(is_enabled=False, rights={"can_reply": True})
        await self.receive("mine", sender=200, chat=200)
        self.assertEqual(len(self.session.sent), 1)

    async def test_connection_update_from_another_account_is_rejected(self):
        await self.change_connection(rights={"can_reply": True}, user_id=STRANGER)
        await self.receive("mine")
        self.assertEqual(self.session.sent, [])

    async def test_manual_reply_cooldown_lasts_six_hours_and_restarts(self):
        with patch("main.time.monotonic") as clock:
            clock.return_value = 1000
            await self.receive("mine", sender=OWNER)
            clock.return_value = 1000 + 20000
            await self.receive("mine", sender=OWNER)
            clock.return_value = 1000 + 20000 + 21599
            await self.receive("mine")
            self.assertEqual(self.session.sent, [])
            clock.return_value += 1
            await self.receive("mine")
            self.assertEqual(len(self.session.sent), 1)

    async def test_automated_owner_messages_do_not_start_cooldown(self):
        await self.receive("mine", sender=OWNER, is_from_offline=True)
        await self.receive("mine", sender=OWNER, sender_business_bot={
            "id": 1, "is_bot": True, "first_name": "b",
        })
        await self.receive("mine")
        self.assertEqual(len(self.session.sent), 1)


class ConfigurationTest(unittest.TestCase):
    def test_does_not_start_without_owner_id(self):
        env = {k: v for k, v in os.environ.items() if k != "OWNER_ID"}
        result = subprocess.run(
            [sys.executable, "-c", "import main"],
            env=env, capture_output=True, text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("OWNER_ID", result.stderr)


if __name__ == "__main__":
    unittest.main()
