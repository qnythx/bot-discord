from __future__ import annotations

import asyncio
import json
import os
import platform
import secrets
import shutil
import socket
import time
from typing import Optional

import discord
from aiohttp import web
from discord.ext import commands

OWNER_ID = 1278867909229285448
API_PORT = int(os.getenv("BOT_API_PORT", "8080"))
API_CONFIG_FILE = "bot_api_config.json"


def _get_local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def _read_proc_meminfo() -> Optional[dict]:
    try:
        if not os.path.exists("/proc/meminfo"):
            return None
        info: dict[str, int] = {}
        with open("/proc/meminfo", "r", encoding="utf-8") as f:
            for line in f:
                if ":" not in line:
                    continue
                k, v = line.split(":", 1)
                parts = v.strip().split()
                if parts and parts[0].isdigit():
                    info[k] = int(parts[0]) * 1024
        total = info.get("MemTotal", 0)
        if total <= 0:
            return None
        avail = info.get("MemAvailable", info.get("MemFree", 0))
        used = max(0, total - avail)
        return {
            "total_mb": round(total / (1024 * 1024), 1),
            "used_mb": round(used / (1024 * 1024), 1),
            "percent": round(used / total * 100.0, 1),
        }
    except Exception:
        return None


async def _read_tablet_battery() -> Optional[dict]:
    try:
        if shutil.which("termux-battery-status"):
            proc = await asyncio.create_subprocess_exec(
                "termux-battery-status",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=5.0)
            except asyncio.TimeoutError:
                proc.kill()
                stdout = b""
            if proc.returncode == 0 and stdout:
                data = json.loads(stdout.decode("utf-8", errors="ignore"))
                if isinstance(data, dict) and "percentage" in data:
                    return data
    except Exception:
        pass
    return None


class BotAPICog(commands.Cog, name="BotAPI"):
    """REST API riêng cho bot (chạy bằng aiohttp.web, bảo vệ bằng API Key)."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        if not hasattr(bot, "_start_time"):
            bot._start_time = time.time()
        self.api_key: str = os.getenv("BOT_API_KEY", "")
        self.enabled: bool = True
        self._runner: Optional[web.AppRunner] = None
        self._error: Optional[str] = None
        self._load_config()
        if not self.api_key:
            self.api_key = secrets.token_urlsafe(24)
            self._save_config()

    def _is_owner(self, user_id: int) -> bool:
        if user_id == OWNER_ID:
            return True
        if self.bot.owner_id is not None and user_id == self.bot.owner_id:
            return True
        if self.bot.owner_ids is not None and user_id in self.bot.owner_ids:
            return True
        return False

    def _load_config(self):
        if os.path.exists(API_CONFIG_FILE):
            try:
                with open(API_CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    if not self.api_key and data.get("api_key"):
                        self.api_key = str(data["api_key"])
                    if "enabled" in data:
                        self.enabled = bool(data["enabled"])
            except Exception:
                pass

    def _save_config(self):
        try:
            if shutil.disk_usage(".").free < 65536:
                return
            tmp = API_CONFIG_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"api_key": self.api_key, "enabled": self.enabled}, f, indent=2)
            os.replace(tmp, API_CONFIG_FILE)
        except Exception:
            pass

    def _extract_key(self, request: web.Request) -> str:
        auth = request.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            return auth[7:].strip()
        x_key = request.headers.get("X-API-Key", "")
        if x_key:
            return x_key.strip()
        return request.query.get("key", "").strip()

    def _check_auth(self, request: web.Request) -> Optional[web.Response]:
        if not self.enabled:
            return web.json_response({"ok": False, "error": "api_disabled"}, status=503)
        provided = self._extract_key(request)
        if not provided or not secrets.compare_digest(provided, self.api_key):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        return None

    async def _read_json(self, request: web.Request) -> dict:
        try:
            body = await request.json()
            return body if isinstance(body, dict) else {}
        except Exception:
            return {}

    # ==================== ENDPOINTS ====================

    async def ep_health(self, request: web.Request) -> web.Response:
        return web.json_response({
            "ok": True,
            "service": "quantra-bot-api",
            "uptime_seconds": int(time.time() - getattr(self.bot, "_start_time", time.time())),
        })

    async def ep_status(self, request: web.Request) -> web.Response:
        err = self._check_auth(request)
        if err:
            return err

        now = time.time()
        start_time = getattr(self.bot, "_start_time", now)
        du = shutil.disk_usage(".")
        load_avg = list(os.getloadavg()) if hasattr(os, "getloadavg") else None

        return web.json_response({
            "ok": True,
            "bot": {
                "name": str(self.bot.user) if self.bot.user else None,
                "id": str(self.bot.user.id) if self.bot.user else None,
                "uptime_seconds": int(now - start_time),
                "ping_ms": round(self.bot.latency * 1000),
                "guilds": len(self.bot.guilds),
                "users": sum((g.member_count or 0) for g in self.bot.guilds),
                "cogs": len(self.bot.cogs),
                "commands": len(self.bot.commands),
            },
            "system": {
                "os": f"{platform.system()} {platform.machine()}",
                "python": platform.python_version(),
                "discord_py": discord.__version__,
                "ram": _read_proc_meminfo(),
                "disk": {
                    "total_gb": round(du.total / (1024 ** 3), 2),
                    "used_gb": round(du.used / (1024 ** 3), 2),
                    "free_gb": round(du.free / (1024 ** 3), 2),
                    "percent": round(du.used / du.total * 100.0, 1) if du.total else 0.0,
                },
                "load_avg": load_avg,
            },
        })

    async def ep_guilds(self, request: web.Request) -> web.Response:
        err = self._check_auth(request)
        if err:
            return err
        items = [
            {
                "id": str(g.id),
                "name": g.name,
                "member_count": g.member_count,
            }
            for g in self.bot.guilds
        ]
        return web.json_response({"ok": True, "count": len(items), "guilds": items})

    async def ep_battery_tablet(self, request: web.Request) -> web.Response:
        err = self._check_auth(request)
        if err:
            return err
        bat = await _read_tablet_battery()
        if not bat:
            return web.json_response({"ok": False, "error": "battery_unavailable"}, status=404)
        return web.json_response({"ok": True, "battery": bat})

    async def ep_battery_phone_get(self, request: web.Request) -> web.Response:
        err = self._check_auth(request)
        if err:
            return err
        status_cog = self.bot.get_cog("Status")
        data = getattr(status_cog, "phone_data", None) if status_cog else None
        if not data and os.path.exists("phone_battery.json"):
            try:
                with open("phone_battery.json", "r", encoding="utf-8") as f:
                    raw = json.load(f)
                data = raw.get("latest") if isinstance(raw, dict) else None
            except Exception:
                pass
        if not data:
            return web.json_response({"ok": False, "error": "no_phone_data"}, status=404)
        return web.json_response({"ok": True, "phone": data})

    async def ep_battery_phone_post(self, request: web.Request) -> web.Response:
        err = self._check_auth(request)
        if err:
            return err
        body = await self._read_json(request)
        raw_pct = body.get("level", body.get("percentage", body.get("battery")))
        if raw_pct is None:
            return web.json_response({"ok": False, "error": "missing_level"}, status=400)
        try:
            pct = max(0, min(100, int(round(float(raw_pct)))))
        except (TypeError, ValueError):
            return web.json_response({"ok": False, "error": "invalid_level"}, status=400)

        is_charging = str(body.get("charging", False)).lower() in ("1", "true", "yes", "on")
        temp_val = None
        if body.get("temp", body.get("temperature")) not in (None, ""):
            try:
                temp_val = float(body.get("temp", body.get("temperature")))
            except (TypeError, ValueError):
                temp_val = None
        name = str(body.get("name") or "Điện thoại").strip()[:50]

        status_cog = self.bot.get_cog("Status")
        if status_cog is not None and hasattr(status_cog, "_update_phone_data"):
            status_cog._update_phone_data(pct, is_charging, temp_val, name)
        return web.json_response({"ok": True, "percentage": pct, "charging": is_charging, "temperature": temp_val})

    async def ep_send_message(self, request: web.Request) -> web.Response:
        err = self._check_auth(request)
        if err:
            return err
        body = await self._read_json(request)
        cid_raw = str(body.get("channel_id", "")).strip()
        content = str(body.get("content", "")).strip()
        if not cid_raw.isdigit() or not content:
            return web.json_response({"ok": False, "error": "missing_channel_id_or_content"}, status=400)

        ch = self.bot.get_channel(int(cid_raw))
        if ch is None:
            try:
                ch = await self.bot.fetch_channel(int(cid_raw))
            except discord.HTTPException:
                return web.json_response({"ok": False, "error": "channel_not_found"}, status=404)
        try:
            sent = await ch.send(content[:2000])
            return web.json_response({"ok": True, "message_id": str(sent.id)})
        except Exception as e:
            return web.json_response({"ok": False, "error": str(e)}, status=500)

    async def ep_send_dm(self, request: web.Request) -> web.Response:
        err = self._check_auth(request)
        if err:
            return err
        body = await self._read_json(request)
        uid_raw = str(body.get("user_id", "")).strip()
        content = str(body.get("content", "")).strip()
        if not uid_raw.isdigit() or not content:
            return web.json_response({"ok": False, "error": "missing_user_id_or_content"}, status=400)
        try:
            user = self.bot.get_user(int(uid_raw)) or await self.bot.fetch_user(int(uid_raw))
            sent = await user.send(content[:2000])
            return web.json_response({"ok": True, "message_id": str(sent.id)})
        except Exception as e:
            return web.json_response({"ok": False, "error": str(e)}, status=500)

    async def ep_economy(self, request: web.Request) -> web.Response:
        err = self._check_auth(request)
        if err:
            return err
        uid_raw = request.match_info.get("user_id", "").strip()
        if not uid_raw.isdigit():
            return web.json_response({"ok": False, "error": "invalid_user_id"}, status=400)
        eco = getattr(self.bot, "economy", None)
        if not isinstance(eco, dict):
            return web.json_response({"ok": False, "error": "economy_unavailable"}, status=404)
        uid = int(uid_raw)
        bal = eco.get(uid, eco.get(str(uid), 0))
        return web.json_response({"ok": True, "user_id": str(uid), "balance": bal})

    async def ep_reload_cog(self, request: web.Request) -> web.Response:
        err = self._check_auth(request)
        if err:
            return err
        body = await self._read_json(request)
        cog_name = str(body.get("cog", "")).strip()
        if not cog_name:
            return web.json_response({"ok": False, "error": "missing_cog"}, status=400)
        ext = cog_name if cog_name.startswith("cogs.") else f"cogs.{cog_name}"
        try:
            if ext in self.bot.extensions:
                await self.bot.reload_extension(ext)
                return web.json_response({"ok": True, "action": "reloaded", "extension": ext})
            await self.bot.load_extension(ext)
            return web.json_response({"ok": True, "action": "loaded", "extension": ext})
        except Exception as e:
            return web.json_response({"ok": False, "error": f"{type(e).__name__}: {e}"}, status=500)

    # ==================== SERVER LIFECYCLE ====================

    async def _start_server(self):
        try:
            app = web.Application()
            app.router.add_get("/api/health", self.ep_health)
            app.router.add_get("/api/status", self.ep_status)
            app.router.add_get("/api/guilds", self.ep_guilds)
            app.router.add_get("/api/battery/tablet", self.ep_battery_tablet)
            app.router.add_get("/api/battery/phone", self.ep_battery_phone_get)
            app.router.add_post("/api/battery/phone", self.ep_battery_phone_post)
            app.router.add_post("/api/send", self.ep_send_message)
            app.router.add_post("/api/dm", self.ep_send_dm)
            app.router.add_get("/api/economy/{user_id}", self.ep_economy)
            app.router.add_post("/api/reload", self.ep_reload_cog)

            runner = web.AppRunner(app)
            await runner.setup()
            site = web.TCPSite(runner, "0.0.0.0", API_PORT)
            await site.start()
            self._runner = runner
            self._error = None
        except Exception as e:
            self._error = f"{type(e).__name__}: {e}"

    async def cog_load(self):
        await self._start_server()

    async def cog_unload(self):
        if self._runner is not None:
            try:
                await self._runner.cleanup()
            except Exception:
                pass
            self._runner = None

    # ==================== DISCORD COMMANDS ====================

    @commands.command(name="api", aliases=["apiinfo"])
    async def api_info(self, ctx: commands.Context):
        """(Owner) Xem trạng thái & danh sách endpoint của Bot API."""
        if not self._is_owner(ctx.author.id):
            return
        ip = _get_local_ip()
        status_txt = "🟢 Đang chạy" if (self._runner and self.enabled) else (
            "⏸️ Đang tắt" if not self.enabled else f"🔴 Lỗi: `{self._error}`"
        )
        embed = discord.Embed(
            title="🔌 Quán Trà Bot API",
            description=f"Trạng thái: **{status_txt}**\nĐịa chỉ nội bộ: `http://{ip}:{API_PORT}`",
            color=discord.Color.green() if (self._runner and self.enabled) else discord.Color.orange(),
        )
        embed.add_field(
            name="Endpoints",
            value=(
                "• `GET /api/health` *(công khai)*\n"
                "• `GET /api/status` — uptime, ping, RAM, disk, CPU\n"
                "• `GET /api/guilds` — danh sách server\n"
                "• `GET /api/battery/tablet` — pin máy tính bảng\n"
                "• `GET /api/battery/phone` — pin điện thoại\n"
                "• `POST /api/battery/phone` — cập nhật pin ĐT\n"
                "• `GET /api/economy/{user_id}` — số dư xu\n"
                "• `POST /api/send` — gửi tin nhắn vào kênh\n"
                "• `POST /api/dm` — gửi DM cho user\n"
                "• `POST /api/reload` — reload cog từ xa"
            ),
            inline=False,
        )
        embed.set_footer(text="Lấy API Key qua DM: t!apikey • Đổi key: t!apikey reset")
        await ctx.send(embed=embed)

    @commands.command(name="apikey")
    async def api_key_cmd(self, ctx: commands.Context, action: Optional[str] = None):
        """(Owner) Gửi API Key & lệnh mẫu qua DM. Dùng 'reset' để tạo key mới."""
        if not self._is_owner(ctx.author.id):
            return
        if action and action.lower() == "reset":
            self.api_key = secrets.token_urlsafe(24)
            self._save_config()

        ip = _get_local_ip()
        msg = (
            f"🔑 **Bot API Key** (tuyệt đối không chia sẻ):\n"
            f"||`{self.api_key}`||\n\n"
            f"**Ví dụ gọi API (`X-API-Key` hoặc `Authorization: Bearer <key>`):**\n"
            f"```bash\n"
            f'curl -H "X-API-Key: {self.api_key}" http://{ip}:{API_PORT}/api/status\n'
            f"```\n"
            f"Muốn gọi từ ngoài Internet (4G/web): chạy thêm **Cloudflare Tunnel** (`cloudflared`) hoặc **Tailscale** trỏ vào cổng `{API_PORT}`."
        )
        try:
            await ctx.author.send(msg)
            if ctx.guild:
                await ctx.send("📩 Đã gửi **API Key** vào DM của bạn (giữ bí mật nhé!).")
        except discord.HTTPException:
            await ctx.send("❌ Không gửi được DM — hãy bật cho phép nhận DM từ server.")

    @commands.command(name="apitoggle")
    async def api_toggle(self, ctx: commands.Context, mode: Optional[str] = None):
        """(Owner) Bật/tắt xác thực xử lý request trên Bot API."""
        if not self._is_owner(ctx.author.id):
            return
        if mode is None:
            self.enabled = not self.enabled
        elif mode.lower() in ("on", "bat", "1", "true"):
            self.enabled = True
        elif mode.lower() in ("off", "tat", "0", "false"):
            self.enabled = False
        self._save_config()
        await ctx.send(f"🔌 Bot API hiện đang **{'BẬT' if self.enabled else 'TẮT'}**.")


async def setup(bot: commands.Bot):
    await bot.add_cog(BotAPICog(bot))
