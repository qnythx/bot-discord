from __future__ import annotations

import json
import os
import shutil
import time

import discord
from discord.ext import commands

AFK_FILE = "afk_data.json"


def _fmt_duration(seconds: float) -> str:
    total = max(1, int(seconds))
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days} ngày")
    if hours:
        parts.append(f"{hours} giờ")
    if minutes:
        parts.append(f"{minutes} phút")
    if secs or not parts:
        parts.append(f"{secs} giây")
    return " ".join(parts)


class AFKCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        cache = getattr(bot, "_afk_cache", None)
        if isinstance(cache, dict):
            self.afk_users: dict[str, dict] = cache
        else:
            self.afk_users: dict[str, dict] = {}
            self._load()
            bot._afk_cache = self.afk_users

    def _load(self):
        if os.path.exists(AFK_FILE):
            try:
                with open(AFK_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self.afk_users = data
            except Exception:
                self.afk_users = {}

    def _save(self):
        try:
            if shutil.disk_usage(".").free < 65536:
                return
            tmp = AFK_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.afk_users, f, indent=2, ensure_ascii=False)
            os.replace(tmp, AFK_FILE)
        except Exception:
            pass

    async def cog_unload(self):
        self.bot._afk_cache = self.afk_users
        self._save()

    @commands.hybrid_command(name="afk", aliases=["setafk"])
    async def afk_cmd(self, ctx, *, reason: str = "Không có lý do"):
        """Bật chế độ AFK kèm lý do (áp dụng toàn bộ server có bot)."""
        reason = (reason or "Không có lý do").strip()[:200]
        self.afk_users[str(ctx.author.id)] = {
            "reason": reason,
            "since": time.time(),
        }
        self.bot._afk_cache = self.afk_users
        self._save()
        await ctx.send(
            f"💤 {ctx.author.mention} đã bật chế độ AFK: **{reason}**",
            allowed_mentions=discord.AllowedMentions(users=[ctx.author]),
        )

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot:
            return

        uid = str(message.author.id)
        entry = self.afk_users.get(uid)
        if entry:
            elapsed = time.time() - float(entry.get("since", time.time()))
            if elapsed >= 1.5:
                self.afk_users.pop(uid, None)
                self._save()
                dur = _fmt_duration(elapsed)
                reason = entry.get("reason", "Không có lý do")
                try:
                    await message.reply(
                        f"👋 Chào mừng {message.author.mention} quay trở lại! "
                        f"Bạn đã AFK được **{dur}** (Lý do: **{reason}**).",
                        mention_author=False,
                        allowed_mentions=discord.AllowedMentions.none(),
                    )
                except discord.HTTPException:
                    pass

        if not message.mentions:
            return

        seen = set()
        lines = []
        for m in message.mentions:
            if m.bot or m.id == message.author.id or m.id in seen:
                continue
            seen.add(m.id)
            info = self.afk_users.get(str(m.id))
            if info:
                since = int(info.get("since", time.time()))
                reason = info.get("reason", "Không có lý do")
                lines.append(f"💤 **{m.display_name}** đang AFK (<t:{since}:R>) — Lý do: **{reason}**")
        if lines:
            try:
                await message.reply(
                    "\n".join(lines[:5]),
                    mention_author=False,
                    allowed_mentions=discord.AllowedMentions.none(),
                )
            except discord.HTTPException:
                pass


async def setup(bot):
    await bot.add_cog(AFKCog(bot))
