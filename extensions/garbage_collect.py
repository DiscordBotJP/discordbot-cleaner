import datetime
from collections.abc import Iterable

import discord
from discord import app_commands
from discord.ext import commands

from utils.ops_log import send_ops_log


LOOKBACK_DAYS = 14
BULK_DELETE_LIMIT = 100


def compose_embeds(
    garbages: Iterable[discord.Message],
    channels: Iterable[discord.abc.GuildChannel],
    users: Iterable[discord.User],
) -> list[discord.Embed]:
    garbage_list = list(garbages)
    channel_list = list(channels)
    user_list = list(users)
    return [
        discord.Embed(
            title='削除候補メッセージ',
            description=f'{len(garbage_list)}件',
        ),
        discord.Embed(
            title='対象チャンネル',
            description=' '.join(channel.mention for channel in channel_list) or 'なし',
        ),
        discord.Embed(
            title='退出済みユーザー候補',
            description=' '.join(user.mention for user in user_list) or 'なし',
        ),
    ]


async def is_departed_user(
    guild: discord.Guild,
    user: discord.User | discord.Member,
    member_cache: dict[int, bool],
) -> bool:
    if isinstance(user, discord.Member):
        member_cache[user.id] = True
        return False

    if user.id in member_cache:
        return not member_cache[user.id]

    try:
        await guild.fetch_member(user.id)
    except discord.NotFound:
        member_cache[user.id] = False
        return True
    else:
        member_cache[user.id] = True
        return False


async def collect_departed_user_messages(
    *,
    guild: discord.Guild,
    target_channels: Iterable[discord.TextChannel | discord.VoiceChannel],
    notice: discord.Message,
) -> tuple[set[discord.Message], set[discord.abc.GuildChannel], set[discord.User]]:
    garbages: set[discord.Message] = set()
    channels: set[discord.abc.GuildChannel] = set()
    users: set[discord.User] = set()
    member_cache: dict[int, bool] = {}
    after = discord.utils.utcnow() - datetime.timedelta(days=LOOKBACK_DAYS)
    channel_list = list(target_channels)

    for index, channel in enumerate(channel_list, start=1):
        await notice.edit(
            content=f'{channel.mention} を確認中（{index}/{len(channel_list)}件目）',
            embeds=compose_embeds(garbages, channels, users),
        )
        async for message in channel.history(limit=None, after=after):
            if message.author.bot:
                continue
            if message.type not in (discord.MessageType.default, discord.MessageType.reply):
                continue
            if message.webhook_id:
                continue
            if not await is_departed_user(guild, message.author, member_cache):
                continue

            garbages.add(message)
            channels.add(channel)
            users.add(message.author)

    return garbages, channels, users


async def delete_messages(
    *,
    messages: set[discord.Message],
    channels: set[discord.abc.GuildChannel],
    notice: discord.Message,
) -> int:
    delete_count = 0
    total = len(messages)

    for channel in channels:
        channel_messages = [message for message in messages if message.channel.id == channel.id]
        for start in range(0, len(channel_messages), BULK_DELETE_LIMIT):
            chunk = channel_messages[start:start + BULK_DELETE_LIMIT]
            await notice.edit(content=f'メッセージを削除中です（{delete_count}/{total}件完了）')
            if len(chunk) == 1:
                await chunk[0].delete()
            elif chunk:
                await channel.delete_messages(chunk)
            delete_count += len(chunk)

    return delete_count


class GarbageCollectCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(name='テキストチャンネルの整理', description='退出済みユーザーのTCメッセージを整理します')
    @app_commands.describe(execute='Trueの場合だけ削除します。Falseの場合は削除候補の確認のみです')
    @app_commands.default_permissions(administrator=True)
    @app_commands.guild_only()
    async def garbage_collect_textchannel(
        self,
        interaction: discord.Interaction,
        execute: bool = False,
    ) -> None:
        if interaction.guild is None:
            await interaction.response.send_message('サーバー内でのみ実行できます。', ephemeral=True)
            return

        await self.run_cleanup(
            interaction=interaction,
            target_name='text',
            target_channels=interaction.guild.text_channels,
            execute=execute,
        )

    @app_commands.command(name='ボイスチャンネルを整理', description='退出済みユーザーのVCメッセージを整理します')
    @app_commands.describe(execute='Trueの場合だけ削除します。Falseの場合は削除候補の確認のみです')
    @app_commands.default_permissions(administrator=True)
    @app_commands.guild_only()
    async def garbage_collect_voicechannel(
        self,
        interaction: discord.Interaction,
        execute: bool = False,
    ) -> None:
        if interaction.guild is None:
            await interaction.response.send_message('サーバー内でのみ実行できます。', ephemeral=True)
            return

        await self.run_cleanup(
            interaction=interaction,
            target_name='voice',
            target_channels=interaction.guild.voice_channels,
            execute=execute,
        )

    async def run_cleanup(
        self,
        *,
        interaction: discord.Interaction,
        target_name: str,
        target_channels: Iterable[discord.TextChannel | discord.VoiceChannel],
        execute: bool,
    ) -> None:
        if interaction.guild is None:
            return

        mode = '削除実行' if execute else '確認のみ'
        await interaction.response.send_message(
            f'{LOOKBACK_DAYS}日以内の退出済みユーザー候補メッセージを確認します（{mode}）。',
            ephemeral=True,
        )
        notice = await interaction.original_response()
        garbages, channels, users = await collect_departed_user_messages(
            guild=interaction.guild,
            target_channels=target_channels,
            notice=notice,
        )

        await send_ops_log(
            event_type='cleaner_scan_completed',
            severity='info',
            title='Cleaner scan completed',
            actor=str(interaction.user.id) if interaction.user else None,
            safe_details={
                'guildId': interaction.guild.id,
                'target': target_name,
                'execute': execute,
                'candidateMessageCount': len(garbages),
                'candidateChannelCount': len(channels),
                'candidateUserCount': len(users),
            },
        )

        if not execute:
            await notice.edit(
                content=(
                    f'確認が完了しました。削除候補は {len(garbages)} 件です。'
                    ' 削除する場合は execute=True で再実行してください。'
                ),
                embeds=compose_embeds(garbages, channels, users),
            )
            return

        deleted_count = await delete_messages(
            messages=garbages,
            channels=channels,
            notice=notice,
        )

        await send_ops_log(
            event_type='cleaner_delete_completed',
            severity='warning',
            title='Cleaner delete completed',
            actor=str(interaction.user.id) if interaction.user else None,
            safe_details={
                'guildId': interaction.guild.id,
                'target': target_name,
                'deletedMessageCount': deleted_count,
                'candidateUserCount': len(users),
            },
        )
        await notice.edit(content=f'メッセージの削除が完了しました（{deleted_count}件）。')


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(GarbageCollectCog(bot))
