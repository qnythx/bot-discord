from __future__ import annotations

import asyncio
import json
import os
import time

import discord
from discord.ext import commands

OWNER_ID = 1278867909229285448
CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "announce_channels.json")
CONFIG_FILE = os.path.normpath(CONFIG_FILE)

WAIT_TIMEOUT = 300  # giây chờ owner gõ nội dung cần gửi
CANCEL_WORDS = {"huỷ", "hủy", "cancel", "huy"}
EMBED_DESC_LIMIT = 4000  # dưới giới hạn thật 4096 của Discord cho an toàn

# Loại dựng sẵn: alias -> (khóa chuẩn, tiêu đề hiển thị, màu)
PRESETS = {
    "tos": ("tos", "📜 Điều Khoản Dịch Vụ (TOS)", "blurple"),
    "dieukhoan": ("tos", "📜 Điều Khoản Dịch Vụ (TOS)", "blurple"),
    "terms": ("tos", "📜 Điều Khoản Dịch Vụ (TOS)", "blurple"),
    "rules": ("rules", "📋 Nội Quy Server", "red"),
    "noiquy": ("rules", "📋 Nội Quy Server", "red"),
    "quydinh": ("rules", "📋 Nội Quy Server", "red"),
    "pricing": ("pricing", "💰 Bảng Giá", "gold"),
    "price": ("pricing", "💰 Bảng Giá", "gold"),
    "gia": ("pricing", "💰 Bảng Giá", "gold"),
    "bangGIA": ("pricing", "💰 Bảng Giá", "gold"),
    "privacy": ("privacy", "🔒 Chính Sách Quyền Riêng Tư", "dark_teal"),
    "pricy": ("privacy", "🔒 Chính Sách Quyền Riêng Tư", "dark_teal"),
    "riengtu": ("privacy", "🔒 Chính Sách Quyền Riêng Tư", "dark_teal"),
    "baomat": ("privacy", "🔒 Chính Sách Quyền Riêng Tư", "dark_teal"),
    "quyenriengtu": ("privacy", "🔒 Chính Sách Quyền Riêng Tư", "dark_teal"),
}


def resolve_type(raw: str) -> tuple[str, str, str]:
    """Trả về (khóa_chuẩn, tiêu_đề, màu). Loại lạ -> dùng chính tên đó, màu mặc định."""
    key = raw.strip().lower()
    if key in PRESETS:
        return PRESETS[key]
    return key, f"📌 {raw.strip().capitalize()}", "blurple"


def make_color(name: str) -> discord.Color:
    return getattr(discord.Color, name, discord.Color.blurple)()


def owner_only():
    async def predicate(ctx):
        return ctx.author.id == OWNER_ID

    return commands.check(predicate)


class AnnounceCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.config: dict[str, int] = {}
        self.load()

    def load(self):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                self.config = {k: int(v) for k, v in json.load(f).items()}
        except (OSError, ValueError, json.JSONDecodeError):
            self.config = {}

    def save(self):
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self.config, f, ensure_ascii=False, indent=2)
        except OSError as e:
            print(f"[announce] không lưu được cấu hình kênh: {e}")

    async def cog_command_error(self, ctx, error):
        if isinstance(error, commands.CheckFailure):
            return await ctx.send("❌ Chỉ Owner mới dùng được lệnh này!")
        if isinstance(
            error, (commands.MissingRequiredArgument, commands.BadArgument, commands.ChannelNotFound)
        ):
            return await ctx.send(f"❌ Sai cú pháp hoặc không tìm thấy kênh. Xem `{ctx.prefix}help owner`.")
        original = getattr(error, "original", error)
        await ctx.send(f"❌ Lỗi: `{type(original).__name__}: {original}`")

    @commands.command(name="setchannel", aliases=["setkenh"])
    @owner_only()
    async def setchannel(self, ctx, loai: str, channel: discord.TextChannel):
        """(Owner) Gán kênh cho 1 loại nội dung. VD: setchannel tos #tos-server"""
        key, title, _ = resolve_type(loai)
        self.config[key] = channel.id
        self.save()
        await ctx.send(f"✅ Đã gán **{title}** → {channel.mention}")

    @commands.command(name="removechannel", aliases=["xoakenh"])
    @owner_only()
    async def removechannel(self, ctx, loai: str):
        """(Owner) Bỏ gán kênh của 1 loại nội dung."""
        key, title, _ = resolve_type(loai)
        if key not in self.config:
            return await ctx.send(f"❌ **{title}** chưa được gán kênh nào.")
        del self.config[key]
        self.save()
        await ctx.send(f"✅ Đã bỏ gán kênh của **{title}**.")

    @commands.command(name="channels", aliases=["dskenh"])
    @owner_only()
    async def channels(self, ctx):
        """(Owner) Xem danh sách loại nội dung đã gán kênh."""
        if not self.config:
            return await ctx.send(
                f"Chưa gán kênh nào. Dùng `{ctx.prefix}setchannel <loại> <#kênh>` để bắt đầu.\n"
                "Loại dựng sẵn: `tos`, `rules`, `pricing` (hoặc tự đặt tên loại khác)."
            )
        embed = discord.Embed(title="⚙️ Kênh Đã Gán", color=discord.Color.blurple())
        for key, cid in self.config.items():
            channel = ctx.guild.get_channel(cid) if ctx.guild else None
            _, title, _ = resolve_type(key)
            embed.add_field(
                name=title,
                value=channel.mention if channel else f"⚠️ Kênh `{cid}` không còn tồn tại",
                inline=False,
            )
        await ctx.send(embed=embed)

    @commands.command(name="send", aliases=["post", "gui"])
    @owner_only()
    async def send(self, ctx, loai: str):
        """(Owner) Gửi nội dung vào kênh đã gán cho 1 loại. VD: send tos"""
        key, title, color = resolve_type(loai)
        channel_id = self.config.get(key)
        if channel_id is None:
            return await ctx.send(
                f"❌ **{title}** chưa được gán kênh. Dùng `{ctx.prefix}setchannel {loai} <#kênh>` trước."
            )
        channel = ctx.guild.get_channel(channel_id) if ctx.guild else None
        if channel is None:
            return await ctx.send(f"❌ Kênh đã gán cho **{title}** (`{channel_id}`) không còn tồn tại.")

        await ctx.send(
            f"✍️ Gõ nội dung bạn muốn đăng vào {channel.mention} (trong {WAIT_TIMEOUT // 60} phút).\n"
            f"Gõ `huỷ` để hủy."
        )

        def check(m: discord.Message) -> bool:
            return m.author.id == ctx.author.id and m.channel.id == ctx.channel.id

        try:
            reply = await self.bot.wait_for("message", timeout=WAIT_TIMEOUT, check=check)
        except asyncio.TimeoutError:
            return await ctx.send("⌛ Hết thời gian chờ, đã hủy gửi.")

        if reply.content.strip().lower() in CANCEL_WORDS:
            return await ctx.send("🚫 Đã hủy gửi.")

        content = reply.content.strip()
        if not content:
            return await ctx.send("❌ Nội dung trống, đã hủy gửi.")

        parts = [content[i : i + EMBED_DESC_LIMIT] for i in range(0, len(content), EMBED_DESC_LIMIT)] or [content]
        try:
            for i, part in enumerate(parts, start=1):
                embed = discord.Embed(
                    title=title if len(parts) == 1 else f"{title} ({i}/{len(parts)})",
                    description=part,
                    color=make_color(color),
                )
                embed.timestamp = discord.utils.utcnow()
                embed.set_footer(text=f"Đăng bởi {ctx.author.display_name}")
                await channel.send(embed=embed)
        except discord.HTTPException as e:
            return await ctx.send(f"❌ Gửi thất bại: `{e}`")

        await ctx.send(f"✅ Đã đăng **{title}** vào {channel.mention}.")


async def setup(bot):
    await bot.add_cog(AnnounceCog(bot))
