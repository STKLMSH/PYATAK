import asyncio
import logging
import os
from pathlib import Path
from contextlib import suppress
from weakref import WeakValueDictionary

import discord
from discord import app_commands

from .game import InvalidGuess
from .render import render
from .sharing import ShareButton
from .stats import format_stats

log = logging.getLogger(__name__)
RULES = "Классический вордли на русском. Отгадайте слово из 5 букв за 6 попыток. Больше и не надо."


def heading(session):
    game = session.game
    count = len(game.attempts)
    if game.won:
        return (f"**Победа!**\nОтвет — **{game.answer.upper()}**\n"
                f"Использовано попыток — {count}/{game.max_attempts}")
    if game.finished:
        hint = "Приходите завтра." if game.mode == "daily" else "Попробуйте ещё раз."
        return f"**Попытки закончились…**\nОтвет — **{game.answer.upper()}**.\n{hint}"
    title = "Слово дня" if game.mode == "daily" else "Тренировка"
    return f"**{title} | Попытка {count + 1}/{game.max_attempts}**"


async def report(interaction, error):
    error = getattr(error, "original", error)
    log.error("Ошибка команды", exc_info=error)
    if isinstance(error, InvalidGuess):
        text = str(error)
    elif isinstance(error, discord.Forbidden):
        text = "Проверьте права на приватные ветки, отправку в ветках и прикрепление файлов"
    else:
        text = "Не удалось выполнить команду"
    if interaction.response.is_done():
        await interaction.edit_original_response(content=text)
    else:
        await interaction.response.send_message(text, ephemeral=True)


class Pyatak(discord.Client):
    def __init__(self, service, guild_id=None):
        intents = discord.Intents.none()
        intents.guilds = intents.guild_messages = intents.message_content = True
        super().__init__(intents=intents, allowed_mentions=discord.AllowedMentions.none())
        self.tree = app_commands.CommandTree(self)
        self.guild_id = guild_id
        ready = os.getenv("PYATAK_READY_FILE")
        self.ready_file = Path(ready) if ready == "/tmp/pyatak-ready" else None
        if self.ready_file:
            self.ready_file.unlink(missing_ok=True)
        self.service = service
        self.locks = WeakValueDictionary()
        self.register()

    def player_lock(self, guild, user):
        return self.locks.setdefault((guild, user), asyncio.Lock())

    async def setup_hook(self):
        self.add_view(ShareButton(self.service))
        guild = discord.Object(id=self.guild_id) if self.guild_id else None
        if guild:
            self.tree.copy_global_to(guild=guild)
        commands = await self.tree.sync(guild=guild)
        log.info("Синхронизировано команд: %d", len(commands))

    async def on_ready(self):
        log.info("Бот в сети")
        if self.ready_file:
            self.ready_file.touch()

    async def show(self, thread, session, old_id=None):
        picture = await asyncio.to_thread(render, session.game)
        view = ShareButton(self.service, timeout=300) if session.game.finished else None
        board = await thread.send(heading(session), file=discord.File(picture, "pyatak.png"), view=view)
        await asyncio.to_thread(self.service.storage.bind, session.id, thread.id, board.id)
        if old_id:
            with suppress(discord.HTTPException):
                await thread.get_partial_message(old_id).delete()

    async def invite(self, thread, user):
        try:
            await thread.add_user(user)
        except discord.Forbidden as error:
            raise InvalidGuess(
                "Discord не дал возможности добавить игрока. Проверьте права бота "
                "на отправку в ветках и управление ветками в этом канале."
            ) from error

    async def open_game(self, interaction, mode):
        await interaction.response.defer(ephemeral=True, thinking=True)
        parent = interaction.channel
        if isinstance(parent, discord.Thread):
            parent = parent.parent
        reply = interaction.edit_original_response
        if not isinstance(parent, discord.TextChannel) or parent.is_news():
            return await reply(content="Запустите бота в обычном текстовом канале")
        user = interaction.user
        guild = interaction.guild_id
        player = parent.permissions_for(user)
        if not (player.view_channel and player.send_messages_in_threads):
            return await reply(content="Нужны права просмотра канала и отправки сообщений в ветках.")
        perms = parent.permissions_for(interaction.guild.me)
        if not (perms.view_channel and perms.create_private_threads
                and perms.send_messages_in_threads and perms.attach_files):
            return await reply(content="Проверьте права бота на просмотр канала, создание приватных веток, "
                               "отправку сообщений в ветках и прикрепление файлов.")
        async with self.player_lock(guild, user.id):
            session = await asyncio.to_thread(self.service.start, guild, user.id, mode)
            link = await asyncio.to_thread(self.service.storage.binding, session.id)
            thread = None
            if link:
                try:
                    thread = await self.fetch_channel(link["thread_id"])
                except discord.NotFound:
                    pass
            if thread is not None:
                if (not isinstance(thread, discord.Thread) or not thread.is_private()
                        or thread.guild.id != guild or thread.owner_id != self.user.id):
                    return await reply(content="Не удалось проверить приватность ветки")
                if thread.parent_id != parent.id:
                    return await reply(content=f"Эта партия уже открыта в {thread.mention}")
                if thread.locked:
                    return await reply(content="Ветка заблокирована модератором")
                if thread.archived:
                    thread = await thread.edit(archived=False)
                await self.invite(thread, user)
                await self.show(thread, session, link["board_id"])
            else:
                name = "Слово дня" if session.day else "Тренировка"
                thread = await parent.create_thread(
                    name=f"{name} № {session.id}",
                    type=discord.ChannelType.private_thread,
                    invitable=False, auto_archive_duration=60)
                try:
                    await self.invite(thread, user)
                    await self.show(thread, session)
                except Exception:
                    with suppress(discord.HTTPException):
                        await thread.edit(archived=True)
                    raise
            await reply(content=f"Ваша игра в {thread.mention}")

    async def on_message(self, message):
        thread = message.channel
        if (message.author.bot or message.webhook_id or message.guild is None
                or not isinstance(thread, discord.Thread) or not thread.is_private()
                or thread.owner_id != self.user.id
                or message.type not in (discord.MessageType.default, discord.MessageType.reply)
                or not message.content.strip()):
            return
        guild, user = message.guild.id, message.author.id
        async with self.player_lock(guild, user):
            try:
                link = await asyncio.to_thread(self.service.storage.active_thread,
                                               guild, user, thread.id)
                if link is None:
                    return
                session = await asyncio.to_thread(self.service.guess, guild, user,
                                                  link["game_id"], message.content)
                await self.show(thread, session, link["board_id"])
            except InvalidGuess as error:
                await thread.send(str(error))
            except Exception:
                log.exception("Ошибка хода в ветке %s", thread.id)
                with suppress(discord.HTTPException):
                    await thread.send("Проверьте состояние партии")

    def register(self):
        service = self.service

        @self.tree.command(description="Слово дня")
        @app_commands.guild_only()
        async def play(interaction: discord.Interaction):
            await self.open_game(interaction, "daily")

        @self.tree.command(description="Практика")
        @app_commands.guild_only()
        async def practice(interaction: discord.Interaction):
            await self.open_game(interaction, "practice")

        @self.tree.command(description="Правила")
        @app_commands.guild_only()
        async def rules(interaction: discord.Interaction):
            await interaction.response.send_message(RULES, ephemeral=True)

        @self.tree.command(description="Статистика")
        @app_commands.guild_only()
        async def stats(interaction: discord.Interaction, member: discord.Member | None = None):
            await interaction.response.defer(ephemeral=True)
            user = member or interaction.user
            s = await asyncio.to_thread(service.stats, interaction.guild_id, user.id)
            await interaction.edit_original_response(
                content=f"**Статистика**  {user.mention}\n{format_stats(s)}"
            )

        @self.tree.command(description="Лучшие игроки")
        @app_commands.guild_only()
        async def top(interaction: discord.Interaction):
            await interaction.response.defer(ephemeral=True)
            rows = await asyncio.to_thread(service.storage.top, interaction.guild_id)
            lines = [f"{i}. <@{r['user_id']}>  {r['wins']}/{r['played']}"
                     for i, r in enumerate(rows, 1)]
            text = "**Лучшие игроки**\n" + "\n".join(lines) if lines else "Топ пока не сформирован..."
            await interaction.edit_original_response(content=text)

        @self.tree.error
        async def on_error(interaction, error):
            await report(interaction, error)
