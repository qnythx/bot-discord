import json
import os
import re
import time
from typing import Optional

import discord
from discord.ext import commands

GLOBAL_FILE = "globalchat_config.json"
WEBHOOK_NAME = "QuanTraGlobalChat"
INVITE_RE = re.compile(r"(?:https?://)?(?:www\.)?(?:discord\.(?:gg|io|me|li)|discordapp\.com/invite|discord\.com/invite)/\S+", re.I)


class GlobalChatCog(commands.Cog, name="GlobalChat"):
    """Chat liên server (Global Chat) qua Webhook với chống ping và chống invite."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.channels: dict[str, int] = {}  # guild_id (str) -> channel_id (int)
        self.banned_users: set[int] = set()
        self._webhook_cache: dict[int, discord.Webhook] = {}
        self._cooldowns: dict[int, float] = {}
        self._load()

    def _load(self):
        if os.path.exists(GLOBAL_FILE):
            try:
                with open(GLOBAL_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.channels = {str(k): int(v) for k, v in data.get("channels", {}).items()}
                self.banned_users = {int(u) for u in data.get("banned_users", [])}
            except Exception as e:
                print(f"[globalchat] load error: {e}")

    def _save(self):
        try:
            with open(GLOBAL_FILE, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "channels": self.channels,
                        "banned_users": sorted(self.banned_users),
                    },
                    f,
                    indent=2,
                    ensure_ascii=False,
                )
        except Exception as e:
            print(f"[globalchat] save error: {e}")

    def _is_owner(self, user_id: int) -> bool:
        if self.bot.owner_id and user_id == self.bot.owner_id:
            return True
        if self.bot.owner_ids and user_id in self.bot.owner_ids:
            return True
        return False

    def _can_manage(self, ctx: commands.Context) -> bool:
        if self._is_owner(ctx.author.id):
            return True
        return bool(ctx.guild and (ctx.author.guild_permissions.manage_guild or ctx.author.guild_permissions.administrator))

    async def _get_webhook(self, channel: discord.TextChannel) -> Optional[discord.Webhook]:
        cached = self._webhook_cache.get(channel.id)
        if cached is not None:
            return cached
        try:
            webhooks = await channel.webhooks()
            for wh in webhooks:
                if wh.name == WEBHOOK_NAME and wh.token:
                    self._webhook_cache[channel.id] = wh
                    return wh
            wh = await channel.create_webhook(name=WEBHOOK_NAME, reason="Webhook cho Global Chat")
            self._webhook_cache[channel.id] = wh
            return wh
        except discord.HTTPException:
            return None

    @commands.group(name="globalchat", aliases=["global", "gc"], invoke_without_command=True)
    async def globalchat_group(self, ctx: commands.Context):
        """Xem trạng thái Global Chat của server và hướng dẫn."""
        if not ctx.guild:
            return await ctx.send("❌ Lệnh này chỉ dùng trong server thôi nha.")
        ch_id = self.channels.get(str(ctx.guild.id))
        status = f"🟢 Đang bật tại <#{ch_id}>" if ch_id else "🔴 Chưa bật"
        await ctx.send(
            f"🌐 **Global Chat** ({status} • Tổng `{len(self.channels)}` server đang nối):\n"
            f"• `t!globalchat set [#kênh]` — Gắn kênh Global Chat\n"
            f"• `t!globalchat off` — Tắt Global Chat cho server này\n"
            f"• `t!globalchat list` — Xem các server đang tham gia"
        )

    @globalchat_group.command(name="set", aliases=["on", "enable", "add"])
    async def gc_set(self, ctx: commands.Context, channel: Optional[discord.TextChannel] = None):
        """Gắn kênh Global Chat cho server hiện tại."""
        if not self._can_manage(ctx):
            return await ctx.send("❌ Mày cần quyền **Quản lý Server** mới cài được Global Chat.")
        if not ctx.guild:
            return await ctx.send("❌ Lệnh này chỉ dùng trong server.")

        target = channel or ctx.channel
        if not isinstance(target, discord.TextChannel):
            return await ctx.send("❌ Hãy chọn 1 kênh text hợp lệ.")
        if not ctx.guild.me.guild_permissions.manage_webhooks:
            return await ctx.send("❌ Bot thiếu quyền **Quản lý Webhook (Manage Webhooks)**.")

        wh = await self._get_webhook(target)
        if wh is None:
            return await ctx.send(f"❌ Không tạo được Webhook trong {target.mention}.")

        self.channels[str(ctx.guild.id)] = target.id
        self._save()
        await ctx.send(
            f"✅ Đã kết nối {target.mention} vào mạng **Global Chat**! "
            f"(Hiện có **{len(self.channels)}** server đang nối với nhau)"
        )

    @globalchat_group.command(name="off", aliases=["remove", "disable", "del"])
    async def gc_off(self, ctx: commands.Context):
        """Ngắt kết nối Global Chat khỏi server hiện tại."""
        if not self._can_manage(ctx):
            return await ctx.send("❌ Mày cần quyền **Quản lý Server** mới tắt được Global Chat.")
        if not ctx.guild:
            return await ctx.send("❌ Lệnh này chỉ dùng trong server.")

        removed = self.channels.pop(str(ctx.guild.id), None)
        if not removed:
            return await ctx.send("ℹ️ Server này chưa bật Global Chat.")
        self._save()
        await ctx.send(f"🛑 Đã tắt **Global Chat** ở <#{removed}>.")

    @globalchat_group.command(name="list", aliases=["ls"])
    async def gc_list(self, ctx: commands.Context):
        """Xem danh sách các server đang nối Global Chat."""
        if not self.channels:
            return await ctx.send("ℹ️ Chưa có server nào kết nối Global Chat.")
        lines = []
        for gid, cid in self.channels.items():
            g = self.bot.get_guild(int(gid))
            gname = g.name if g else f"Server {gid}"
            lines.append(f"• **{gname}** → <#{cid}>")
        embed = discord.Embed(
            title=f"🌐 Mạng Global Chat ({len(self.channels)} server)",
            description="\n".join(lines[:30]),
            color=discord.Color.blurple(),
        )
        await ctx.send(embed=embed)

    @globalchat_group.command(name="ban")
    async def gc_ban(self, ctx: commands.Context, user_id: int):
        """(Owner) Cấm 1 user chat trong Global Chat."""
        if not self._is_owner(ctx.author.id):
            return await ctx.send("❌ Chỉ Owner mới dùng được lệnh này.")
        self.banned_users.add(user_id)
        self._save()
        await ctx.send(f"🔨 Đã cấm `{user_id}` khỏi **Global Chat**.")

    @globalchat_group.command(name="unban")
    async def gc_unban(self, ctx: commands.Context, user_id: int):
        """(Owner) Gỡ cấm 1 user khỏi Global Chat."""
        if not self._is_owner(ctx.author.id):
            return await ctx.send("❌ Chỉ Owner mới dùng được lệnh này.")
        self.banned_users.discard(user_id)
        self._save()
        await ctx.send(f"✅ Đã gỡ cấm `{user_id}` khỏi **Global Chat**.")

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if not message.guild or message.author.bot or message.webhook_id:
            return

        src_ch_id = self.channels.get(str(message.guild.id))
        if not src_ch_id or message.channel.id != src_ch_id:
            return

        # Bỏ qua nếu là lệnh bot
        prefixes = ["t!"]
        if hasattr(self.bot, "guild_settings"):
            prefixes = self.bot.guild_settings.get_prefixes(message.guild.id)
        if any(message.content.startswith(p) for p in prefixes):
            return

        if message.author.id in self.banned_users:
            return

        if not self._is_owner(message.author.id) and INVITE_RE.search(message.content or ""):
            try:
                await message.delete()
                await message.channel.send(
                    f"⚠️ {message.author.mention} không được gửi link invite trong Global Chat!",
                    delete_after=5,
                )
            except discord.HTTPException:
                pass
            return

        now = time.monotonic()
        if not self._is_owner(message.author.id) and now - self._cooldowns.get(message.author.id, 0) < 2.0:
            return
        self._cooldowns[message.author.id] = now

        parts = []
        if message.reference and message.reference.resolved and isinstance(message.reference.resolved, discord.Message):
            ref = message.reference.resolved
            preview = (ref.content or "[tệp/ảnh]").replace("\n", " ")[:80]
            parts.append(f"> ↩️ **{ref.author.display_name}**: {preview}")

        if message.content:
            parts.append(message.content)

        if message.attachments:
            parts.extend(a.url for a in message.attachments)

        if not parts:
            return

        payload = "\n".join(parts)[:2000]
        wh_username = f"{message.author.display_name} • {message.guild.name}"[:80]
        wh_avatar = message.author.display_avatar.url
        safe_mentions = discord.AllowedMentions.none()

        for gid_str, dst_ch_id in list(self.channels.items()):
            if int(dst_ch_id) == message.channel.id:
                continue
            dst_ch = self.bot.get_channel(int(dst_ch_id))
            if not isinstance(dst_ch, discord.TextChannel):
                continue
            wh = await self._get_webhook(dst_ch)
            if wh is None:
                continue
            try:
                await wh.send(
                    content=payload,
                    username=wh_username,
                    avatar_url=wh_avatar,
                    allowed_mentions=safe_mentions,
                )
            except discord.HTTPException:
                self._webhook_cache.pop(dst_ch.id, None)


async def setup(bot: commands.Bot):
    await bot.add_cog(GlobalChatCog(bot))
