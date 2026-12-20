import asyncio
import logging

import discord

FAILURE = "Не удалось поделиться"
log = logging.getLogger(__name__)


class ShareView(discord.ui.View):
    async def on_error(self, interaction, error, item):
        log.error("Ошибка публикации", exc_info=error)
        if interaction.response.is_done():
            await interaction.edit_original_response(content=FAILURE, view=None)
        else:
            await interaction.response.send_message(FAILURE, ephemeral=True)


class ShareButton(ShareView):
    """Кнопка поделиться"""

    def __init__(self, service, *, timeout=None):
        super().__init__(timeout=timeout)
        self.service = service

    @discord.ui.button(label="Поделиться", style=discord.ButtonStyle.primary,
                       custom_id="pyatak:share:v1")
    async def share(self, interaction, button):
        await interaction.response.defer(ephemeral=True, thinking=True)
        result = await asyncio.to_thread(self.service.share, interaction.guild_id,
                                         interaction.user.id, interaction.channel_id)
        if not result:
            return await interaction.edit_original_response(content=FAILURE)
        picker = ChannelPicker(self.service, interaction)
        await interaction.edit_original_response(
            content=f"{interaction.user.mention} {result}", view=picker)


class ChannelPicker(ShareView):
    """У каждого игрока отдельный выбор каналов, видимый только ему"""

    def __init__(self, service, origin):
        super().__init__(timeout=300)
        self.service = service
        self.origin = (origin.guild_id, origin.user.id, origin.channel_id)
        self.targets = ()
        self.sending = False

    async def interaction_check(self, interaction):
        if self.origin == (interaction.guild_id, interaction.user.id, interaction.channel_id):
            return True
        await interaction.response.send_message(FAILURE, ephemeral=True)
        return False

    @discord.ui.select(cls=discord.ui.ChannelSelect, channel_types=[discord.ChannelType.text],
                       placeholder="Выберите каналы", min_values=1, max_values=5, row=0)
    async def select(self, interaction, menu):
        if self.sending:
            return await interaction.response.send_message(FAILURE, ephemeral=True)
        self.targets = tuple(dict.fromkeys(channel.id for channel in menu.values))
        menu.default_values = [discord.Object(id=i, type=discord.TextChannel) for i in self.targets]
        self.publish.disabled = False
        await interaction.response.edit_message(view=self)

    @discord.ui.button(label="Отправить", style=discord.ButtonStyle.primary, disabled=True, row=1)
    async def publish(self, interaction, button):
        if self.sending or not self.targets:
            return await interaction.response.send_message(FAILURE, ephemeral=True)
        self.sending = True
        await interaction.response.defer()
        result = await asyncio.to_thread(self.service.share, *self.origin)
        channels = []
        for channel_id in self.targets:
            channel = interaction.guild.get_channel(channel_id)
            if (not isinstance(channel, discord.TextChannel)
                    or channel.guild.id != interaction.guild_id or channel.is_news()):
                result = None
                break
            for member in (interaction.user, interaction.guild.me):
                perms = channel.permissions_for(member)
                if not (perms.view_channel and perms.send_messages):
                    result = None
            channels.append(channel)
        # Сначала проверяем весь список, затем публикуем
        if not result:
            return await interaction.edit_original_response(content=FAILURE, view=None)
        for channel in channels:
            await channel.send(f"{interaction.user.mention} {result}",
                               allowed_mentions=discord.AllowedMentions.none())
        await interaction.edit_original_response(content="Результат опубликован", view=None)
        self.stop()
