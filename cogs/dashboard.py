"""Web Frontend Dashboard nội bộ cho bot Quán Trà (cổng 8081, bảo vệ bằng token)."""

from __future__ import annotations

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
from discord import app_commands
from discord.ext import commands

OWNER_ID = 1278867909229285448
DASH_PORT = int(os.getenv("BOT_DASH_PORT", "8081"))
DASH_CONFIG_FILE = "dashboard_config.json"

SENSITIVE_FILES = [
    ".env",
    "mail_accounts.json",
    "announce_webhooks.json",
    "github_config.json",
    "bot_api_config.json",
    "dashboard_config.json",
    "phone_battery.json",
    "auto_apply_config.json",
    "noprefix_config.json",
]


def _get_local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def _read_ram() -> Optional[dict]:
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


DASHBOARD_HTML = r"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Quán Trà • Dashboard</title>
<style>
  :root{--bg:#0f1117;--card:#181b25;--border:#262b3a;--text:#e6e9f2;--muted:#8f98b2;--accent:#5865f2;--ok:#3ba55d;--warn:#faa61a;--bad:#ed4245}
  *{box-sizing:border-box;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
  body{margin:0;background:var(--bg);color:var(--text);padding:16px;max-width:960px;margin-inline:auto}
  header{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:16px}
  h1{margin:0;font-size:1.35rem}
  .badge{padding:4px 10px;border-radius:999px;font-size:.8rem;background:#1f3326;color:#7ee2a0;border:1px solid #2c5238}
  .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:10px;margin-bottom:16px}
  .card{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:14px}
  .label{color:var(--muted);font-size:.78rem;margin-bottom:4px}
  .val{font-size:1.25rem;font-weight:700}
  h2{margin:0 0 10px;font-size:1rem}
  .row{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}
  input,select,textarea,button{border-radius:10px;border:1px solid var(--border);background:#10131b;color:var(--text);padding:9px 11px;font-size:.92rem}
  input,select,textarea{flex:1;min-width:140px}
  textarea{width:100%;min-height:66px;resize:vertical}
  button{background:var(--accent);border:none;font-weight:600;cursor:pointer;padding:9px 14px}
  button.sec{background:#252a38}
  button:active{transform:scale(.98)}
  .log{margin-top:8px;font-size:.85rem;color:var(--muted);white-space:pre-wrap}
  .sec-item{display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid #202433;font-size:.88rem}
  .sec-item:last-child{border-bottom:none}
  .ok{color:#7ee2a0}.warn{color:#ffd166}
  .two{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px;margin-bottom:12px}
</style>
</head>
<body>
<header>
  <h1>🍵 Quán Trà • Dashboard</h1>
  <span class="badge" id="botName">Đang tải...</span>
</header>

<div class="grid">
  <div class="card"><div class="label">Ping</div><div class="val" id="ping">-</div></div>
  <div class="card"><div class="label">Uptime</div><div class="val" id="uptime">-</div></div>
  <div class="card"><div class="label">Servers</div><div class="val" id="guilds">-</div></div>
  <div class="card"><div class="label">Users</div><div class="val" id="users">-</div></div>
  <div class="card"><div class="label">Cogs / Lệnh</div><div class="val" id="cogs">-</div></div>
  <div class="card"><div class="label">RAM</div><div class="val" id="ram">-</div></div>
  <div class="card"><div class="label">Ổ đĩa</div><div class="val" id="disk">-</div></div>
</div>

<div class="two">
  <div class="card">
    <h2>🔄 Reload Cog</h2>
    <div class="row">
      <select id="cogSelect"><option value="all">Tất cả cogs</option></select>
      <button onclick="reloadCog()">Reload</button>
    </div>
    <div class="log" id="reloadLog"></div>
  </div>

  <div class="card">
    <h2>🟢 Trạng thái bot</h2>
    <div class="row">
      <select id="statusMode">
        <option value="online">Online</option>
        <option value="idle">Idle</option>
        <option value="dnd">DND</option>
      </select>
      <select id="actType">
        <option value="streaming">Streaming</option>
        <option value="playing">Playing</option>
        <option value="listening">Listening</option>
        <option value="watching">Watching</option>
      </select>
    </div>
    <div class="row">
      <input id="actText" placeholder="Quán Trà • t!help">
      <button onclick="setPresence()">Cập nhật</button>
    </div>
    <div class="log" id="presenceLog"></div>
  </div>
</div>

<div class="two">
  <div class="card">
    <h2>💬 Gửi tin nhắn nhanh</h2>
    <div class="row">
      <input id="channelId" placeholder="Channel ID">
    </div>
    <textarea id="msgText" placeholder="Nội dung tin nhắn..."></textarea>
    <div class="row" style="margin-top:8px;margin-bottom:0">
      <button onclick="sendMsg()">Gửi</button>
    </div>
    <div class="log" id="sendLog"></div>
  </div>

  <div class="card">
    <h2>🛡️ Kiểm tra file cấu hình nhạy cảm</h2>
    <div id="secList" class="log">Đang quét...</div>
  </div>
</div>

<script>
const TOKEN = new URLSearchParams(location.search).get("token") || "";
const hdr = () => ({"X-Dash-Token": TOKEN, "Content-Type": "application/json"});

function fmtUp(s){
  const d=Math.floor(s/86400),h=Math.floor((s%86400)/3600),m=Math.floor((s%3600)/60);
  return (d?d+"d ":"")+h+"h "+m+"m";
}

async function api(path, opts={}){
  const r = await fetch(path + (path.includes("?")?"&":"?") + "token=" + encodeURIComponent(TOKEN), {
    ...opts,
    headers: {...hdr(), ...(opts.headers||{})}
  });
  return r.json();
}

async function refresh(){
  const d = await api("/dash/api/state");
  if(!d.ok){document.getElementById("botName").textContent="Token không hợp lệ";return;}
  document.getElementById("botName").textContent = d.bot.name || "Online";
  document.getElementById("ping").textContent = d.bot.ping_ms + " ms";
  document.getElementById("uptime").textContent = fmtUp(d.bot.uptime_seconds);
  document.getElementById("guilds").textContent = d.bot.guilds;
  document.getElementById("users").textContent = d.bot.users;
  document.getElementById("cogs").textContent = d.bot.cogs + " / " + d.bot.commands;
  document.getElementById("ram").textContent = d.system.ram ? d.system.ram.percent + "%" : "N/A";
  document.getElementById("disk").textContent = d.system.disk.percent + "%";

  const sel = document.getElementById("cogSelect");
  const cur = sel.value || "all";
  if(sel.options.length <= 1){
    d.extensions.forEach(ext=>{
      const o=document.createElement("option");o.value=ext;o.textContent=ext;sel.appendChild(o);
    });
    sel.value = cur;
  }

  const sec = document.getElementById("secList");
  sec.innerHTML = d.security.map(x=>
    `<div class="sec-item"><span>${x.file}</span><span class="${x.exists?'warn':'ok'}">${x.exists?'Đang tồn tại cục bộ (giữ kín)':'Không có'}</span></div>`
  ).join("");
}

async function reloadCog(){
  const ext = document.getElementById("cogSelect").value;
  const log = document.getElementById("reloadLog");
  log.textContent = "Đang reload...";
  const d = await api("/dash/api/reload", {method:"POST", body:JSON.stringify({cog:ext})});
  log.textContent = d.ok ? ("✅ Xong: " + JSON.stringify(d.reloaded || d.extension) + (d.failed?.length? "\n⚠️ Lỗi: "+d.failed.join(", "):"")) : ("❌ " + d.error);
  refresh();
}

async function setPresence(){
  const log = document.getElementById("presenceLog");
  const d = await api("/dash/api/presence", {
    method:"POST",
    body:JSON.stringify({
      status: document.getElementById("statusMode").value,
      type: document.getElementById("actType").value,
      text: document.getElementById("actText").value.trim()
    })
  });
  log.textContent = d.ok ? "✅ Đã cập nhật trạng thái!" : ("❌ " + d.error);
}

async function sendMsg(){
  const log = document.getElementById("sendLog");
  const d = await api("/dash/api/send", {
    method:"POST",
    body:JSON.stringify({
      channel_id: document.getElementById("channelId").value.trim(),
      content: document.getElementById("msgText").value.trim()
    })
  });
  log.textContent = d.ok ? "✅ Đã gửi tin nhắn!" : ("❌ " + d.error);
  if(d.ok) document.getElementById("msgText").value = "";
}

refresh();
setInterval(refresh, 10000);
</script>
</body>
</html>
"""


class DashLinkView(discord.ui.View):
    def __init__(self, cog: "DashboardCog"):
        super().__init__(timeout=180)
        self.cog = cog

    @discord.ui.button(label="Mở link Frontend (riêng tư)", emoji="🔐", style=discord.ButtonStyle.primary)
    async def open_link(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.cog._is_owner(interaction.user.id):
            return await interaction.response.send_message("❌ Chỉ Owner mới xem được link.", ephemeral=True)
        await interaction.response.send_message(self.cog._private_url_text(), ephemeral=True)


class DashboardCog(commands.Cog, name="Dashboard"):
    """Frontend web nội bộ (cổng 8081) bảo vệ bằng token riêng."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        if not hasattr(bot, "_start_time"):
            bot._start_time = time.time()
        self.token: str = os.getenv("BOT_DASH_TOKEN", "")
        self._runner: Optional[web.AppRunner] = None
        self._error: Optional[str] = None
        self._load_config()
        if not self.token:
            self.token = secrets.token_urlsafe(20)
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
        if os.path.exists(DASH_CONFIG_FILE):
            try:
                with open(DASH_CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if not self.token and data.get("token"):
                    self.token = str(data["token"])
            except Exception:
                pass

    def _save_config(self):
        try:
            with open(DASH_CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump({"token": self.token}, f, indent=2)
        except Exception:
            pass

    def _check_auth(self, request: web.Request) -> bool:
        provided = request.headers.get("X-Dash-Token", "").strip() or request.query.get("token", "").strip()
        return bool(provided) and secrets.compare_digest(provided, self.token)

    def _private_url_text(self) -> str:
        ip = _get_local_ip()
        return (
            f"🔐 **Link Frontend Dashboard** *(chỉ mình bạn thấy)*\n"
            f"`http://{ip}:{DASH_PORT}/?token={self.token}`\n"
            f"-# Chỉ mở được khi chung Wi-Fi với máy tính bảng (hoặc qua Tailscale/Cloudflare Tunnel). Tuyệt đối không gửi link này ra ngoài!"
        )

    async def ep_index(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.Response(
                text="401 Unauthorized — Mở link kèm ?token=... từ lệnh t!frontend hoặc /frontend.",
                status=401,
            )
        return web.Response(text=DASHBOARD_HTML, content_type="text/html")

    async def ep_state(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        now = time.time()
        du = shutil.disk_usage(".")
        return web.json_response({
            "ok": True,
            "bot": {
                "name": str(self.bot.user) if self.bot.user else None,
                "ping_ms": round(self.bot.latency * 1000),
                "uptime_seconds": int(now - getattr(self.bot, "_start_time", now)),
                "guilds": len(self.bot.guilds),
                "users": sum((g.member_count or 0) for g in self.bot.guilds),
                "cogs": len(self.bot.cogs),
                "commands": len(self.bot.commands),
            },
            "system": {
                "os": f"{platform.system()} {platform.machine()}",
                "ram": _read_ram(),
                "disk": {
                    "percent": round(du.used / du.total * 100.0, 1) if du.total else 0.0,
                },
            },
            "extensions": sorted(self.bot.extensions.keys()),
            "security": [{"file": fn, "exists": os.path.exists(fn)} for fn in SENSITIVE_FILES],
        })

    async def ep_reload(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        try:
            body = await request.json()
        except Exception:
            body = {}
        target = str(body.get("cog", "")).strip()
        if not target:
            return web.json_response({"ok": False, "error": "missing_cog"}, status=400)
        if target.lower() == "all":
            ok, fail = [], []
            for ext in list(self.bot.extensions.keys()):
                try:
                    await self.bot.reload_extension(ext)
                    ok.append(ext)
                except Exception as e:
                    fail.append(f"{ext}: {e}")
            return web.json_response({"ok": True, "reloaded": ok, "failed": fail})
        ext = target if target.startswith("cogs.") else f"cogs.{target}"
        try:
            if ext in self.bot.extensions:
                await self.bot.reload_extension(ext)
            else:
                await self.bot.load_extension(ext)
            return web.json_response({"ok": True, "extension": ext})
        except Exception as e:
            return web.json_response({"ok": False, "error": str(e)}, status=500)

    async def ep_presence(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        try:
            body = await request.json()
        except Exception:
            body = {}
        st_map = {"online": discord.Status.online, "idle": discord.Status.idle, "dnd": discord.Status.dnd}
        status = st_map.get(str(body.get("status", "online")).lower(), discord.Status.online)
        act_type = str(body.get("type", "streaming")).lower()
        text = str(body.get("text", "")).strip()
        activity = None
        if text:
            if act_type == "streaming":
                activity = discord.Streaming(name=text, url="https://www.twitch.tv/discord")
            elif act_type == "listening":
                activity = discord.Activity(type=discord.ActivityType.listening, name=text)
            elif act_type == "watching":
                activity = discord.Activity(type=discord.ActivityType.watching, name=text)
            else:
                activity = discord.Game(name=text)
        await self.bot.change_presence(status=status, activity=activity)
        return web.json_response({"ok": True})

    async def ep_send(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        try:
            body = await request.json()
        except Exception:
            body = {}
        cid = str(body.get("channel_id", "")).strip()
        content = str(body.get("content", "")).strip()
        if not cid.isdigit() or not content:
            return web.json_response({"ok": False, "error": "missing_channel_or_content"}, status=400)
        ch = self.bot.get_channel(int(cid))
        if ch is None:
            try:
                ch = await self.bot.fetch_channel(int(cid))
            except discord.HTTPException:
                return web.json_response({"ok": False, "error": "channel_not_found"}, status=404)
        await ch.send(content[:2000])
        return web.json_response({"ok": True})

    async def _start_server(self):
        try:
            app = web.Application()
            app.router.add_get("/", self.ep_index)
            app.router.add_get("/dash/api/state", self.ep_state)
            app.router.add_post("/dash/api/reload", self.ep_reload)
            app.router.add_post("/dash/api/presence", self.ep_presence)
            app.router.add_post("/dash/api/send", self.ep_send)
            runner = web.AppRunner(app)
            await runner.setup()
            site = web.TCPSite(runner, "0.0.0.0", DASH_PORT)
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

    @commands.command(name="frontend", aliases=["dashboard", "webui", "panel"])
    async def frontend_cmd(self, ctx: commands.Context):
        """(Owner) Mở giao diện Web Dashboard quản lý bot Quán Trà."""
        if not self._is_owner(ctx.author.id):
            return
        ip = _get_local_ip()
        status_txt = "🟢 Đang chạy" if self._runner else f"🔴 Lỗi: `{self._error}`"
        await ctx.send(
            f"🖥️ **Quán Trà Frontend Dashboard** — {status_txt}\n"
            f"Cổng nội bộ: `http://{ip}:{DASH_PORT}`\n"
            f"-# Bấm nút bên dưới hoặc dùng `/frontend` để lấy link kèm token (chỉ mình bạn thấy).",
            view=DashLinkView(self),
        )

    @commands.command(name="frontendreset")
    async def frontend_reset(self, ctx: commands.Context):
        """(Owner) Tạo lại token truy cập Web Dashboard."""
        if not self._is_owner(ctx.author.id):
            return
        self.token = secrets.token_urlsafe(20)
        self._save_config()
        await ctx.send("✅ Đã đổi token Dashboard mới. Bấm `t!frontend` để lấy link mới.")

    @app_commands.command(name="frontend", description="Lấy link Web Dashboard kèm token (chỉ mình bạn thấy)")
    async def frontend_slash(self, interaction: discord.Interaction):
        if not self._is_owner(interaction.user.id):
            return await interaction.response.send_message("❌ Chỉ Owner mới xem được link.", ephemeral=True)
        await interaction.response.send_message(self._private_url_text(), ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(DashboardCog(bot))
