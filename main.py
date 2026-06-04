import logging

import discord
from discord.ext import commands

from constants import TOKEN
from utils.ops_log import send_exception_log
from utils.ops_log import send_startup_log

EXTENSIONS = (
    'garbage_collect',
)

logger = logging.getLogger(__name__)


def build_intents() -> discord.Intents:
    intents = discord.Intents.none()
    intents.guilds = True
    intents.guild_messages = True
    return intents


class CleanerBot(commands.Bot):
    def __init__(self) -> None:
        super().__init__(
            command_prefix=commands.when_mentioned,
            help_command=None,
            intents=build_intents(),
        )
        self._startup_event_sent = False

    async def setup_hook(self) -> None:
        for extension in EXTENSIONS:
            await self.load_extension(f'extensions.{extension}')
        await self.tree.sync()
        self.tree.on_error = self.on_app_command_error

    async def on_ready(self) -> None:
        if self._startup_event_sent:
            return

        self._startup_event_sent = True
        logger.info(
            'discordbot-cleaner ready bot_user=%s bot_user_id=%s guild_count=%s',
            self.user,
            self.user.id if self.user else 'unknown',
            len(self.guilds),
        )
        await send_startup_log(self.user, len(self.guilds))

    async def on_app_command_error(
        self,
        interaction: discord.Interaction,
        error: discord.app_commands.AppCommandError,
    ) -> None:
        await send_exception_log(
            event_type='command_error',
            title='Cleaner command failed',
            error_value=error,
            actor=str(interaction.user.id) if interaction.user else None,
            safe_details={
                'command': interaction.command.name if interaction.command else 'unknown',
                'guildId': interaction.guild_id,
                'channelId': interaction.channel_id,
            },
        )

        message = '整理コマンドの実行中にエラーが発生しました。権限と対象チャンネルを確認してください。'
        if interaction.response.is_done():
            await interaction.followup.send(message, ephemeral=True)
        else:
            await interaction.response.send_message(message, ephemeral=True)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s %(levelname)s %(name)s: %(message)s',
    )
    CleanerBot().run(TOKEN)


if __name__ == '__main__':
    main()
