import asyncio

import discord
from discord import app_commands
from discord.ext import commands


class ConfirmSetupView(discord.ui.View):
    def __init__(self, cog: "ServerManageCog", author_id: int):
        super().__init__(timeout=45)
        self.cog = cog
        self.author_id = author_id

    @discord.ui.button(label="✅ Xác nhận Setup Server", style=discord.ButtonStyle.success)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            return await interaction.response.send_message("❌ Chỉ người gọi lệnh mới bấm được.", ephemeral=True)
        await interaction.response.edit_message(content="⏳ Đang setup server (tạo role, danh mục, kênh)...", view=None)
        summary = await self.cog._run_setup(interaction.guild)
        await interaction.followup.send(summary)

    @discord.ui.button(label="❌ Hủy", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            return await interaction.response.send_message("❌ Chỉ người gọi lệnh mới bấm được.", ephemeral=True)
        await interaction.response.edit_message(content="Đã hủy setup server.", view=None)


class ServerManageCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def _is_bot_owner(self, user_id: int) -> bool:
        if self.bot.owner_id is not None and user_id == self.bot.owner_id:
            return True
        if self.bot.owner_ids is not None and user_id in self.bot.owner_ids:
            return True
        return False

    def _can_setup_server(self, member: discord.Member, guild: discord.Guild) -> bool:
        return (
            self._is_bot_owner(member.id)
            or member.id == guild.owner_id
            or member.guild_permissions.administrator
        )

    async def _run_setup(self, guild: discord.Guild) -> str:
        if not guild.me.guild_permissions.administrator:
            return (
                "❌ Bot cần quyền cao nhất (**Administrator / Quản trị viên**) "
                "để tạo Role, Danh mục và Kênh tự động!"
            )

        roles_spec = [
            ("👑 Admin", discord.Color.red(), discord.Permissions(administrator=True), True),
            ("🛡️ Moderator", discord.Color.blue(), discord.Permissions(manage_messages=True, kick_members=True, moderate_members=True), True),
            ("🎵 DJ", discord.Color.purple(), discord.Permissions(connect=True, speak=True), False),
            ("👤 Member", discord.Color.light_grey(), discord.Permissions(send_messages=True, read_messages=True, connect=True, speak=True), False),
        ]
        created_roles = 0
        existing_role_names = {r.name for r in guild.roles}
        for rname, rcol, rperm, rhoist in roles_spec:
            if rname not in existing_role_names:
                try:
                    await guild.create_role(name=rname, color=rcol, permissions=rperm, hoist=rhoist)
                    created_roles += 1
                    await asyncio.sleep(0.3)
                except Exception:
                    pass

        layout = [
            ("📢 THÔNG TIN", [("text", "luật-lệ"), ("text", "thông-báo"), ("text", "chào-mừng")]),
            ("💬 CỘNG ĐỒNG", [("text", "chat-chung"), ("text", "lệnh-bot"), ("text", "đếm-số")]),
            ("🔊 KÊNH THOẠI", [("voice", "🔊 Phòng Chung"), ("voice", "🎵 Nghe Nhạc"), ("voice", "➕ Tạo Phòng")]),
        ]
        created_cats = 0
        created_chs = 0
        existing_cats = {c.name: c for c in guild.categories}
        for cat_name, channels in layout:
            cat = existing_cats.get(cat_name)
            if cat is None:
                cat = await guild.create_category(cat_name)
                created_cats += 1
                await asyncio.sleep(0.3)
            existing_names = {c.name for c in cat.channels}
            for kind, cname in channels:
                if cname in existing_names:
                    continue
                if kind == "text":
                    await guild.create_text_channel(cname, category=cat)
                else:
                    await guild.create_voice_channel(cname, category=cat)
                created_chs += 1
                await asyncio.sleep(0.3)

        return f"✅ Đã setup xong server **{guild.name}**: tạo mới **{created_roles}** role, **{created_cats}** danh mục, **{created_chs}** kênh."

    @commands.command(name="setupserver", aliases=["setup_server"])
    @commands.guild_only()
    async def setupserver(self, ctx):
        """(Owner / Admin server) Tự động setup role, danh mục và kênh cho server"""
        if not self._can_setup_server(ctx.author, ctx.guild):
            return await ctx.send("❌ Chỉ Chủ server, Admin hoặc Owner bot mới dùng được lệnh này.")
        if not ctx.guild.me.guild_permissions.administrator:
            return await ctx.send(
                "❌ Bot chưa có quyền **Administrator (Quản trị viên)**! "
                "Vui lòng cấp quyền cao nhất cho bot rồi chạy lại `t!setupserver`."
            )
        await ctx.send(
            "⚠️ Lệnh này sẽ tạo các Role và Kênh mẫu vào server hiện tại. Bấm nút để xác nhận:",
            view=ConfirmSetupView(self, ctx.author.id),
        )

    @app_commands.command(name="setupserver", description="Auto-setup roles, categories, and channels (requires Administrator)")
    async def slash_setupserver(self, interaction: discord.Interaction):
        if not isinstance(interaction.user, discord.Member) or not self._can_setup_server(interaction.user, interaction.guild):
            return await interaction.response.send_message("❌ Only Server Owner, Admin, or Bot Owner can use this.", ephemeral=True)
        if not interaction.guild.me.guild_permissions.administrator:
            return await interaction.response.send_message(
                "❌ Bot needs **Administrator** permission first!", ephemeral=True
            )
        await interaction.response.send_message(
            "⚠️ Confirm auto-setup for this server:",
            view=ConfirmSetupView(self, interaction.user.id),
        )

    async def _run_clone(self, src: discord.Guild, dst: discord.Guild) -> str:
        if not dst.me.guild_permissions.administrator:
            return "❌ Bot cần quyền **Administrator** ở server đích để clone!"

        # 1) Clone roles (từ dưới lên trên, bỏ qua @everyone và managed bot roles)
        role_map: dict[int, discord.Role] = {src.default_role.id: dst.default_role}
        roles_to_clone = [r for r in src.roles if not r.is_default() and not r.managed]
        created_roles = 0
        for r in roles_to_clone:
            try:
                nr = await dst.create_role(
                    name=r.name,
                    permissions=r.permissions,
                    color=r.color,
                    hoist=r.hoist,
                    mentionable=r.mentionable,
                    reason=f"Clone từ {src.name}",
                )
                role_map[r.id] = nr
                created_roles += 1
                await asyncio.sleep(0.35)
            except Exception:
                pass

        def _map_overwrites(overwrites: dict) -> dict:
            mapped = {}
            for target, ow in overwrites.items():
                if isinstance(target, discord.Role) and target.id in role_map:
                    mapped[role_map[target.id]] = ow
                elif isinstance(target, discord.Member):
                    m = dst.get_member(target.id)
                    if m:
                        mapped[m] = ow
            return mapped

        # 2) Clone categories
        cat_map: dict[int, discord.CategoryChannel] = {}
        created_cats = 0
        for cat in sorted(src.categories, key=lambda c: c.position):
            try:
                nc = await dst.create_category(
                    name=cat.name,
                    overwrites=_map_overwrites(cat.overwrites),
                    reason=f"Clone từ {src.name}",
                )
                cat_map[cat.id] = nc
                created_cats += 1
                await asyncio.sleep(0.35)
            except Exception:
                pass

        # 3) Clone text & voice channels
        created_chs = 0
        for ch in sorted(src.channels, key=lambda c: c.position):
            if isinstance(ch, discord.CategoryChannel):
                continue
            parent = cat_map.get(ch.category_id) if ch.category_id else None
            ow = _map_overwrites(ch.overwrites)
            try:
                if isinstance(ch, discord.TextChannel):
                    await dst.create_text_channel(
                        name=ch.name,
                        category=parent,
                        topic=ch.topic,
                        slowmode_delay=ch.slowmode_delay,
                        nsfw=ch.nsfw,
                        overwrites=ow,
                        reason=f"Clone từ {src.name}",
                    )
                    created_chs += 1
                elif isinstance(ch, discord.VoiceChannel):
                    await dst.create_voice_channel(
                        name=ch.name,
                        category=parent,
                        bitrate=min(ch.bitrate, dst.bitrate_limit),
                        user_limit=ch.user_limit,
                        overwrites=ow,
                        reason=f"Clone từ {src.name}",
                    )
                    created_chs += 1
                await asyncio.sleep(0.35)
            except Exception:
                pass

        return (
            f"✅ Đã clone từ **{src.name}** → **{dst.name}**: "
            f"**{created_roles}** roles, **{created_cats}** danh mục, **{created_chs}** kênh."
        )

    @commands.command(name="cloneserver", aliases=["clone_server"])
    @commands.guild_only()
    async def cloneserver(self, ctx, source_guild_id: int):
        """(Owner bot) Clone toàn bộ role, danh mục, kênh từ server nguồn sang server hiện tại"""
        if not self._is_bot_owner(ctx.author.id):
            return
        src = self.bot.get_guild(source_guild_id)
        if not src:
            return await ctx.send(f"❌ Bot không ở trong server có ID `{source_guild_id}`.")
        if src.id == ctx.guild.id:
            return await ctx.send("❌ Server nguồn và server đích không được trùng nhau.")

        msg = await ctx.send(f"⏳ Đang clone cấu trúc từ **{src.name}** sang **{ctx.guild.name}**...")
        res = await self._run_clone(src, ctx.guild)
        await msg.edit(content=res)

    @app_commands.command(name="cloneserver", description="(Bot Owner) Clone roles, categories, and channels from another server")
    async def slash_cloneserver(self, interaction: discord.Interaction, source_guild_id: str):
        if not self._is_bot_owner(interaction.user.id):
            return await interaction.response.send_message("❌ Bot Owner only.", ephemeral=True)
        try:
            sid = int(source_guild_id.strip())
        except ValueError:
            return await interaction.response.send_message("❌ Invalid `source_guild_id`.", ephemeral=True)
        src = self.bot.get_guild(sid)
        if not src:
            return await interaction.response.send_message(f"❌ Bot is not in server `{sid}`.", ephemeral=True)
        await interaction.response.defer()
        res = await self._run_clone(src, interaction.guild)
        await interaction.followup.send(res)

    @commands.command(name="sync")
    async def sync_tree(self, ctx):
        """(Owner bot) Đồng bộ toàn bộ Slash Commands lên Discord"""
        if not self._is_bot_owner(ctx.author.id):
            return
        try:
            synced = await self.bot.tree.sync()
        except discord.HTTPException as e:
            if e.code == 50240:
                remote = await self.bot.tree.fetch_commands()
                for cmd in remote:
                    if getattr(cmd.type, "value", cmd.type) == 4:
                        await self.bot.http.delete_global_command(self.bot.application_id, cmd.id)
                synced = await self.bot.tree.sync()
            else:
                raise
        await ctx.send(f"🔄 Đã đồng bộ **{len(synced)}** Slash Commands lên Discord.")


async def setup(bot):
    await bot.add_cog(ServerManageCog(bot))
