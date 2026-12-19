"""Web Frontend Dashboard đa năng cho bot Quán Trà (cổng 8081, bảo vệ bằng token)."""

from __future__ import annotations

import asyncio
import json
import os
import platform
import secrets
import shutil
import socket
import subprocess
import time
from typing import Optional

import discord
from aiohttp import web
from discord import app_commands
from discord.ext import commands

OWNER_ID = 1278867909229285448
DASH_PORT = int(os.getenv("BOT_DASH_PORT", "8081"))
DASH_CONFIG_FILE = os.path.join("json", "dashboard_config.json")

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
  body{margin:0;background:var(--bg);color:var(--text);padding:14px;max-width:1040px;margin-inline:auto}
  header{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:12px}
  h1{margin:0;font-size:1.3rem}
  .badge{padding:4px 10px;border-radius:999px;font-size:.78rem;background:#1f3326;color:#7ee2a0;border:1px solid #2c5238}
  .tabs{display:flex;gap:8px;overflow-x:auto;padding-bottom:8px;margin-bottom:12px}
  .tab{background:#181b25;border:1px solid var(--border);color:var(--muted);padding:8px 14px;border-radius:10px;cursor:pointer;white-space:nowrap;font-weight:600;font-size:.86rem}
  .tab.active{background:var(--accent);color:#fff;border-color:var(--accent)}
  .pane{display:none}
  .pane.active{display:block}
  .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin-bottom:12px}
  .two{display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:12px;margin-bottom:12px}
  .card{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:14px;margin-bottom:12px}
  .two .card{margin-bottom:0}
  .label{color:var(--muted);font-size:.75rem;margin-bottom:4px}
  .val{font-size:1.15rem;font-weight:700}
  h2{margin:0 0 10px;font-size:.98rem}
  .row{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px}
  input,select,textarea,button{border-radius:10px;border:1px solid var(--border);background:#10131b;color:var(--text);padding:9px 11px;font-size:.9rem}
  input,select,textarea{flex:1;min-width:120px}
  textarea{width:100%;min-height:66px;resize:vertical}
  button{background:var(--accent);border:none;font-weight:600;cursor:pointer;padding:8px 13px;font-size:.86rem}
  button.sec{background:#252a38}
  button.ok{background:var(--ok)}
  button.warn{background:#c97d10}
  button.bad{background:var(--bad)}
  button.sm{padding:4px 9px;font-size:.76rem;border-radius:8px}
  button:active{transform:scale(.98)}
  .log{margin-top:8px;font-size:.84rem;color:var(--muted);white-space:pre-wrap;line-height:1.45}
  .term{background:#090b10;border:1px solid #262b3a;border-radius:10px;padding:10px;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:.82rem;color:#c9f5d5;white-space:pre-wrap;word-break:break-word;max-height:320px;overflow-y:auto;margin-top:8px}
  .item{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:7px 0;border-bottom:1px solid #202433;font-size:.85rem}
  .item:last-child{border-bottom:none}
  .ok-txt{color:#7ee2a0}.warn-txt{color:#ffd166}
  .msg{padding:8px;border:1px solid #232838;border-radius:10px;margin-bottom:8px;background:#12151f;font-size:.85rem}
  .msg small{color:var(--muted)}
  .scroll{max-height:300px;overflow-y:auto}
</style>
</head>
<body>
<header>
  <h1>🍵 Quán Trà • Dashboard</h1>
  <div class="row" style="margin:0;align-items:center">
    <span class="badge" id="botName">Đang tải...</span>
    <button class="sec" onclick="refresh()" style="padding:5px 10px;font-size:.8rem">🔄</button>
  </div>
</header>

<div class="tabs">
  <div class="tab active" onclick="openTab('overview',this)">📊 Tổng quan</div>
  <div class="tab" onclick="openTab('manage',this)">🛠️ Quản lý Bot</div>
  <div class="tab" onclick="openTab('termux',this)">💻 Termux</div>
  <div class="tab" onclick="openTab('servers',this)">🏠 Server & Tin nhắn</div>
  <div class="tab" onclick="openTab('github',this)">🐙 GitHub & Bảo mật</div>
</div>

<!-- OVERVIEW -->
<div id="pane-overview" class="pane active">
  <div class="grid">
    <div class="card" style="margin:0"><div class="label">Ping</div><div class="val" id="ping">-</div></div>
    <div class="card" style="margin:0"><div class="label">Uptime</div><div class="val" id="uptime">-</div></div>
    <div class="card" style="margin:0"><div class="label">Servers / Kênh</div><div class="val" id="guilds">-</div></div>
    <div class="card" style="margin:0"><div class="label">Users</div><div class="val" id="users">-</div></div>
    <div class="card" style="margin:0"><div class="label">Cogs / Lệnh</div><div class="val" id="cogs">-</div></div>
    <div class="card" style="margin:0"><div class="label">RAM</div><div class="val" id="ram">-</div></div>
    <div class="card" style="margin:0"><div class="label">Ổ đĩa</div><div class="val" id="disk">-</div></div>
    <div class="card" style="margin:0"><div class="label">Shards</div><div class="val" id="shards">-</div></div>
  </div>
  <div class="card">
    <h2>⚡ Điều khiển nhanh</h2>
    <div class="row" style="margin:0">
      <button onclick="quickReloadAll()">🔄 Reload tất cả Cogs</button>
      <button class="ok" onclick="syncSlash()">✨ Sync Slash</button>
      <button class="warn" onclick="powerAction('restart')">🔁 Restart Bot</button>
      <button class="bad" onclick="powerAction('shutdown')">🛑 Shutdown Bot</button>
      <button class="sec" onclick="toggleAuto()">⏱ Auto: <span id="autoTxt">BẬT</span></button>
    </div>
    <div class="log" id="quickLog"></div>
  </div>
  <div class="card">
    <h2>ℹ️ Thông tin hệ thống & Shard</h2>
    <div class="log" id="sysDetail" style="margin:0">Đang tải...</div>
  </div>
</div>

<!-- MANAGE -->
<div id="pane-manage" class="pane">
  <div class="two">
    <div class="card">
      <h2>🔄 Power & Termux Wake-Lock</h2>
      <div class="row">
        <button class="warn" onclick="powerAction('restart')">🔁 Restart Bot</button>
        <button class="bad" onclick="powerAction('shutdown')">🛑 Shutdown Bot</button>
      </div>
      <div class="row">
        <button class="ok" onclick="wakeLock('on')">🔓 Wake-Lock ON</button>
        <button class="sec" onclick="wakeLock('off')">🔒 Wake-Lock OFF</button>
        <button onclick="syncSlash()">✨ Sync Slash</button>
      </div>
      <div class="log" id="powerLog"></div>
    </div>

    <div class="card">
      <h2>🟢 Trạng thái bot (Presence)</h2>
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
        <input id="actText" placeholder="t!help | /help • Quán Trà">
        <button onclick="setPresence()">Cập nhật</button>
      </div>
      <div class="log" id="presenceLog"></div>
    </div>
  </div>

  <div class="two" style="margin-top:12px">
    <div class="card">
      <h2>💬 Gửi tin nhắn / DM</h2>
      <div class="row">
        <select id="sendTargetType">
          <option value="channel">Kênh (Channel ID)</option>
          <option value="dm">DM (User ID)</option>
        </select>
        <input id="sendTargetId" placeholder="ID kênh hoặc ID user">
      </div>
      <textarea id="msgText" placeholder="Nội dung tin nhắn..."></textarea>
      <div class="row" style="margin-top:8px;margin-bottom:0">
        <button onclick="sendMsg()">Gửi</button>
      </div>
      <div class="log" id="sendLog"></div>
    </div>

    <div class="card">
      <h2>🏗️ Tạo kênh & Khóa server</h2>
      <div class="row"><select id="manageGuildSelect"></select></div>
      <div class="row">
        <input id="newChName" placeholder="Tên kênh mới">
        <select id="newChType" style="max-width:120px">
          <option value="text">Text</option>
          <option value="voice">Voice</option>
          <option value="category">Category</option>
        </select>
      </div>
      <div class="row">
        <input id="newChCat" placeholder="Category ID (tùy chọn)">
        <button onclick="createChannel()">Tạo kênh</button>
      </div>
      <div class="row" style="margin-bottom:0">
        <button class="bad" onclick="lockdownGuild()">🔒 Ẩn toàn bộ kênh khỏi @everyone</button>
      </div>
      <div class="log" id="chLog"></div>
    </div>
  </div>

  <div class="card" style="margin-top:12px">
    <h2>🧩 Quản lý chi tiết từng Cog</h2>
    <div class="row">
      <input id="customCog" placeholder="Nạp cog mới (vd: status, api)">
      <button onclick="loadCustomCog()">Nạp / Reload</button>
      <button class="sec" onclick="quickReloadAll()">Reload tất cả</button>
    </div>
    <div id="cogList" class="scroll"></div>
    <div class="log" id="reloadLog"></div>
  </div>
</div>

<!-- TERMUX -->
<div id="pane-termux" class="pane">
  <div class="card">
    <h2>💻 Chạy lệnh Termux (Shell)</h2>
    <div class="row">
      <input id="shellCmd" placeholder="Nhập lệnh shell, ví dụ: ls -la" onkeydown="if(event.key==='Enter')runTermux()">
      <button class="ok" onclick="runTermux()">▶ Chạy</button>
      <button class="sec" onclick="document.getElementById('termOut').textContent=''">Xóa log</button>
    </div>
    <div class="row">
      <button class="sec sm" onclick="runQuick('ls -la')">ls -la</button>
      <button class="sec sm" onclick="runQuick('ls -la json/')">ls json/</button>
      <button class="sec sm" onclick="runQuick('free -m')">free -m</button>
      <button class="sec sm" onclick="runQuick('df -h .')">df -h</button>
      <button class="sec sm" onclick="runQuick('termux-battery-status')">pin MTB</button>
      <button class="sec sm" onclick="runQuick('ps aux | head -n 15')">ps</button>
    </div>
    <div class="term" id="termOut">Sẵn sàng. (Timeout 20 giây / lệnh • Chỉ dùng trong mạng nội bộ.)</div>
  </div>
</div>

<!-- SERVERS & MESSAGES -->
<div id="pane-servers" class="pane">
  <div class="two">
    <div class="card">
      <h2>🏠 Danh sách server</h2>
      <div id="guildList" class="scroll">Đang tải...</div>
    </div>
    <div class="card">
      <h2>📺 Kênh & Role của server đang chọn</h2>
      <div id="guildDetail" class="scroll log">Chọn 1 server bên trái để xem.</div>
    </div>
  </div>

  <div class="card" style="margin-top:12px">
    <h2>📨 Xem / Xóa tin nhắn kênh</h2>
    <div class="row">
      <input id="viewChId" placeholder="Channel ID">
      <input id="viewLimit" type="number" value="15" min="1" max="50" style="max-width:90px">
      <button onclick="loadMessages()">Tải tin</button>
      <button class="bad" onclick="purgeMessages()">Xóa hàng loạt</button>
    </div>
    <div id="msgList" class="scroll"></div>
  </div>
</div>

<!-- GITHUB & SECURITY -->
<div id="pane-github" class="pane">
  <div class="two">
    <div class="card">
      <h2>🐙 GitHub Backup</h2>
      <div class="log" id="ghStatus" style="margin-top:0;margin-bottom:10px">Đang kiểm tra...</div>
      <div class="row">
        <button class="ok" onclick="ghBackup()">⬆️ Push code lên GitHub</button>
        <button class="warn" onclick="ghCleanJson()">🧹 Xóa .json trên GitHub</button>
      </div>
      <div class="log" id="ghLog">An toàn: tự bỏ qua toàn bộ thư mục json/, file .json, SMTP, token, cookie, .env và che secret.</div>
    </div>

    <div class="card">
      <h2>🛡️ Kiểm tra file nhạy cảm cục bộ</h2>
      <div id="secList" class="log">Đang quét...</div>
      <div class="row" style="margin-top:12px;margin-bottom:0">
        <button class="bad" onclick="resetToken()">🔑 Đổi token Dashboard mới</button>
      </div>
    </div>
  </div>
</div>

<script>
const TOKEN = new URLSearchParams(location.search).get("token") || "";
let autoOn = true;
const hdr = () => ({"X-Dash-Token": TOKEN, "Content-Type": "application/json"});

function openTab(id, el){
  document.querySelectorAll(".tab").forEach(t=>t.classList.remove("active"));
  document.querySelectorAll(".pane").forEach(p=>p.classList.remove("active"));
  if(el) el.classList.add("active");
  document.getElementById("pane-"+id).classList.add("active");
}
function fmtUp(s){
  const d=Math.floor(s/86400),h=Math.floor((s%86400)/3600),m=Math.floor((s%3600)/60);
  return (d?d+"d ":"")+h+"h "+m+"m";
}
function esc(s){
  return String(s??"").replace(/[&<>"']/g,m=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[m]));
}
async function api(path, opts={}){
  const r = await fetch(path + (path.includes("?")?"&":"?") + "token=" + encodeURIComponent(TOKEN), {
    ...opts, headers: {...hdr(), ...(opts.headers||{})}
  });
  return r.json();
}

async function refresh(){
  const d = await api("/dash/api/state");
  if(!d.ok){document.getElementById("botName").textContent="Token sai";return;}
  document.getElementById("botName").textContent = d.bot.name || "Online";
  document.getElementById("ping").textContent = d.bot.ping_ms + " ms";
  document.getElementById("uptime").textContent = fmtUp(d.bot.uptime_seconds);
  document.getElementById("guilds").textContent = d.bot.guilds + " / " + d.bot.channels;
  document.getElementById("users").textContent = d.bot.users;
  document.getElementById("cogs").textContent = d.bot.cogs + " / " + d.bot.commands;
  document.getElementById("ram").textContent = d.system.ram ? `${d.system.ram.percent}% (${d.system.ram.used_mb}MB)` : "N/A";
  document.getElementById("disk").textContent = `${d.system.disk.percent}% (${d.system.disk.free_gb}GB free)`;
  document.getElementById("shards").textContent = d.bot.shard_count;

  const shTxt = d.bot.shards.map(s=>`Shard #${s.id}: ${s.ping_ms}ms (${s.guilds} sv)`).join(" • ");
  document.getElementById("sysDetail").textContent =
    `OS: ${d.system.os} | Python: ${d.system.python} | discord.py: ${d.system.discord_py}\n` +
    `Chế độ: ${d.bot.sharded ? "AutoShardedBot" : "Bot"} | ${shTxt || "1 kết nối"}`;

  document.getElementById("cogList").innerHTML = d.extensions.map(ext=>
    `<div class="item"><span><code>${esc(ext)}</code></span><div class="row" style="margin:0"><button class="sec sm" onclick="cogAction('${esc(ext)}','reload')">Reload</button><button class="bad sm" onclick="cogAction('${esc(ext)}','unload')">Unload</button></div></div>`
  ).join("");

  const gsel = document.getElementById("manageGuildSelect");
  const curG = gsel.value;
  gsel.innerHTML = d.guilds.map(g=>`<option value="${g.id}">${esc(g.name)} (${g.member_count})</option>`).join("");
  if(curG) gsel.value = curG;

  document.getElementById("guildList").innerHTML = d.guilds.map(g=>
    `<div class="item"><div><strong>${esc(g.name)}</strong><br><small style="color:var(--muted)">${g.id} • ${g.member_count} tv</small></div><button class="sec sm" onclick="inspectGuild('${g.id}')">Xem</button></div>`
  ).join("") || "Không có server.";

  document.getElementById("secList").innerHTML = d.security.map(x=>
    `<div class="item"><span>${esc(x.file)}</span><span class="${x.exists?'warn-txt':'ok-txt'}">${x.exists?'Đang có cục bộ':'Không có'}</span></div>`
  ).join("");

  const gh = d.github;
  document.getElementById("ghStatus").textContent = gh.available
    ? (gh.configured ? `Repo: ${gh.repo} (${gh.branch}) • Sẵn sàng backup` : "GitHubSync đang chạy nhưng chưa cấu hình.")
    : "Chưa nạp cog GitHubSync.";
}

function toggleAuto(){
  autoOn = !autoOn;
  document.getElementById("autoTxt").textContent = autoOn ? "BẬT" : "TẮT";
}

async function powerAction(action){
  const label = action === "restart" ? "Khởi động lại (Restart)" : "Tắt hẳn (Shutdown)";
  if(!confirm(`Bạn chắc chắn muốn ${label} bot?`)) return;
  const d = await api("/dash/api/power", {method:"POST", body:JSON.stringify({action})});
  const txt = d.ok ? `✅ Đã gửi lệnh ${label}...` : `❌ ${d.error}`;
  document.getElementById("quickLog").textContent = txt;
  document.getElementById("powerLog").textContent = txt;
}

async function wakeLock(mode){
  const d = await api("/dash/api/wakelock", {method:"POST", body:JSON.stringify({mode})});
  document.getElementById("powerLog").textContent = d.ok ? `✅ ${d.message}` : `❌ ${d.error}`;
}

async function syncSlash(){
  const d = await api("/dash/api/sync_slash", {method:"POST"});
  const txt = d.ok ? `✅ Đã sync ${d.count} lệnh slash!` : `❌ ${d.error}`;
  document.getElementById("quickLog").textContent = txt;
  document.getElementById("powerLog").textContent = txt;
}

async function quickReloadAll(){
  document.getElementById("quickLog").textContent = "Đang reload tất cả cogs...";
  const d = await api("/dash/api/reload", {method:"POST", body:JSON.stringify({cog:"all"})});
  const txt = d.ok ? `✅ Thành công: ${d.reloaded.length} | Lỗi: ${d.failed.length}` : "❌ " + d.error;
  document.getElementById("quickLog").textContent = txt;
  document.getElementById("reloadLog").textContent = txt;
  refresh();
}

async function cogAction(ext, action){
  const log = document.getElementById("reloadLog");
  const d = await api("/dash/api/cog_action", {method:"POST", body:JSON.stringify({ext, action})});
  log.textContent = d.ok ? `✅ ${action}: ${ext}` : `❌ ${d.error}`;
  refresh();
}

async function loadCustomCog(){
  const c = document.getElementById("customCog").value.trim();
  if(!c) return;
  const d = await api("/dash/api/reload", {method:"POST", body:JSON.stringify({cog:c})});
  document.getElementById("reloadLog").textContent = d.ok ? `✅ Đã nạp/reload: ${d.extension}` : `❌ ${d.error}`;
  refresh();
}

async function setPresence(){
  const d = await api("/dash/api/presence", {
    method:"POST",
    body:JSON.stringify({
      status: document.getElementById("statusMode").value,
      type: document.getElementById("actType").value,
      text: document.getElementById("actText").value.trim()
    })
  });
  document.getElementById("presenceLog").textContent = d.ok ? "✅ Đã cập nhật trạng thái!" : ("❌ " + d.error);
}

async function sendMsg(){
  const t = document.getElementById("sendTargetType").value;
  const id = document.getElementById("sendTargetId").value.trim();
  const content = document.getElementById("msgText").value.trim();
  const d = await api("/dash/api/send", {method:"POST", body:JSON.stringify({target_type:t, target_id:id, content})});
  document.getElementById("sendLog").textContent = d.ok ? "✅ Đã gửi thành công!" : ("❌ " + d.error);
  if(d.ok) document.getElementById("msgText").value = "";
}

async function createChannel(){
  const d = await api("/dash/api/channel/create", {
    method:"POST",
    body:JSON.stringify({
      guild_id: document.getElementById("manageGuildSelect").value,
      name: document.getElementById("newChName").value.trim(),
      type: document.getElementById("newChType").value,
      category_id: document.getElementById("newChCat").value.trim(),
    })
  });
  document.getElementById("chLog").textContent = d.ok ? `✅ Đã tạo #${d.name} (${d.id})` : ("❌ " + d.error);
}

async function lockdownGuild(){
  if(!confirm("Ẩn toàn bộ kênh/voice/danh mục khỏi @everyone trong server này?")) return;
  const d = await api("/dash/api/guild/lockdown", {
    method:"POST",
    body:JSON.stringify({guild_id: document.getElementById("manageGuildSelect").value})
  });
  document.getElementById("chLog").textContent = d.ok ? `🔒 Đã ẩn: ${d.locked} | Lỗi: ${d.failed}` : ("❌ " + d.error);
}

function runQuick(cmd){
  document.getElementById("shellCmd").value = cmd;
  runTermux();
}

async function runTermux(){
  const cmd = document.getElementById("shellCmd").value.trim();
  if(!cmd) return;
  const out = document.getElementById("termOut");
  out.textContent = `$ ${cmd}\n⏳ Đang chạy...`;
  const d = await api("/dash/api/termux", {method:"POST", body:JSON.stringify({cmd})});
  if(!d.ok){ out.textContent = `$ ${cmd}\n❌ ${d.error}`; return; }
  out.textContent = `$ ${cmd}\n[exit ${d.code}]\n${d.output || "(không có output)"}`;
}

async function inspectGuild(gid){
  const el = document.getElementById("guildDetail");
  el.textContent = "Đang tải...";
  const d = await api("/dash/api/guild/" + gid);
  if(!d.ok){el.textContent = "❌ " + d.error; return;}
  el.innerHTML =
    `<strong>${esc(d.name)}</strong> (${d.channels.length} kênh • ${d.roles.length} roles)<br><br>` +
    `<strong>Kênh:</strong><br>` +
    d.channels.map(c=>`• ${esc(c.name)} <small>(${c.type} | ${c.id})</small>`).join("<br>") +
    `<br><br><strong>Roles:</strong><br>` +
    d.roles.slice(0,25).map(r=>`• ${esc(r.name)} <small>(${r.members} tv)</small>`).join("<br>");
}

async function loadMessages(){
  const cid = document.getElementById("viewChId").value.trim();
  const limit = document.getElementById("viewLimit").value || 15;
  const box = document.getElementById("msgList");
  if(!cid) return;
  box.innerHTML = "<div class='log'>Đang tải tin...</div>";
  const d = await api(`/dash/api/channel/${cid}/messages?limit=${limit}`);
  if(!d.ok){box.innerHTML = `<div class='log'>❌ ${esc(d.error)}</div>`; return;}
  box.innerHTML = d.messages.map(m=>
    `<div class="msg"><div style="display:flex;justify-content:space-between;gap:8px"><strong>${esc(m.author)}</strong><button class="bad sm" onclick="delMsg('${cid}','${m.id}')">Xóa</button></div><div style="margin:4px 0">${esc(m.content || "[embed/file]")}</div><small>${m.id}</small></div>`
  ).join("") || "<div class='log'>Trống.</div>";
}
async function delMsg(cid, mid){
  const d = await api(`/dash/api/channel/${cid}/messages/${mid}`, {method:"DELETE"});
  if(d.ok) loadMessages();
}
async function purgeMessages(){
  const cid = document.getElementById("viewChId").value.trim();
  const limit = Number(document.getElementById("viewLimit").value || 10);
  if(!cid || !confirm(`Xóa ${limit} tin nhắn gần nhất trong kênh ${cid}?`)) return;
  const d = await api(`/dash/api/channel/${cid}/purge`, {method:"POST", body:JSON.stringify({limit})});
  if(d.ok) loadMessages();
}

async function ghBackup(){
  const log = document.getElementById("ghLog");
  log.textContent = "⏳ Đang backup code lên GitHub...";
  const d = await api("/dash/api/github/backup", {method:"POST"});
  log.textContent = d.ok ? `✅ Xong! Thành công: ${d.uploaded} | Lỗi: ${d.failed} | Bỏ qua: ${d.skipped}\n${d.note||""}` : ("❌ " + d.error);
}
async function ghCleanJson(){
  if(!confirm("Xóa toàn bộ file .json trên repo GitHub?")) return;
  const log = document.getElementById("ghLog");
  log.textContent = "⏳ Đang xóa file .json trên GitHub...";
  const d = await api("/dash/api/github/cleanjson", {method:"POST"});
  log.textContent = d.ok ? `🧹 Đã xóa: ${d.deleted} | Lỗi: ${d.failed}\n${d.note||""}` : ("❌ " + d.error);
}
async function resetToken(){
  if(!confirm("Đổi token Dashboard mới? Link cũ sẽ hết hiệu lực ngay.")) return;
  const d = await api("/dash/api/reset_token", {method:"POST"});
  if(d.ok) alert("Đã đổi token mới! Gõ t!frontend hoặc /frontend trên Discord để lấy link mới.");
}

refresh();
setInterval(()=>{ if(autoOn) refresh(); }, 10000);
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
    """Frontend web nội bộ đa năng (cổng 8081) bảo vệ bằng token riêng."""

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
        os.makedirs("json", exist_ok=True)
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
            f"-# Chỉ mở được khi chung Wi-Fi (hoặc qua Tailscale/Tunnel). Tuyệt đối không gửi link này ra ngoài vì có quyền chạy lệnh Termux!"
        )

    def _get_gh_cog(self):
        return self.bot.get_cog("GitHubSyncCog") or self.bot.get_cog("GitHubSync") or self.bot.get_cog("github_sync")

    async def _read_json(self, request: web.Request) -> dict:
        try:
            body = await request.json()
            return body if isinstance(body, dict) else {}
        except Exception:
            return {}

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
        gh_cog = self._get_gh_cog()
        is_sharded = isinstance(self.bot, commands.AutoShardedBot)
        shards_info = []
        if is_sharded:
            lats = dict(getattr(self.bot, "latencies", []) or [])
            counts: dict[int, int] = {}
            for g in self.bot.guilds:
                sid = g.shard_id if g.shard_id is not None else 0
                counts[sid] = counts.get(sid, 0) + 1
            for sid in sorted(set(lats.keys()) | set(counts.keys())):
                shards_info.append({
                    "id": sid,
                    "ping_ms": round(lats.get(sid, 0.0) * 1000),
                    "guilds": counts.get(sid, 0),
                })

        return web.json_response({
            "ok": True,
            "bot": {
                "name": str(self.bot.user) if self.bot.user else None,
                "ping_ms": round(self.bot.latency * 1000),
                "uptime_seconds": int(now - getattr(self.bot, "_start_time", now)),
                "guilds": len(self.bot.guilds),
                "channels": sum(len(g.channels) for g in self.bot.guilds),
                "users": sum((g.member_count or 0) for g in self.bot.guilds),
                "cogs": len(self.bot.cogs),
                "commands": len(self.bot.commands),
                "sharded": is_sharded,
                "shard_count": self.bot.shard_count or 1,
                "shards": shards_info,
            },
            "system": {
                "os": f"{platform.system()} {platform.machine()}",
                "python": platform.python_version(),
                "discord_py": discord.__version__,
                "ram": _read_ram(),
                "disk": {
                    "free_gb": round(du.free / (1024 ** 3), 2),
                    "percent": round(du.used / du.total * 100.0, 1) if du.total else 0.0,
                },
            },
            "guilds": [
                {"id": str(g.id), "name": g.name, "member_count": g.member_count or 0}
                for g in self.bot.guilds
            ],
            "extensions": sorted(self.bot.extensions.keys()),
            "security": [
                {"file": fn, "exists": os.path.exists(fn) or os.path.exists(os.path.join("json", fn))}
                for fn in SENSITIVE_FILES
            ],
            "github": {
                "available": gh_cog is not None,
                "configured": bool(gh_cog and getattr(gh_cog, "_configured", lambda: False)()),
                "repo": getattr(gh_cog, "repo", "") if gh_cog else "",
                "branch": getattr(gh_cog, "branch", "") if gh_cog else "",
            },
        })

    async def ep_power(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        body = await self._read_json(request)
        action = str(body.get("action", "")).lower()
        if action not in ("restart", "shutdown"):
            return web.json_response({"ok": False, "error": "invalid_action"}, status=400)

        async def _do_power():
            await asyncio.sleep(0.8)
            try:
                if hasattr(self.bot, "save_data"):
                    self.bot.save_data()
            except Exception:
                pass
            self.bot._restart_requested = (action == "restart")
            await self.bot.close()

        asyncio.create_task(_do_power())
        return web.json_response({"ok": True, "action": action})

    async def ep_wakelock(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        body = await self._read_json(request)
        mode = str(body.get("mode", "on")).lower()
        cmd_name = "termux-wake-unlock" if mode in ("off", "unlock", "tat") else "termux-wake-lock"
        if not shutil.which(cmd_name):
            return web.json_response({"ok": False, "error": f"Không tìm thấy {cmd_name}"}, status=404)
        try:
            subprocess.run([cmd_name], check=False, timeout=5)
            return web.json_response({"ok": True, "message": f"Đã chạy {cmd_name}"})
        except Exception as e:
            return web.json_response({"ok": False, "error": str(e)}, status=500)

    async def ep_sync_slash(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        try:
            synced = await self.bot.tree.sync()
            return web.json_response({"ok": True, "count": len(synced)})
        except Exception as e:
            return web.json_response({"ok": False, "error": str(e)}, status=500)

    async def ep_termux(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        body = await self._read_json(request)
        cmd = str(body.get("cmd", "")).strip()
        if not cmd:
            return web.json_response({"ok": False, "error": "missing_cmd"}, status=400)
        try:
            proc = await asyncio.create_subprocess_shell(
                cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )
            try:
                stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=20.0)
            except asyncio.TimeoutError:
                proc.kill()
                return web.json_response({"ok": False, "error": "Quá thời gian 20 giây (đã dừng lệnh)."}, status=504)
            text = (stdout or b"").decode("utf-8", errors="replace")[:12000]
            return web.json_response({"ok": True, "code": proc.returncode, "output": text})
        except Exception as e:
            return web.json_response({"ok": False, "error": str(e)}, status=500)

    async def ep_reload(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        body = await self._read_json(request)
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

    async def ep_cog_action(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        body = await self._read_json(request)
        ext = str(body.get("ext", "")).strip()
        action = str(body.get("action", "reload")).lower()
        if not ext:
            return web.json_response({"ok": False, "error": "missing_ext"}, status=400)
        if not ext.startswith("cogs."):
            ext = f"cogs.{ext}"
        try:
            if action == "unload":
                await self.bot.unload_extension(ext)
            else:
                await self.bot.reload_extension(ext)
            return web.json_response({"ok": True, "ext": ext, "action": action})
        except Exception as e:
            return web.json_response({"ok": False, "error": str(e)}, status=500)

    async def ep_presence(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        body = await self._read_json(request)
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
        body = await self._read_json(request)
        target_type = str(body.get("target_type", "channel")).lower()
        tid = str(body.get("target_id", "")).strip()
        content = str(body.get("content", "")).strip()
        if not tid.isdigit() or not content:
            return web.json_response({"ok": False, "error": "missing_target_or_content"}, status=400)
        try:
            if target_type == "dm":
                u = self.bot.get_user(int(tid)) or await self.bot.fetch_user(int(tid))
                await u.send(content[:2000])
            else:
                ch = self.bot.get_channel(int(tid)) or await self.bot.fetch_channel(int(tid))
                await ch.send(content[:2000])
            return web.json_response({"ok": True})
        except Exception as e:
            return web.json_response({"ok": False, "error": str(e)}, status=500)

    async def ep_guild_detail(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        gid = request.match_info.get("guild_id", "")
        g = self.bot.get_guild(int(gid)) if gid.isdigit() else None
        if not g:
            return web.json_response({"ok": False, "error": "guild_not_found"}, status=404)
        return web.json_response({
            "ok": True,
            "name": g.name,
            "channels": [{"id": str(c.id), "name": c.name, "type": str(c.type)} for c in g.channels],
            "roles": [
                {"id": str(r.id), "name": r.name, "members": len(r.members)}
                for r in sorted(g.roles, key=lambda x: x.position, reverse=True)
            ],
        })

    async def ep_create_channel(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        body = await self._read_json(request)
        gid = str(body.get("guild_id", "")).strip()
        name = str(body.get("name", "")).strip()
        ctype = str(body.get("type", "text")).lower()
        cat_raw = str(body.get("category_id", "")).strip()
        g = self.bot.get_guild(int(gid)) if gid.isdigit() else None
        if not g or not name:
            return web.json_response({"ok": False, "error": "missing_guild_or_name"}, status=400)
        cat = g.get_channel(int(cat_raw)) if cat_raw.isdigit() else None
        if cat is not None and not isinstance(cat, discord.CategoryChannel):
            cat = None
        try:
            if ctype == "voice":
                ch = await g.create_voice_channel(name=name, category=cat)
            elif ctype == "category":
                ch = await g.create_category(name=name)
            else:
                ch = await g.create_text_channel(name=name, category=cat)
            return web.json_response({"ok": True, "id": str(ch.id), "name": ch.name})
        except Exception as e:
            return web.json_response({"ok": False, "error": str(e)}, status=500)

    async def ep_lockdown(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        body = await self._read_json(request)
        gid = str(body.get("guild_id", "")).strip()
        g = self.bot.get_guild(int(gid)) if gid.isdigit() else None
        if not g:
            return web.json_response({"ok": False, "error": "guild_not_found"}, status=404)
        owner = g.get_member(OWNER_ID) or (g.get_member(self.bot.owner_id) if self.bot.owner_id else None)
        ok, fail = 0, 0
        for ch in g.channels:
            try:
                ow = ch.overwrites_for(g.default_role)
                ow.view_channel = False
                await ch.set_permissions(g.default_role, overwrite=ow)
                await ch.set_permissions(g.me, view_channel=True)
                if owner:
                    await ch.set_permissions(owner, view_channel=True)
                ok += 1
            except Exception:
                fail += 1
            await asyncio.sleep(0.25)
        return web.json_response({"ok": True, "locked": ok, "failed": fail})

    async def ep_messages(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        cid = request.match_info.get("channel_id", "")
        if not cid.isdigit():
            return web.json_response({"ok": False, "error": "invalid_channel"}, status=400)
        try:
            limit = max(1, min(50, int(request.query.get("limit", "15"))))
        except ValueError:
            limit = 15
        try:
            ch = self.bot.get_channel(int(cid)) or await self.bot.fetch_channel(int(cid))
            msgs = []
            async for m in ch.history(limit=limit):
                msgs.append({"id": str(m.id), "author": str(m.author), "content": m.content})
            return web.json_response({"ok": True, "messages": msgs})
        except Exception as e:
            return web.json_response({"ok": False, "error": str(e)}, status=500)

    async def ep_delete_message(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        cid = request.match_info.get("channel_id", "")
        mid = request.match_info.get("message_id", "")
        try:
            ch = self.bot.get_channel(int(cid)) or await self.bot.fetch_channel(int(cid))
            msg = await ch.fetch_message(int(mid))
            await msg.delete()
            return web.json_response({"ok": True})
        except Exception as e:
            return web.json_response({"ok": False, "error": str(e)}, status=500)

    async def ep_purge(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        cid = request.match_info.get("channel_id", "")
        body = await self._read_json(request)
        limit = max(1, min(50, int(body.get("limit", 10))))
        try:
            ch = self.bot.get_channel(int(cid)) or await self.bot.fetch_channel(int(cid))
            deleted = await ch.purge(limit=limit)
            return web.json_response({"ok": True, "deleted": len(deleted)})
        except Exception as e:
            return web.json_response({"ok": False, "error": str(e)}, status=500)

    async def ep_github_backup(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        gh = self._get_gh_cog()
        if not gh:
            return web.json_response({"ok": False, "error": "github_sync_not_loaded"}, status=404)
        try:
            uploaded, failed, skipped, note = await gh.run_full_backup(reason="Dashboard backup")
            return web.json_response({
                "ok": True, "uploaded": uploaded, "failed": failed, "skipped": skipped, "note": note
            })
        except Exception as e:
            return web.json_response({"ok": False, "error": str(e)}, status=500)

    async def ep_github_cleanjson(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        gh = self._get_gh_cog()
        if not gh:
            return web.json_response({"ok": False, "error": "github_sync_not_loaded"}, status=404)
        try:
            deleted, failed, note, _ = await gh.delete_all_json_on_github()
            return web.json_response({"ok": True, "deleted": deleted, "failed": failed, "note": note})
        except Exception as e:
            return web.json_response({"ok": False, "error": str(e)}, status=500)

    async def ep_reset_token(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        self.token = secrets.token_urlsafe(20)
        self._save_config()
        return web.json_response({"ok": True})

    async def _start_server(self):
        try:
            app = web.Application()
            r = app.router
            r.add_get("/", self.ep_index)
            r.add_get("/dash/api/state", self.ep_state)
            r.add_post("/dash/api/power", self.ep_power)
            r.add_post("/dash/api/wakelock", self.ep_wakelock)
            r.add_post("/dash/api/sync_slash", self.ep_sync_slash)
            r.add_post("/dash/api/termux", self.ep_termux)
            r.add_post("/dash/api/reload", self.ep_reload)
            r.add_post("/dash/api/cog_action", self.ep_cog_action)
            r.add_post("/dash/api/presence", self.ep_presence)
            r.add_post("/dash/api/send", self.ep_send)
            r.add_get("/dash/api/guild/{guild_id}", self.ep_guild_detail)
            r.add_post("/dash/api/channel/create", self.ep_create_channel)
            r.add_post("/dash/api/guild/lockdown", self.ep_lockdown)
            r.add_get("/dash/api/channel/{channel_id}/messages", self.ep_messages)
            r.add_delete("/dash/api/channel/{channel_id}/messages/{message_id}", self.ep_delete_message)
            r.add_post("/dash/api/channel/{channel_id}/purge", self.ep_purge)
            r.add_post("/dash/api/github/backup", self.ep_github_backup)
            r.add_post("/dash/api/github/cleanjson", self.ep_github_cleanjson)
            r.add_post("/dash/api/reset_token", self.ep_reset_token)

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
