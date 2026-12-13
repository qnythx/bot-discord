import base64
import datetime
import json
import os
import re
import shutil
import traceback

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands, tasks


GH_CONFIG_FILE = "github_config.json"
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Không push file nhạy cảm chứa token/cookie lên GitHub
SKIP_FILES = {"github_config.json", "cookies.txt", ".env"}
SKIP_PREFIXES = ("cookies", ".pip_tmp", ".audio_cache", "__pycache__", "music", ".git")


class GitHubSyncCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.repo: str = os.getenv("GITHUB_REPO", "")
        self.branch: str = os.getenv("GITHUB_BRANCH", "main")
        self.token: str = os.getenv("GITHUB_TOKEN", "")
        self._http: aiohttp.ClientSession | None = None
        self._load_config()
        self.auto_backup_loop.start()

    async def cog_load(self):
        self._http = aiohttp.ClientSession()

    async def cog_unload(self):
        self.auto_backup_loop.cancel()
        if self._http:
            await self._http.close()

    def _is_owner(self, user_id: int) -> bool:
        if self.bot.owner_id is not None and user_id == self.bot.owner_id:
            return True
        if self.bot.owner_ids is not None and user_id in self.bot.owner_ids:
            return True
        return False

    def _load_config(self):
        if os.path.exists(GH_CONFIG_FILE):
            try:
                with open(GH_CONFIG_FILE, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                self.repo = cfg.get("repo", self.repo)
                self.branch = cfg.get("branch", self.branch) or "main"
                self.token = cfg.get("token", self.token)
            except Exception as e:
                print(f"[github_sync] loi tai {GH_CONFIG_FILE}: {e}")

    def _save_config(self):
        try:
            if shutil.disk_usage(".").free < 65536:
                return
            with open(GH_CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump({"repo": self.repo, "branch": self.branch, "token": self.token}, f, indent=2)
        except Exception:
            pass

    def _configured(self) -> bool:
        return bool(self.repo and self.token and "/" in self.repo)

    async def _gh_put_file(self, rel_path: str, content_bytes: bytes, message: str):
        if not self._http or not self._configured():
            return False, "Chưa cấu hình GitHub"
        api_url = f"https://api.github.com/repos/{self.repo}/contents/{rel_path}"
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "QuanTraBot",
        }
        sha = None
        async with self._http.get(api_url, params={"ref": self.branch}, headers=headers, timeout=aiohttp.ClientTimeout(total=12)) as r:
            if r.status == 200:
                data = await r.json()
                sha = data.get("sha")
                if data.get("encoding") == "base64":
                    remote_b64 = data.get("content", "").replace("\n", "")
                    local_b64 = base64.b64encode(content_bytes).decode()
                    if remote_b64 == local_b64:
                        return True, "unchanged"

        payload = {
            "message": message,
            "content": base64.b64encode(content_bytes).decode(),
            "branch": self.branch,
        }
        if sha:
            payload["sha"] = sha

        async with self._http.put(api_url, json=payload, headers=headers, timeout=aiohttp.ClientTimeout(total=20)) as r:
            if r.status in (200, 201):
                return True, "updated"
            body = await r.text()
            return False, f"HTTP {r.status}: {body[:180]}"

    def _collect_project_files(self) -> list[tuple[str, str]]:
        collected = []
        for root, dirs, files in os.walk(ROOT_DIR):
            dirs[:] = [d for d in dirs if not d.startswith(SKIP_PREFIXES) and d != ".git"]
            for fname in files:
                if fname in SKIP_FILES or fname.startswith(SKIP_PREFIXES) or fname.endswith((".pyc", ".tmp")):
                    continue
                if not fname.endswith((".py", ".json", ".txt", ".md")) and fname not in (".gitignore", ".env.example"):
                    continue
                full = os.path.join(root, fname)
                rel = os.path.relpath(full, ROOT_DIR).replace("\\", "/")
                collected.append((rel, full))
        return collected

    async def run_full_backup(self, reason: str = "Auto backup") -> tuple[int, int, str]:
        if not self._configured():
            return 0, 0, "Chưa cấu hình GitHub (`t!ghsetup <owner/repo> <branch> <token>`)."
        files = self._collect_project_files()
        ok_cnt, err_cnt, last_err = 0, 0, ""
        ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        for rel, full in files:
            try:
                with open(full, "rb") as f:
                    data = f.read()
                if rel.endswith(".py"):
                    text = data.decode("utf-8", errors="ignore")
                    text = re.sub(
                        r'BOT_TOKEN\s*=\s*["\'][^"\']+["\']',
                        'BOT_TOKEN = "YOUR_DISCORD_BOT_TOKEN_HERE"',
                        text,
                    )
                    data = text.encode("utf-8")
                ok, info = await self._gh_put_file(rel, data, f"{reason}: {rel} ({ts})")
                if ok:
                    ok_cnt += 1
                else:
                    err_cnt += 1
                    last_err = f"{rel}: {info}"
            except Exception as e:
                err_cnt += 1
                last_err = f"{rel}: {e}"
        return ok_cnt, err_cnt, last_err

    @tasks.loop(hours=6)
    async def auto_backup_loop(self):
        if self._configured():
            await self.run_full_backup("Scheduled 6h backup")

    @auto_backup_loop.before_loop
    async def before_auto_backup(self):
        await self.bot.wait_until_ready()

    @commands.Cog.listener()
    async def on_command_error(self, ctx, error):
        if not self._configured():
            return
        # Chỉ ghi các lỗi code thực sự (bỏ qua lỗi nhập thiếu tham số / cooldown)
        ignored = (commands.CommandNotFound, commands.CommandOnCooldown, commands.MissingRequiredArgument, commands.BadArgument, commands.MissingPermissions)
        if isinstance(error, ignored):
            return

        now = datetime.datetime.now(datetime.timezone.utc)
        date_str = now.strftime("%Y-%m-%d")
        rel_path = f"errors/error_{date_str}.log"
        tb_text = "".join(traceback.format_exception(type(error), error, error.__traceback__))
        entry = (
            f"\n[{now.isoformat()}] cmd={getattr(ctx.command, 'name', '?')} "
            f"user={ctx.author} ({ctx.author.id}) guild={getattr(ctx.guild, 'id', 'DM')}\n{tb_text}\n"
        )

        # Lấy nội dung log cũ trên GitHub (nếu có) để nối thêm
        existing = ""
        api_url = f"https://api.github.com/repos/{self.repo}/contents/{rel_path}"
        headers = {"Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json", "User-Agent": "QuanTraBot"}
        try:
            async with self._http.get(api_url, params={"ref": self.branch}, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as r:
                if r.status == 200:
                    data = await r.json()
                    if data.get("encoding") == "base64":
                        existing = base64.b64decode(data.get("content", "")).decode("utf-8", errors="ignore")
            new_content = (existing + entry)[-90000:]
            await self._gh_put_file(rel_path, new_content.encode("utf-8"), f"Log error {getattr(ctx.command, 'name', '')}")
        except Exception:
            pass

    @commands.command(name="ghsetup")
    async def ghsetup(self, ctx, repo: str, branch: str, token: str):
        """(Owner bot) Cấu hình repo GitHub để backup & lưu log lỗi.
        VD: t!ghsetup user/my-bot main ghp_xxx
        """
        if not self._is_owner(ctx.author.id):
            return
        try:
            await ctx.message.delete()
        except Exception:
            pass
        self.repo = repo.strip()
        self.branch = branch.strip()
        self.token = token.strip()
        self._save_config()
        await ctx.send(f"✅ Đã lưu cấu hình GitHub: `{self.repo}` (nhánh `{self.branch}`). Tin nhắn chứa token đã được xóa để bảo mật.")

    @commands.command(name="ghbackup", aliases=["backupgh"])
    async def ghbackup(self, ctx):
        """(Owner bot) Đẩy toàn bộ code & dữ liệu bot lên GitHub ngay lập tức"""
        if not self._is_owner(ctx.author.id):
            return
        msg = await ctx.send("⏳ Đang backup toàn bộ file bot lên GitHub...")
        ok, err, last_err = await self.run_full_backup("Manual backup")
        if ok == 0 and last_err and "Chưa cấu hình" in last_err:
            return await msg.edit(content=f"❌ {last_err}")
        text = f"✅ Backup GitHub hoàn tất (`{self.repo}`): **{ok}** file thành công, **{err}** lỗi."
        if last_err:
            text += f"\nLỗi gần nhất: `{last_err}`"
        await msg.edit(content=text)

    @app_commands.command(name="ghbackup", description="(Bot Owner) Backup all bot files to configured GitHub repository")
    async def slash_ghbackup(self, interaction: discord.Interaction):
        if not self._is_owner(interaction.user.id):
            return await interaction.response.send_message("❌ Bot Owner only.", ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        ok, err, last_err = await self.run_full_backup("Slash backup")
        text = f"✅ Backup GitHub (`{self.repo}`): **{ok}** ok, **{err}** errors."
        if last_err:
            text += f"\nLast error: `{last_err}`"
        await interaction.followup.send(text, ephemeral=True)


async def setup(bot):
    await bot.add_cog(GitHubSyncCog(bot))
