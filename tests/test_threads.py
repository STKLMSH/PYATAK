import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import discord
from PIL import Image, ImageChops

from bot.bot import Pyatak
from bot.game import Game
from bot.render import render, PADDING, TILE_HEIGHT, TILE_GAP
from tests.test_service import Fixture


class ThreadTests(Fixture, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = Pyatak(self.service)
        self.addAsyncCleanup(self.client.close)
        self.client._connection.user = SimpleNamespace(id=99)
        self.guild = SimpleNamespace(id=1, me=self.client.user)
        self.user = SimpleNamespace(id=2, bot=False, mention="<@2>")
        self.channel = Mock(spec=discord.TextChannel, id=5)
        self.channel.guild = self.guild
        self.guild.get_channel = Mock(return_value=self.channel)
        self.channel.is_news.return_value = False
        self.channel.permissions_for.return_value = discord.Permissions.all()
        self.thread = Mock(spec=discord.Thread, id=7, owner_id=99, guild=self.guild,
                           parent_id=5, archived=False, locked=False)
        self.thread.parent = self.channel
        self.thread.is_private.return_value = True
        self.thread.send.return_value = SimpleNamespace(id=100)
        self.thread.get_partial_message.return_value.delete = AsyncMock()
        self.channel.create_thread.return_value = self.thread
        self.client.fetch_channel = AsyncMock(return_value=self.thread)
        self.event = SimpleNamespace(guild_id=1, channel_id=7, guild=self.guild, user=self.user, channel=self.channel,
                                     response=AsyncMock(), edit_original_response=AsyncMock())

    async def call(self, cmd):
        await self.client.tree.get_command(cmd).callback(self.event)

    async def guess_text(self, text):
        await self.client.on_message(SimpleNamespace(
            channel=self.thread, guild=self.guild, author=self.user, webhook_id=None,
            content=text, type=discord.MessageType.default))

    async def test_private_flow(self):
        await self.call("play")
        kwargs = self.channel.create_thread.call_args.kwargs
        self.assertEqual(kwargs["type"], discord.ChannelType.private_thread)
        self.thread.add_user.assert_awaited_once_with(self.user)
        self.assertNotIn("КАБАН", self.thread.send.call_args.args[0])
        await self.guess_text("банан")
        await self.guess_text("БАНАН")
        self.assertIn("уже было", self.thread.send.call_args.args[0])
        await self.guess_text("кабан")
        self.assertIn("КАБАН", self.thread.send.call_args.args[0])
        self.channel.send.assert_not_awaited()
        self.event.channel = self.thread
        picker = await self.choose(5)
        self.channel.send.assert_not_awaited()
        await picker.publish.callback(self.event)
        result = self.channel.send.call_args.args[0]
        self.assertEqual(result.splitlines()[0], "<@2> отгадал слово дня за 2 попытки")
        self.assertNotIn("кабан", result.lower())
        await self.call("stats")
        await self.call("top")
        await self.call("rules")

    async def choose(self, *ids):
        view = self.thread.send.call_args.kwargs["view"]
        await view.share.callback(self.event)
        picker = self.event.edit_original_response.call_args.kwargs["view"]
        self.assertTrue(picker.publish.disabled)
        picker.select._values = [discord.Object(id=i, type=discord.TextChannel) for i in ids]
        await picker.select.callback(self.event)
        self.assertFalse(picker.publish.disabled)
        self.assertEqual(len(picker.to_components()[0]["components"][0]["default_values"]), len(ids))
        return picker

    async def test_share_owner(self):
        await self.call("play")
        self.assertIsNone(self.thread.send.call_args.kwargs["view"])
        await self.guess_text("кабан")
        self.user.id = 8
        await self.thread.send.call_args.kwargs["view"].share.callback(self.event)
        self.event.edit_original_response.assert_awaited_with(content="Не удалось поделиться")
        self.channel.send.assert_not_awaited()

    async def test_share_multiple(self):
        await self.call("play")
        await self.guess_text("кабан")
        other = Mock(spec=discord.TextChannel, id=6, guild=self.guild)
        other.is_news.return_value = False
        other.permissions_for.return_value = discord.Permissions.all()
        self.guild.get_channel.side_effect = {5:self.channel, 6:other}.get
        picker = await self.choose(5, 6)
        await picker.publish.callback(self.event)
        await picker.publish.callback(self.event)
        self.channel.send.assert_awaited_once()
        other.send.assert_awaited_once()
        self.assertEqual(other.send.call_args.args, self.channel.send.call_args.args)

    async def test_share_permissions(self):
        await self.call("play")
        await self.guess_text("кабан")
        picker = await self.choose(5)
        self.channel.permissions_for.return_value = discord.Permissions.none()
        await picker.publish.callback(self.event)
        self.channel.send.assert_not_awaited()
        self.event.edit_original_response.assert_awaited_with(content="Не удалось поделиться", view=None)

    async def test_two_commands(self):
        await asyncio.gather(self.call("practice"), self.call("practice"))
        self.channel.create_thread.assert_awaited_once()

    async def test_wrong_user_and_public(self):
        await self.call("play")
        self.user.id = 8
        await self.guess_text("банан")
        self.user.id = 2
        self.thread.is_private.return_value = False
        await self.guess_text("маска")
        self.assertEqual(self.service.start(1, 2, "daily").game.to_state(), "")

    async def test_restore_archived(self):
        await self.call("play")
        self.thread.archived = True
        self.thread.edit.return_value = self.thread
        await self.call("play")
        self.thread.edit.assert_awaited_once_with(archived=False)
        self.channel.create_thread.assert_awaited_once()

    async def test_concurrent_messages(self):
        await self.call("play")
        await asyncio.gather(self.guess_text("банан"), self.guess_text("маска"))
        self.assertIn("3/6", self.thread.send.call_args.args[0])

    async def test_no_permissions(self):
        self.channel.permissions_for.return_value = discord.Permissions.none()
        await self.call("play")
        self.channel.create_thread.assert_not_awaited()
        self.channel.send.assert_not_awaited()

    def test_db_restart(self):
        from bot.storage import Storage
        self.service.storage.bind(self.id, 7, 100)
        fresh = Storage(self.path)
        self.assertEqual(fresh.active_thread(1, 2, 7)["game_id"], self.id)
        self.assertIsNone(fresh.active_thread(2, 2, 7))
        self.assertIsNone(fresh.active_thread(1, 2, 8))
        self.assertIsNone(self.service.share(1, 2, 7))

    def test_no_outline(self):
        image = Image.open(render(Game("кабан")))
        def row(index):
            y = PADDING + index * (TILE_HEIGHT + TILE_GAP)
            return image.crop((0, y, image.width, y + TILE_HEIGHT))
        self.assertIsNone(ImageChops.difference(row(0), row(1)).getbbox())

    async def test_deleted_thread(self):
        await self.call("play")
        await self.guess_text("банан")
        self.client.fetch_channel.side_effect = discord.NotFound(Mock(status=404), "missing")
        self.thread.id = 111
        await self.call("play")
        self.assertIn("2/6", self.thread.send.call_args.args[0])
        self.assertIsNone(self.service.storage.active_thread(1, 2, 7))
        self.assertEqual(self.service.storage.active_thread(1, 2, 111)["game_id"], self.id)

    async def test_locked(self):
        await self.call("play")
        self.thread.locked = True
        await self.call("play")
        self.thread.edit.assert_not_awaited()
        self.assertIn("заблокирована", self.event.edit_original_response.call_args.kwargs["content"])

    async def test_stats_text(self):
        await self.call("play")
        await self.guess_text("банан")
        await self.guess_text("кабан")
        await self.call("stats")
        kwargs = self.event.edit_original_response.call_args.kwargs
        self.assertNotIn("attachments", kwargs)
        self.assertIn("2-я", kwargs["content"])
        self.assertIn("Победы", kwargs["content"])

    async def test_bot_and_webhooks_ignored(self):
        await self.call("play")
        self.user.bot = True
        await self.guess_text("кабан")
        self.user.bot = False
        await self.client.on_message(SimpleNamespace(
            channel=self.thread, author=self.user, webhook_id=9))
        self.assertEqual(self.service.start(1, 2, "daily").game.to_state(), "")
