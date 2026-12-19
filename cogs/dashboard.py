"""Web Frontend Dashboard đa năng cho bot Quán Trà (cổng 8081, bảo vệ bằng token)."""

from __future__ import annotations

import asyncio
import io
import json
import os
import platform
import secrets
import shutil
import socket
import subprocess
import time
import zipfile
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
  :root{
    --bg:#06080e;
    --card:rgba(20,24,36,0.88);
    --border:rgba(255,255,255,0.11);
    --hi:rgba(255,255,255,0.22);
    --text:#eef2ff;
    --muted:rgba(205,214,238,0.68);
    --accent:#6d7bff;
    --ok:#34d399;
    --warn:#fbbf24;
    --bad:#fb7185;
  }
  *{box-sizing:border-box;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;-webkit-tap-highlight-color:transparent}
  body{
    margin:0;min-height:100vh;
    background:
      radial-gradient(600px 380px at 8% -5%, rgba(99,102,241,0.22), transparent 62%),
      radial-gradient(520px 340px at 94% 8%, rgba(14,165,233,0.16), transparent 60%),
      radial-gradient(500px 320px at 50% 96%, rgba(168,85,247,0.14), transparent 60%),
      var(--bg);
    color:var(--text);
    padding:14px 14px 24px;
    max-width:1020px;margin-inline:auto;
  }
  header{
    display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;
    margin-bottom:14px;padding:11px 15px;border-radius:18px;
    background:linear-gradient(145deg,rgba(255,255,255,0.08),rgba(255,255,255,0.025));
    border:1px solid var(--border);
    box-shadow:inset 0 1px 0 var(--hi),0 8px 20px rgba(0,0,0,0.35);
  }
  h1{margin:0;font-size:1.25rem;letter-spacing:.15px}
  .badge{
    padding:4px 11px;border-radius:999px;font-size:.76rem;
    background:rgba(52,211,153,0.15);color:#86efac;
    border:1px solid rgba(52,211,153,0.36);
  }

  .pane{display:none}
  .pane.active{display:block;animation:paneIn .22s ease-out both}
  @keyframes paneIn{
    from{opacity:0;transform:translateY(8px)}
    to{opacity:1;transform:translateY(0)}
  }

  .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin-bottom:12px}
  .two{display:grid;grid-template-columns:repeat(auto-fit,minmax(285px,1fr));gap:12px;margin-bottom:12px}
  .card{
    background:var(--card);
    border:1px solid var(--border);
    border-radius:18px;padding:14px;margin-bottom:12px;
    box-shadow:inset 0 1px 0 rgba(255,255,255,0.14),0 6px 18px rgba(0,0,0,0.28);
  }
  .two .card{margin-bottom:0}
  .label{color:var(--muted);font-size:.74rem;margin-bottom:3px}
  .val{font-size:1.15rem;font-weight:700}
  h2{margin:0 0 10px;font-size:.97rem;font-weight:650}
  .row{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px}

  input,select,textarea{
    flex:1;min-width:120px;border-radius:12px;
    border:1px solid rgba(255,255,255,0.14);
    background:rgba(8,11,18,0.72);color:var(--text);
    padding:9px 11px;font-size:.9rem;outline:none;
  }
  input:focus,select:focus,textarea:focus{border-color:var(--accent)}
  textarea{width:100%;min-height:66px;resize:vertical}

  button{
    border-radius:12px;
    background:linear-gradient(135deg,#6d7bff,#4f46e5);
    border:1px solid rgba(255,255,255,0.22);
    color:#fff;font-weight:600;cursor:pointer;padding:8px 13px;font-size:.85rem;
    transition:transform .12s ease;
  }
  button:active{transform:scale(.95)}
  button.sec{background:rgba(255,255,255,0.09);border-color:rgba(255,255,255,0.14)}
  button.ok{background:linear-gradient(135deg,#10b981,#059669)}
  button.warn{background:linear-gradient(135deg,#f59e0b,#d97706)}
  button.bad{background:linear-gradient(135deg,#f43f5e,#e11d48)}
  button.sm{padding:4px 9px;font-size:.76rem;border-radius:9px}

  .log{margin-top:8px;font-size:.84rem;color:var(--muted);white-space:pre-wrap;line-height:1.45}
  .term{
    background:rgba(5,7,12,0.88);border:1px solid rgba(255,255,255,0.12);
    border-radius:14px;padding:10px;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;
    font-size:.81rem;color:#bbf7d0;white-space:pre-wrap;word-break:break-word;
    max-height:300px;overflow-y:auto;margin-top:8px;
  }
  .item{
    display:flex;justify-content:space-between;align-items:center;gap:8px;
    padding:8px 2px;border-bottom:1px solid rgba(255,255,255,0.07);font-size:.85rem;
  }
  .item:last-child{border-bottom:none}
  .ok-txt{color:#86efac}.warn-txt{color:#fde68a}
  .msg{
    padding:9px;border:1px solid rgba(255,255,255,0.1);border-radius:12px;
    margin-bottom:8px;background:rgba(10,13,22,0.72);font-size:.85rem;
  }
  .msg small{color:var(--muted)}
  .scroll{max-height:300px;overflow-y:auto}

  /* Floating Liquid Glass Bottom Nav (ONLY frosted element -> silky smooth 60fps!) */
  .dock-wrap{
    position:sticky;top:8px;z-index:99;
    display:flex;justify-content:center;align-items:center;gap:10px;
    margin:0 0 14px;padding:0;pointer-events:none;
  }
  .glass-dock::-webkit-scrollbar{display:none}
  .glass-dock{
    pointer-events:auto;
    position:relative;display:flex;align-items:center;
    padding:5px;border-radius:999px;
    background:rgba(24,27,36,0.68);
    border:1px solid rgba(255,255,255,0.2);
    box-shadow:inset 0 1px 0 rgba(255,255,255,0.28),0 10px 30px rgba(0,0,0,0.55);
    backdrop-filter:blur(14px) saturate(160%);
    -webkit-backdrop-filter:blur(14px) saturate(160%);
    max-width:calc(100vw - 74px);overflow-x:auto;scrollbar-width:none;
  }
  .nav-pill{
    position:absolute;top:5px;left:5px;height:calc(100% - 10px);
    border-radius:999px;
    background:linear-gradient(145deg,rgba(255,255,255,0.22),rgba(255,255,255,0.09));
    border:1px solid rgba(255,255,255,0.28);
    box-shadow:inset 0 1px 0 rgba(255,255,255,0.38);
    transition:transform .32s cubic-bezier(.22,1.22,.36,1),width .28s cubic-bezier(.22,1,.36,1);
    pointer-events:none;will-change:transform,width;
  }
  .dock-btn{
    position:relative;z-index:1;
    background:transparent;border:none;box-shadow:none;
    color:rgba(225,232,250,0.68);
    display:flex;flex-direction:column;align-items:center;justify-content:center;
    gap:2px;padding:7px 14px;border-radius:999px;flex:0 0 auto;
    font-size:.7rem;font-weight:600;white-space:nowrap;cursor:pointer;
    transition:color .2s ease;
  }
  .dock-btn span.ic{font-size:1.05rem;line-height:1}
  .dock-btn.active{color:#fff}
  .dock-btn:active{transform:scale(.92)}
  .dock-fab{
    pointer-events:auto;
    width:48px;height:48px;border-radius:50%;padding:0;
    display:flex;align-items:center;justify-content:center;font-size:1.15rem;
    background:rgba(24,27,36,0.72);
    border:1px solid rgba(255,255,255,0.22);
    box-shadow:inset 0 1px 0 rgba(255,255,255,0.28),0 10px 26px rgba(0,0,0,0.5);
    backdrop-filter:blur(14px) saturate(160%);
    -webkit-backdrop-filter:blur(14px) saturate(160%);
  }

  .feat-subtabs{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px}
  .feat-subbtn{padding:7px 14px;border-radius:999px;font-size:.82rem;font-weight:600;background:rgba(255,255,255,0.06);border:1px solid rgba(255,255,255,0.14);color:var(--text)}
  .feat-subbtn.active{background:linear-gradient(135deg,#6366f1,#3b82f6);border-color:rgba(255,255,255,0.3);color:#fff}
  .cmd-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px;margin-top:10px}
  .cmd-card{background:rgba(255,255,255,0.045);border:1px solid rgba(255,255,255,0.1);border-radius:14px;padding:11px 12px;display:flex;flex-direction:column;gap:6px}
  .cmd-head{display:flex;justify-content:space-between;align-items:flex-start;gap:6px}
  .cmd-name{font-family:ui-monospace,monospace;font-size:.86rem;font-weight:700;color:#c7d2fe;word-break:break-word}
  .cmd-cog{font-size:.68rem;padding:2px 7px;border-radius:999px;background:rgba(99,102,241,0.18);color:#c7d2fe;border:1px solid rgba(99,102,241,0.3);white-space:nowrap}
  .cmd-desc{font-size:.76rem;color:var(--muted);line-height:1.35}
  .cmd-alias{font-size:.7rem;color:#93c5fd;font-family:ui-monospace,monospace}
  .json-list{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px}
  .json-chip{padding:5px 10px;border-radius:10px;font-size:.75rem;font-family:ui-monospace,monospace;background:rgba(255,255,255,0.06);border:1px solid rgba(255,255,255,0.12);color:var(--text);cursor:pointer}
  .json-chip.active{background:rgba(59,130,246,0.28);border-color:#60a5fa;color:#fff}
  .json-chip.locked{opacity:.55;cursor:not-allowed}


  .dc-shot{background:#313338;border:1px solid rgba(255,255,255,0.12);border-radius:14px;overflow:hidden;font-family:system-ui,-apple-system,sans-serif;color:#dbdee1;margin-top:10px}
  .dc-top{background:#2b2d31;padding:10px 14px;display:flex;justify-content:space-between;align-items:center;gap:8px;border-bottom:1px solid #1e1f22;flex-wrap:wrap}
  .dc-top-title{font-weight:700;font-size:.92rem;color:#f2f3f5}
  .dc-top-meta{font-size:.72rem;color:#949ba4}
  .dc-msgs{padding:12px 14px;display:flex;flex-direction:column;gap:12px;max-height:520px;overflow-y:auto}
  .dc-msg{display:flex;gap:12px;align-items:flex-start}
  .dc-av{width:40px;height:40px;border-radius:50%;flex:0 0 40px;object-fit:cover;background:#5865f2;display:flex;align-items:center;justify-content:center;color:#fff;font-weight:700;font-size:1rem}
  .dc-body{min-width:0;flex:1}
  .dc-reply{font-size:.74rem;color:#949ba4;margin-bottom:2px;display:flex;gap:5px;align-items:center;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .dc-reply::before{content:"↳";color:#4e5058;font-weight:700}
  .dc-head{display:flex;align-items:baseline;gap:6px;flex-wrap:wrap}
  .dc-name{font-weight:600;font-size:.9rem}
  .dc-bot{background:#5865f2;color:#fff;font-size:.6rem;font-weight:700;padding:1px 5px;border-radius:4px;letter-spacing:.3px;align-self:center}
  .dc-time{font-size:.7rem;color:#949ba4}
  .dc-text{font-size:.88rem;line-height:1.38;white-space:pre-wrap;word-break:break-word;margin-top:2px;color:#dbdee1}
  .dc-embed{margin-top:6px;background:#2b2d31;border-left:4px solid #5865f2;border-radius:4px;padding:8px 10px;max-width:460px}
  .dc-embed-t{font-weight:700;font-size:.84rem;color:#f2f3f5;margin-bottom:3px}
  .dc-embed-d{font-size:.8rem;color:#dbdee1;white-space:pre-wrap;word-break:break-word}
  .dc-att-img{margin-top:6px;max-width:100%;max-height:260px;border-radius:8px;border:1px solid #1e1f22;display:block}
  .dc-att-file{margin-top:5px;display:inline-block;background:#2b2d31;border:1px solid #1e1f22;border-radius:6px;padding:5px 9px;font-size:.76rem;color:#00a8fc}
  .dc-reacts{display:flex;flex-wrap:wrap;gap:5px;margin-top:6px}
  .dc-react{background:#2b2d31;border:1px solid #3f4147;border-radius:6px;padding:2px 6px;font-size:.74rem;color:#dbdee1}


  .theme-dots{display:flex;gap:5px;align-items:center}
  .tdot{width:16px;height:16px;border-radius:50%;border:2px solid rgba(255,255,255,0.45);cursor:pointer;padding:0;min-width:0}
  .tdot:hover{transform:scale(1.12)}
  #toast{position:fixed;right:16px;bottom:16px;z-index:200;background:rgba(15,23,42,0.92);border:1px solid rgba(255,255,255,0.22);color:#fff;padding:10px 14px;border-radius:12px;font-size:.82rem;box-shadow:0 8px 24px rgba(0,0,0,0.45);opacity:0;transform:translateY(10px);transition:opacity .2s,transform .2s;pointer-events:none;max-width:300px}
  #toast.show{opacity:1;transform:translateY(0)}
  .act-log{font-family:ui-monospace,monospace;font-size:.74rem;color:var(--muted);max-height:130px;overflow-y:auto;display:flex;flex-direction:column;gap:4px}

</style>
</head>
<body>

<header>
  <h1>🍵 Quán Trà • Dashboard</h1>
  <div class="row" style="margin:0;align-items:center">
    <div class="theme-dots" title="Đổi màu chủ đề">
      <button class="tdot" style="background:#6366f1" onclick="setAccent('#6366f1','#3b82f6')" title="Indigo"></button>
      <button class="tdot" style="background:#10b981" onclick="setAccent('#10b981','#06b6d4')" title="Emerald"></button>
      <button class="tdot" style="background:#f43f5e" onclick="setAccent('#f43f5e','#fb7185')" title="Rose"></button>
      <button class="tdot" style="background:#f59e0b" onclick="setAccent('#f59e0b','#eab308')" title="Amber"></button>
    </div>
    <span class="badge" id="botName">Đang tải...</span>
    <button class="sec" onclick="refresh()" style="padding:5px 10px;font-size:.8rem">🔄</button>
  </div>
</header>

<div class="dock-wrap">
  <nav class="glass-dock" id="glassDock">
    <div class="nav-pill" id="navPill"></div>
    <button class="dock-btn active" data-tab="overview" onclick="openTab('overview',this)"><span class="ic">📊</span><span>Tổng quan</span></button>
    <button class="dock-btn" data-tab="manage" onclick="openTab('manage',this)"><span class="ic">🛠️</span><span>Quản lý Bot</span></button>
    <button class="dock-btn" data-tab="features" onclick="openTab('features',this)"><span class="ic">✨</span><span>Tính năng</span></button>
    <button class="dock-btn" data-tab="tools" onclick="openTab('tools',this)"><span class="ic">🧰</span><span>Lệnh & Tìm User</span></button>
    <button class="dock-btn" data-tab="termux" onclick="openTab('termux',this)"><span class="ic">💻</span><span>Termux</span></button>
    <button class="dock-btn" data-tab="servers" onclick="openTab('servers',this)"><span class="ic">🏠</span><span>Server & Tin nhắn</span></button>
    <button class="dock-btn" data-tab="github" onclick="openTab('github',this)"><span class="ic">🐙</span><span>GitHub & Bảo mật</span></button>
  </nav>
  <button class="dock-fab" onclick="refresh()" title="Làm mới">🔄</button>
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
  <div class="two" style="margin-top:12px">
    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
        <h2 style="margin:0">📝 Ghi chú nhanh</h2>
        <button class="sec" style="padding:3px 9px;font-size:.74rem" onclick="clearNote()">Xóa</button>
      </div>
      <textarea id="quickNote" rows="4" placeholder="Lưu nhanh Channel ID, User ID, việc cần làm... (tự lưu trên máy này)" oninput="saveNote()" style="width:100%;font-size:.8rem"></textarea>
    </div>
    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
        <h2 style="margin:0">📜 Nhật ký thao tác</h2>
        <button class="sec" style="padding:3px 9px;font-size:.74rem" onclick="clearActLog()">Xóa</button>
      </div>
      <div id="actLog" class="act-log"><div>Chưa có thao tác nào.</div></div>
    </div>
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
    <h2>📦 Auto-Apply File (.zip / .py)</h2>
    <div class="row">
      <input type="file" id="applyFile" accept=".zip,.py" multiple>
      <button class="ok" onclick="uploadApply()">⬆️ Upload & Tự Reload</button>
    </div>
    <div class="log" id="applyLog">Chọn 1 hoặc nhiều file .zip / .py — tự giải nén, tự bỏ qua .json và tự reload cog luôn!</div>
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

<!-- FEATURES: ALL BOT COMMANDS & JSON CONFIGS -->
<div class="pane" id="pane-features">
  <div class="card">
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px">
      <h3 style="margin:0">✨ Tất cả tính năng của Bot</h3>
      <span class="badge" id="featStats">Đang chờ tải...</span>
    </div>
    <div class="feat-subtabs">
      <button class="feat-subbtn active" id="subBtnCmds" onclick="switchFeatSub('cmds')">🧩 Tất cả Lệnh & Cog</button>
      <button class="feat-subbtn" id="subBtnJson" onclick="switchFeatSub('json')">📁 Cấu hình JSON (json/)</button>
    </div>

    <!-- SUB: COMMANDS -->
    <div id="featSubCmds">
      <div class="card" style="background:rgba(15,23,42,0.55);margin-bottom:10px">
        <div class="row" style="margin:0;align-items:center">
          <input id="quickCmdIn" placeholder="Chọn lệnh bên dưới hoặc gõ lệnh (vd: status, pin, ship @a @b, help)..." style="flex:2;min-width:200px">
          <input id="quickCmdCh" placeholder="Channel ID (tuỳ chọn)" style="flex:1;min-width:140px">
          <label style="display:flex;align-items:center;gap:5px;font-size:.78rem;white-space:nowrap">
            <input type="checkbox" id="quickCmdReal" style="width:auto"> Gửi thật ra Discord
          </label>
          <button onclick="runQuickCmd()">▶ Chạy</button>
        </div>
        <pre id="quickCmdOut" style="display:none;margin:8px 0 0;max-height:220px;overflow:auto;font-size:.78rem"></pre>
      </div>

      <div class="row" style="margin-bottom:6px">
        <input id="cmdSearch" placeholder="🔍 Tìm lệnh, alias, mô tả hoặc cog..." oninput="renderCmds()" style="flex:2;min-width:190px">
        <select id="cmdCogFilter" onchange="renderCmds()" style="flex:1;min-width:150px">
          <option value="">Tất cả Cogs</option>
        </select>
        <button class="sec" onclick="loadAllCommands(true)">🔄 Đồng bộ</button>
      </div>
      <div id="cmdCount" style="font-size:.76rem;color:var(--muted);margin-bottom:4px"></div>
      <div class="cmd-grid" id="cmdGrid"></div>
    </div>

    <!-- SUB: JSON CONFIGS -->
    <div id="featSubJson" style="display:none">
      <div class="row" style="margin-bottom:8px;align-items:center">
        <span style="font-size:.78rem;color:var(--muted)">Chọn file cấu hình trong <code>json/</code> (tự chặn file chứa mật khẩu/token):</span>
        <button class="sec" onclick="loadJsonList()">🔄 Tải danh sách</button>
      </div>
      <div class="json-list" id="jsonFileList"></div>
      <div id="jsonEditorWrap" style="display:none">
        <div class="row" style="margin-bottom:6px;align-items:center">
          <strong id="jsonCurName" style="font-family:ui-monospace,monospace;font-size:.86rem;color:#c7d2fe"></strong>
          <button class="sec" onclick="formatJsonEditor()">✨ Định dạng</button>
          <button class="sec" onclick="reloadCurrentJson()">↩ Tải lại</button>
          <button onclick="saveCurrentJson()">💾 Lưu cấu hình</button>
        </div>
        <textarea id="jsonEditor" rows="14" style="width:100%;font-family:ui-monospace,monospace;font-size:.78rem;line-height:1.4"></textarea>
        <div id="jsonMsg" style="font-size:.78rem;margin-top:6px;color:var(--muted)"></div>
      </div>
    </div>
  </div>
</div>

<!-- TOOLS: FIND USER & RUN COMMAND -->
<div id="pane-tools" class="pane">
  <div class="two">
    <div class="card">
      <h2>🔎 Tìm User ID (username / ID)</h2>
      <div class="row">
        <input id="findQuery" placeholder="Username, tên hiển thị hoặc ID" onkeydown="if(event.key==='Enter')findUser()">
        <button onclick="findUser()">Tìm</button>
      </div>
      <div id="findOut" class="log">Nhập tên hoặc ID để tra cứu ngay.</div>
    </div>

    <div class="card">
      <h2>🤖 Chạy lệnh bot trên Dashboard</h2>
      <div class="row">
        <input id="cmdInput" placeholder="vd: ping, status, shards, angi, boi ngủ?" onkeydown="if(event.key==='Enter')runBotCmd()">
        <button class="ok" onclick="runBotCmd()">▶ Chạy</button>
      </div>
      <div class="row">
        <button class="sec sm" onclick="quickCmd('ping')">ping</button>
        <button class="sec sm" onclick="quickCmd('status')">status</button>
        <button class="sec sm" onclick="quickCmd('shards')">shards</button>
        <button class="sec sm" onclick="quickCmd('angi')">angi</button>
        <button class="sec sm" onclick="quickCmd('nhanpham')">nhanpham</button>
        <button class="sec sm" onclick="quickCmd('future')">future</button>
      </div>
      <div class="row" style="align-items:center;margin-bottom:4px">
        <input id="cmdChannelId" placeholder="Channel ID (chỉ cần nếu tick gửi thật)">
      </div>
      <label style="font-size:.82rem;color:var(--muted);display:flex;align-items:center;gap:6px;cursor:pointer">
        <input type="checkbox" id="cmdSendReal" style="flex:0;min-width:auto"> Gửi kết quả thật lên kênh Discord
      </label>
      <div class="term" id="cmdOut">Nhập lệnh (có hoặc không có t!) rồi bấm Chạy.</div>
    </div>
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
      <button onclick="captureSnapshot()" style="background:linear-gradient(135deg,#5865f2,#3b82f6)">📸 Chụp ảnh Discord</button>
      <button class="bad" onclick="purgeMessages()">Xóa hàng loạt</button>
    </div>
    <div id="msgList" class="scroll"></div>
  </div>

  <div class="card" style="margin-top:12px" id="snapCard">
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
      <h2 style="margin:0">📸 Ảnh chụp kênh Discord</h2>
      <div class="row" style="margin:0">
        <button class="sec" onclick="captureSnapshot()">🔄 Chụp lại</button>
        <button id="btnDlSnap" onclick="downloadSnapshotPNG()" style="display:none;background:linear-gradient(135deg,#22c55e,#16a34a)">💾 Tải ảnh PNG</button>
      </div>
    </div>
    <div id="snapStatus" style="font-size:.78rem;color:var(--muted);margin-top:6px">Nhập Channel ID phía trên rồi nhấn <b>📸 Chụp ảnh Discord</b> để bot chụp lại tin nhắn, avatar, user và embed.</div>
    <div id="snapPreview"></div>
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

<div id="toast"></div>
<script>
const TOKEN = new URLSearchParams(location.search).get("token") || "";
let autoOn = true;
const hdr = () => ({"X-Dash-Token": TOKEN, "Content-Type": "application/json"});

function movePill(btn){
  const pill = document.getElementById("navPill");
  const dock = document.getElementById("glassDock");
  if(!pill || !dock || !btn) return;
  pill.style.width = btn.offsetWidth + "px";
  pill.style.transform = `translateX(${btn.offsetLeft - 5}px)`;
}
function openTab(id, el){
  document.querySelectorAll(".dock-btn").forEach(t=>t.classList.remove("active"));
  document.querySelectorAll(".pane").forEach(p=>p.classList.remove("active"));
  const targetBtn = el || document.querySelector(`.dock-btn[data-tab="${id}"]`);
  if(targetBtn){ targetBtn.classList.add("active"); movePill(targetBtn); }
  document.getElementById("pane-"+id).classList.add("active");
  if(id==="features" && !window._featLoaded){ window._featLoaded=true; loadAllCommands(false); }
  window.scrollTo({top:0, behavior:"smooth"});
}
window.addEventListener("load", ()=>movePill(document.querySelector(".dock-btn.active")));
window.addEventListener("resize", ()=>movePill(document.querySelector(".dock-btn.active")));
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



async function uploadApply(){
  const input = document.getElementById("applyFile");
  const log = document.getElementById("applyLog");
  if(!input.files || !input.files.length){
    log.textContent = "Chọn ít nhất 1 file .zip hoặc .py trước nhé.";
    return;
  }
  log.textContent = "⏳ Đang upload & auto-apply...";
  const fd = new FormData();
  for(const f of input.files) fd.append("file", f);
  const r = await fetch("/dash/api/apply?token=" + encodeURIComponent(TOKEN), {
    method: "POST",
    headers: {"X-Dash-Token": TOKEN},
    body: fd
  });
  const d = await r.json();
  if(!d.ok){ log.textContent = "❌ " + d.error; return; }
  let lines = [`✅ Cập nhật ${d.saved.length} file: ${d.saved.join(", ") || "Không có"}`];
  if(d.reloaded.length) lines.push(`🔄 Đã reload: ${d.reloaded.join(", ")}`);
  if(d.failed.length) lines.push(`❌ Lỗi: ${d.failed.join(" | ")}`);
  if(d.skipped.length) lines.push(`⏭️ Bỏ qua: ${d.skipped.join(", ")}`);
  log.textContent = lines.join("\n");
  input.value = "";
  refresh();
}

async function findUser(){
  const q = document.getElementById("findQuery").value.trim();
  const box = document.getElementById("findOut");
  if(!q) return;
  box.textContent = "Đang tìm...";
  const d = await api("/dash/api/finduser", {method:"POST", body:JSON.stringify({query:q})});
  if(!d.ok){ box.textContent = "❌ " + d.error; return; }
  if(!d.users || !d.users.length){ box.textContent = "Không tìm thấy user nào khớp với " + q; return; }
  box.innerHTML = d.users.map(u=>
    `<div class="item">
      <div style="display:flex;align-items:center;gap:8px">
        ${u.avatar?`<img src="${esc(u.avatar)}" style="width:32px;height:32px;border-radius:50%">`:""}
        <div>
          <strong>${esc(u.display_name)}</strong> ${u.bot?"🤖":""}<br>
          <small style="color:var(--muted)">@${esc(u.name)} • ID: <code>${u.id}</code>${u.mutual_count!=null?" • "+u.mutual_count+" sv chung":""}</small>
        </div>
      </div>
      <button class="sec sm" onclick="navigator.clipboard.writeText('${u.id}');this.textContent='Đã copy';setTimeout(()=>this.textContent='Copy ID',1200)">Copy ID</button>
    </div>`
  ).join("");
}

function quickCmd(c){
  document.getElementById("cmdInput").value = c;
  runBotCmd();
}

async function runBotCmd(){
  const raw = document.getElementById("cmdInput").value.trim();
  const out = document.getElementById("cmdOut");
  if(!raw) return;
  const send_real = document.getElementById("cmdSendReal").checked;
  const channel_id = document.getElementById("cmdChannelId").value.trim();
  out.textContent = "⏳ Đang chạy: " + raw;
  const d = await api("/dash/api/runcmd", {
    method:"POST",
    body:JSON.stringify({command:raw, send_real, channel_id})
  });
  if(!d.ok){ out.textContent = "❌ " + d.error; return; }
  out.textContent = d.output || "(Lệnh đã chạy nhưng không có nội dung trả về.)";
}

refresh();
setInterval(()=>{ if(autoOn) refresh(); }, 10000);

let _allCmds = [], _allSlash = [], _curJson = "";
function switchFeatSub(which){
  document.getElementById("subBtnCmds").classList.toggle("active", which==="cmds");
  document.getElementById("subBtnJson").classList.toggle("active", which==="json");
  document.getElementById("featSubCmds").style.display = which==="cmds" ? "" : "none";
  document.getElementById("featSubJson").style.display = which==="json" ? "" : "none";
  if(which==="json" && !window._jsonLoaded){ window._jsonLoaded=true; loadJsonList(); }
}
async function loadAllCommands(force){
  const st = document.getElementById("featStats");
  st.textContent = "Đang tải...";
  const d = await api("/dash/api/commands");
  if(!d.ok){ st.textContent = "Lỗi tải lệnh"; return; }
  _allCmds = d.commands || [];
  _allSlash = d.slash_commands || [];
  const cogs = [...new Set(_allCmds.map(c=>c.cog || "Khác"))].sort();
  const sel = document.getElementById("cmdCogFilter");
  const prev = sel.value;
  sel.innerHTML = `<option value="">Tất cả Cogs (${cogs.length})</option>` + cogs.map(g=>`<option value="${esc(g)}">${esc(g)}</option>`).join("");
  if(cogs.includes(prev)) sel.value = prev;
  st.textContent = `${cogs.length} Cogs • ${_allCmds.length} Lệnh • ${_allSlash.length} Slash`;
  renderCmds();
}
function renderCmds(){
  const q = (document.getElementById("cmdSearch").value || "").trim().toLowerCase();
  const cog = document.getElementById("cmdCogFilter").value;
  const list = _allCmds.filter(c=>{
    if(cog && (c.cog||"Khác") !== cog) return false;
    if(!q) return true;
    const hay = [c.name, (c.aliases||[]).join(" "), c.help||"", c.cog||"", c.signature||""].join(" ").toLowerCase();
    return hay.includes(q);
  });
  document.getElementById("cmdCount").textContent = `Hiển thị ${list.length} / ${_allCmds.length} lệnh prefix` + (_allSlash.length ? ` (+${_allSlash.length} slash)` : "");
  const grid = document.getElementById("cmdGrid");
  if(!list.length){ grid.innerHTML = `<div style="color:var(--muted);font-size:.82rem">Không tìm thấy lệnh khớp.</div>`; return; }
  grid.innerHTML = list.map(c=>{
    const sig = c.signature ? " " + c.signature : "";
    const aliases = (c.aliases && c.aliases.length) ? `<div class="cmd-alias">alias: ${esc(c.aliases.join(", "))}</div>` : "";
    const desc = c.help ? esc(c.help.slice(0, 140)) : "Không có mô tả";
    const fillVal = (c.name + (c.signature ? " " : "")).replace(/'/g, "\\'");
    return `<div class="cmd-card">
      <div class="cmd-head">
        <div class="cmd-name">t!${esc(c.name)}${esc(sig)}</div>
        <span class="cmd-cog">${esc(c.cog||"Khác")}</span>
      </div>
      ${aliases}
      <div class="cmd-desc">${desc}</div>
      <div style="margin-top:auto;display:flex;gap:6px">
        <button class="sec" style="padding:4px 10px;font-size:.74rem" onclick="pickQuickCmd('${fillVal}')">Chọn</button>
        <button style="padding:4px 10px;font-size:.74rem" onclick="pickQuickCmd('${fillVal}', true)">▶ Chạy</button>
      </div>
    </div>`;
  }).join("");
}
function pickQuickCmd(cmdStr, runNow=false){
  const inp = document.getElementById("quickCmdIn");
  inp.value = cmdStr;
  inp.focus();
  window.scrollTo({top:0, behavior:"smooth"});
  if(runNow) runQuickCmd();
}
async function runQuickCmd(){
  const raw = document.getElementById("quickCmdIn").value.trim();
  const out = document.getElementById("quickCmdOut");
  if(!raw) return;
  out.style.display = "";
  out.textContent = "Đang chạy lệnh...";
  const d = await api("/dash/api/runcmd", {
    method:"POST",
    body: JSON.stringify({
      command: raw,
      channel_id: document.getElementById("quickCmdCh").value.trim(),
      send_real: document.getElementById("quickCmdReal").checked
    })
  });
  if(!d.ok){ out.textContent = "❌ " + (d.error || "Lỗi chạy lệnh"); return; }
  out.textContent = d.output || d.message || "✅ Đã thực thi lệnh (không có nội dung trả về).";
}
async function loadJsonList(){
  const el = document.getElementById("jsonFileList");
  el.innerHTML = `<span style="font-size:.78rem;color:var(--muted)">Đang tải danh sách...</span>`;
  const d = await api("/dash/api/json_files");
  if(!d.ok){ el.innerHTML = `<span style="color:#f87171">${esc(d.error||"Lỗi")}</span>`; return; }
  el.innerHTML = (d.files||[]).map(f=>{
    const cls = f.sensitive ? "json-chip locked" : ("json-chip" + (f.name===_curJson?" active":""));
    const title = f.sensitive ? "Bị khoá bảo mật" : `${f.size} B`;
    const clk = f.sensitive ? "" : `onclick="openJsonFile('${esc(f.name)}')"`;
    return `<button class="${cls}" title="${esc(title)}" ${clk}>${f.sensitive?"🔒 ":""}${esc(f.name)} <span style="opacity:.65">(${f.size}B)</span></button>`;
  }).join("");
}
async function openJsonFile(name){
  _curJson = name;
  document.getElementById("jsonEditorWrap").style.display = "";
  document.getElementById("jsonCurName").textContent = "json/" + name;
  document.getElementById("jsonMsg").textContent = "Đang đọc...";
  const d = await api("/dash/api/json_file/" + encodeURIComponent(name));
  if(!d.ok){ document.getElementById("jsonMsg").textContent = "❌ " + (d.error||"Không đọc được"); return; }
  document.getElementById("jsonEditor").value = d.content || "{}";
  document.getElementById("jsonMsg").textContent = `Đã tải (${d.size}B). Nhớ nhấn Lưu sau khi sửa.`;
  loadJsonList();
}
function reloadCurrentJson(){ if(_curJson) openJsonFile(_curJson); }
function formatJsonEditor(){
  const ed = document.getElementById("jsonEditor");
  try { ed.value = JSON.stringify(JSON.parse(ed.value), null, 2); document.getElementById("jsonMsg").textContent = "✨ Đã định dạng JSON hợp lệ."; }
  catch(e){ document.getElementById("jsonMsg").textContent = "❌ Lỗi JSON: " + e.message; }
}
async function saveCurrentJson(){
  if(!_curJson) return;
  const content = document.getElementById("jsonEditor").value;
  try { JSON.parse(content); }
  catch(e){ document.getElementById("jsonMsg").textContent = "❌ JSON chưa hợp lệ, chưa lưu: " + e.message; return; }
  const d = await api("/dash/api/json_file/" + encodeURIComponent(_curJson), {
    method:"POST", body: JSON.stringify({content})
  });
  document.getElementById("jsonMsg").textContent = d.ok ? ("✅ Đã lưu json/" + _curJson + " (đã tạo bản sao lưu .bak).") : ("❌ " + (d.error||"Lỗi lưu"));
  if(d.ok) loadJsonList();
}


let _lastSnap = null;
function proxyImg(url){
  if(!url) return "";
  return "/dash/api/img_proxy?url=" + encodeURIComponent(url) + "&token=" + encodeURIComponent(TOKEN);
}
async function captureSnapshot(){
  const cid = (document.getElementById("viewChId").value || "").trim();
  const limit = document.getElementById("viewLimit").value || "15";
  const st = document.getElementById("snapStatus");
  const pv = document.getElementById("snapPreview");
  const dlBtn = document.getElementById("btnDlSnap");
  if(!cid){ st.textContent = "⚠️ Nhập Channel ID trước khi chụp."; return; }
  st.textContent = "📸 Đang chụp tin nhắn từ Discord...";
  pv.innerHTML = "";
  dlBtn.style.display = "none";
  const d = await api(`/dash/api/snapshot/${encodeURIComponent(cid)}?limit=${encodeURIComponent(limit)}`);
  if(!d.ok){ st.textContent = "❌ " + (d.error || "Không chụp được kênh"); return; }
  _lastSnap = d;
  dlBtn.style.display = "";
  st.textContent = `Đã chụp ${d.messages.length} tin nhắn từ #${d.channel.name} (${d.guild.name}) lúc ${d.captured_at}.`;
  renderSnapshotDOM(d);
}
function renderSnapshotDOM(d){
  const pv = document.getElementById("snapPreview");
  const msgsHtml = (d.messages || []).map(m=>{
    const av = m.avatar_url
      ? `<img class="dc-av" src="${esc(proxyImg(m.avatar_url))}" alt="" onerror="this.style.display='none'">`
      : `<div class="dc-av">${esc((m.author_name||"?")[0].toUpperCase())}</div>`;
    const reply = m.reply_to
      ? `<div class="dc-reply"><strong style="color:#dbdee1">${esc(m.reply_to.author)}</strong> ${esc((m.reply_to.content||"").slice(0,90))}</div>`
      : "";
    const botBadge = m.bot ? `<span class="dc-bot">APP</span>` : "";
    const text = m.content ? `<div class="dc-text">${esc(m.content)}</div>` : "";
    const embeds = (m.embeds || []).map(em=>`<div class="dc-embed" style="border-left-color:${esc(em.color||'#5865f2')}">
      ${em.title ? `<div class="dc-embed-t">${esc(em.title)}</div>` : ""}
      ${em.description ? `<div class="dc-embed-d">${esc(em.description)}</div>` : ""}
    </div>`).join("");
    const atts = (m.attachments || []).map(a=> a.is_image
      ? `<img class="dc-att-img" src="${esc(proxyImg(a.url))}" alt="${esc(a.filename)}">`
      : `<div class="dc-att-file">📎 ${esc(a.filename)}</div>`
    ).join("");
    const reacts = (m.reactions && m.reactions.length)
      ? `<div class="dc-reacts">${m.reactions.map(r=>`<span class="dc-react">${esc(r.emoji)} ${r.count}</span>`).join("")}</div>`
      : "";
    return `<div class="dc-msg">${av}<div class="dc-body">${reply}
      <div class="dc-head"><span class="dc-name" style="color:${esc(m.role_color||'#f2f3f5')}">${esc(m.author_name)}</span>${botBadge}<span class="dc-time">${esc(m.timestamp)}</span></div>
      ${text}${embeds}${atts}${reacts}
    </div></div>`;
  }).join("");
  pv.innerHTML = `<div class="dc-shot">
    <div class="dc-top">
      <div class="dc-top-title"># ${esc(d.channel.name)} <span style="font-weight:400;color:#949ba4">• ${esc(d.guild.name)}</span></div>
      <div class="dc-top-meta">Chụp lúc ${esc(d.captured_at)}</div>
    </div>
    <div class="dc-msgs">${msgsHtml || '<div style="color:#949ba4">Kênh chưa có tin nhắn.</div>'}</div>
  </div>`;
}
function _wrapLines(ctx, text, maxW){
  const out = [];
  for(const para of String(text||"").split("\n")){
    if(!para){ out.push(""); continue; }
    const words = para.split(" ");
    let line = "";
    for(const w of words){
      const test = line ? (line + " " + w) : w;
      if(ctx.measureText(test).width > maxW && line){ out.push(line); line = w; }
      else line = test;
    }
    if(line) out.push(line);
  }
  return out;
}
function _loadImg(src){
  return new Promise(res=>{
    if(!src){ res(null); return; }
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = ()=>res(img);
    img.onerror = ()=>res(null);
    img.src = src;
  });
}
async function downloadSnapshotPNG(){
  if(!_lastSnap) return;
  const st = document.getElementById("snapStatus");
  st.textContent = "⏳ Đang xuất ảnh PNG...";
  const d = _lastSnap;
  const W = 820, PAD = 20, AV = 40, TEXT_X = PAD + AV + 14, MAX_W = W - TEXT_X - PAD;
  const tmp = document.createElement("canvas").getContext("2d");
  tmp.font = "15px system-ui,-apple-system,sans-serif";

  // Preload avatars & image attachments
  const items = [];
  let totalH = 60;
  for(const m of (d.messages || [])){
    const avImg = await _loadImg(m.avatar_url ? proxyImg(m.avatar_url) : "");
    const textLines = m.content ? _wrapLines(tmp, m.content, MAX_W) : [];
    const embBlocks = (m.embeds || []).map(em=>{
      tmp.font = "bold 14px system-ui,sans-serif";
      const tl = em.title ? _wrapLines(tmp, em.title, MAX_W - 28) : [];
      tmp.font = "13px system-ui,sans-serif";
      const dl = em.description ? _wrapLines(tmp, em.description, MAX_W - 28) : [];
      return {color: em.color || "#5865f2", tl, dl, h: 16 + tl.length*19 + dl.length*18 + (tl.length&&dl.length?4:0)};
    });
    tmp.font = "15px system-ui,-apple-system,sans-serif";
    const imgAtts = [];
    for(const a of (m.attachments || [])){
      if(a.is_image){
        const im = await _loadImg(proxyImg(a.url));
        if(im){
          const scale = Math.min(1, 380 / im.width, 220 / im.height);
          imgAtts.push({im, w: Math.round(im.width*scale), h: Math.round(im.height*scale)});
        }
      }
    }
    let bh = 22 + textLines.length * 21;
    if(m.reply_to) bh += 18;
    for(const eb of embBlocks) bh += eb.h + 6;
    for(const ia of imgAtts) bh += ia.h + 8;
    bh = Math.max(bh, AV);
    items.push({m, avImg, textLines, embBlocks, imgAtts, bh});
    totalH += bh + 16;
  }
  totalH += 14;

  const canvas = document.createElement("canvas");
  canvas.width = W * 2; canvas.height = totalH * 2;
  const ctx = canvas.getContext("2d");
  ctx.scale(2, 2);

  // Background
  ctx.fillStyle = "#313338"; ctx.fillRect(0, 0, W, totalH);
  // Header bar
  ctx.fillStyle = "#2b2d31"; ctx.fillRect(0, 0, W, 48);
  ctx.fillStyle = "#1e1f22"; ctx.fillRect(0, 48, W, 1);
  ctx.fillStyle = "#f2f3f5"; ctx.font = "bold 16px system-ui,sans-serif";
  ctx.fillText(`# ${d.channel.name}  •  ${d.guild.name}`, PAD, 30);
  ctx.fillStyle = "#949ba4"; ctx.font = "12px system-ui,sans-serif";
  const mt = `Chụp lúc ${d.captured_at}`;
  ctx.fillText(mt, W - PAD - ctx.measureText(mt).width, 29);

  let y = 62;
  for(const it of items){
    const {m, avImg, textLines, embBlocks, imgAtts, bh} = it;
    // Avatar
    ctx.save();
    ctx.beginPath(); ctx.arc(PAD + AV/2, y + AV/2, AV/2, 0, Math.PI*2); ctx.closePath(); ctx.clip();
    if(avImg){ ctx.drawImage(avImg, PAD, y, AV, AV); }
    else {
      ctx.fillStyle = "#5865f2"; ctx.fillRect(PAD, y, AV, AV);
      ctx.fillStyle = "#fff"; ctx.font = "bold 17px system-ui,sans-serif";
      const ch = (m.author_name||"?")[0].toUpperCase();
      ctx.fillText(ch, PAD + AV/2 - ctx.measureText(ch).width/2, y + 26);
    }
    ctx.restore();

    let cy = y;
    if(m.reply_to){
      ctx.fillStyle = "#949ba4"; ctx.font = "12px system-ui,sans-serif";
      ctx.fillText(`↳ ${m.reply_to.author}: ${(m.reply_to.content||"").slice(0,75)}`, TEXT_X, cy + 12);
      cy += 18;
    }
    // Name + BOT + Time
    ctx.fillStyle = m.role_color || "#f2f3f5";
    ctx.font = "bold 15px system-ui,sans-serif";
    ctx.fillText(m.author_name, TEXT_X, cy + 15);
    let nx = TEXT_X + ctx.measureText(m.author_name).width + 7;
    if(m.bot){
      ctx.fillStyle = "#5865f2";
      ctx.fillRect(nx, cy + 3, 30, 14);
      ctx.fillStyle = "#fff"; ctx.font = "bold 9px system-ui,sans-serif";
      ctx.fillText("APP", nx + 5, cy + 13);
      nx += 37;
    }
    ctx.fillStyle = "#949ba4"; ctx.font = "11px system-ui,sans-serif";
    ctx.fillText(m.timestamp, nx, cy + 15);
    cy += 22;

    // Text
    ctx.fillStyle = "#dbdee1"; ctx.font = "15px system-ui,-apple-system,sans-serif";
    for(const line of textLines){ ctx.fillText(line, TEXT_X, cy + 14); cy += 21; }

    // Embeds
    for(const eb of embBlocks){
      ctx.fillStyle = "#2b2d31"; ctx.fillRect(TEXT_X, cy + 2, MAX_W - 10, eb.h);
      ctx.fillStyle = eb.color; ctx.fillRect(TEXT_X, cy + 2, 4, eb.h);
      let ey = cy + 10;
      ctx.fillStyle = "#f2f3f5"; ctx.font = "bold 14px system-ui,sans-serif";
      for(const l of eb.tl){ ctx.fillText(l, TEXT_X + 12, ey + 13); ey += 19; }
      if(eb.tl.length && eb.dl.length) ey += 4;
      ctx.fillStyle = "#dbdee1"; ctx.font = "13px system-ui,sans-serif";
      for(const l of eb.dl){ ctx.fillText(l, TEXT_X + 12, ey + 12); ey += 18; }
      cy += eb.h + 6;
    }

    // Image attachments
    for(const ia of imgAtts){
      ctx.drawImage(ia.im, TEXT_X, cy + 2, ia.w, ia.h);
      cy += ia.h + 8;
    }
    y += bh + 16;
  }

  const a = document.createElement("a");
  a.download = `discord_${d.channel.name}_${Date.now()}.png`;
  a.href = canvas.toDataURL("image/png");
  a.click();
  st.textContent = `✅ Đã tải ảnh PNG (${d.messages.length} tin nhắn từ #${d.channel.name}).`;
}


function showToast(msg){
  const el = document.getElementById("toast");
  if(!el) return;
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(window._toastT);
  window._toastT = setTimeout(()=>el.classList.remove("show"), 2600);
}
function setAccent(c1, c2){
  document.documentElement.style.setProperty("--accent", c1);
  document.documentElement.style.setProperty("--accent2", c2);
  try { localStorage.setItem("qt_accent", JSON.stringify([c1, c2])); } catch(e){}
  showToast("🎨 Đã đổi màu chủ đề.");
}
function saveNote(){
  try { localStorage.setItem("qt_note", document.getElementById("quickNote").value); } catch(e){}
}
function clearNote(){
  document.getElementById("quickNote").value = "";
  saveNote();
  showToast("🧹 Đã xóa ghi chú.");
}
function addActLog(msg){
  const el = document.getElementById("actLog");
  if(!el) return;
  const ts = new Date().toLocaleTimeString("vi-VN", {hour12:false});
  const arr = JSON.parse(sessionStorage.getItem("qt_act") || "[]");
  arr.unshift(`[${ts}] ${msg}`);
  if(arr.length > 25) arr.pop();
  sessionStorage.setItem("qt_act", JSON.stringify(arr));
  el.innerHTML = arr.map(x=>`<div>${esc(x)}</div>`).join("");
}
function clearActLog(){
  sessionStorage.removeItem("qt_act");
  const el = document.getElementById("actLog");
  if(el) el.innerHTML = "<div>Chưa có thao tác nào.</div>";
}
window.addEventListener("load", ()=>{
  try {
    const a = JSON.parse(localStorage.getItem("qt_accent") || "null");
    if(a && a.length===2){
      document.documentElement.style.setProperty("--accent", a[0]);
      document.documentElement.style.setProperty("--accent2", a[1]);
    }
    const n = localStorage.getItem("qt_note");
    if(n !== null && document.getElementById("quickNote")) document.getElementById("quickNote").value = n;
    const arr = JSON.parse(sessionStorage.getItem("qt_act") || "[]");
    if(arr.length && document.getElementById("actLog"))
      document.getElementById("actLog").innerHTML = arr.map(x=>`<div>${esc(x)}</div>`).join("");
  } catch(e){}
  addActLog("Đã mở Dashboard Quán Trà.");
});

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

    async def ep_finduser(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        body = await self._read_json(request)
        raw = str(body.get("query", "")).strip()
        if not raw:
            return web.json_response({"ok": False, "error": "missing_query"}, status=400)

        results = []
        seen = set()

        def _pack(u: discord.abc.User):
            if u.id in seen:
                return
            seen.add(u.id)
            mutual = sum(1 for g in self.bot.guilds if g.get_member(u.id) is not None)
            results.append({
                "id": str(u.id),
                "name": u.name,
                "display_name": u.display_name,
                "bot": u.bot,
                "avatar": u.display_avatar.url if u.display_avatar else "",
                "mutual_count": mutual,
            })

        cleaned = raw.strip("<@!>")
        if cleaned.isdigit():
            u = self.bot.get_user(int(cleaned))
            if u is None:
                try:
                    u = await self.bot.fetch_user(int(cleaned))
                except discord.HTTPException:
                    u = None
            if u:
                _pack(u)
            return web.json_response({"ok": True, "users": results})

        q = raw.lower().lstrip("@")
        exact, partial = [], []
        checked = set()
        for g in self.bot.guilds:
            for m in g.members:
                if m.id in checked:
                    continue
                checked.add(m.id)
                fields = [m.name.lower(), (getattr(m, "global_name", None) or "").lower(), (m.nick or "").lower(), m.display_name.lower()]
                if q in fields:
                    exact.append(m)
                elif any(q in f for f in fields if f):
                    partial.append(m)
        for u in (exact + partial)[:15]:
            _pack(u)
        return web.json_response({"ok": True, "users": results})

    async def ep_runcmd(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        body = await self._read_json(request)
        raw = str(body.get("command", "")).strip()
        if not raw:
            return web.json_response({"ok": False, "error": "missing_command"}, status=400)
        if raw.startswith(("t!", "t?", ".")):
            raw = raw[2:].strip() if raw.startswith(("t!", "t?")) else raw[1:].strip()
        if not raw:
            return web.json_response({"ok": False, "error": "empty_command"}, status=400)

        parts = raw.split(None, 1)
        cmd_name = parts[0].lower()
        cmd = self.bot.get_command(cmd_name)
        if cmd is None:
            return web.json_response({"ok": False, "error": f"Không tìm thấy lệnh '{cmd_name}'."}, status=404)

        send_real = bool(body.get("send_real", False))
        cid_raw = str(body.get("channel_id", "")).strip()
        channel = None
        if cid_raw.isdigit():
            channel = self.bot.get_channel(int(cid_raw))
        if channel is None:
            for g in self.bot.guilds:
                if g.text_channels:
                    channel = g.text_channels[0]
                    break
        if channel is None:
            return web.json_response({"ok": False, "error": "no_channel_available"}, status=404)

        owner_obj = channel.guild.get_member(OWNER_ID) or self.bot.get_user(OWNER_ID)
        if owner_obj is None:
            try:
                owner_obj = await self.bot.fetch_user(OWNER_ID)
            except discord.HTTPException:
                return web.json_response({"ok": False, "error": "owner_not_found"}, status=404)

        captured = []

        class _DashMsg:
            def __init__(self, ch, author, content):
                self.id = 0
                self.channel = ch
                self.guild = getattr(ch, "guild", None)
                self.author = author
                self.content = content
                self.attachments = []
                self.mentions = []
                self.role_mentions = []
                self.channel_mentions = []
                self.mention_everyone = False
                self.reference = None
                self.created_at = discord.utils.utcnow()
                self._state = ch._state

            async def reply(self, content=None, **kwargs):
                return await _capture_send(content, **kwargs)

            async def delete(self, **kwargs):
                return None

            async def add_reaction(self, *args, **kwargs):
                return None

        async def _capture_send(content=None, **kwargs):
            parts_out = []
            if content:
                parts_out.append(str(content))
            emb = kwargs.get("embed")
            if isinstance(emb, discord.Embed):
                if emb.title:
                    parts_out.append(f"[{emb.title}]")
                if emb.description:
                    parts_out.append(emb.description)
                for f in emb.fields:
                    parts_out.append(f"• {f.name}: {f.value}")
            captured.append("\n".join(parts_out))
            if send_real:
                return await channel.send(content=content, **kwargs)
            return _DashMsg(channel, self.bot.user, str(content or ""))

        fake_msg = _DashMsg(channel, owner_obj, f"t!{raw}")
        ctx = await self.bot.get_context(fake_msg)
        ctx.send = _capture_send
        ctx.reply = _capture_send
        ctx.typing = lambda: _NullAsyncCM()

        class _NullAsyncCM:
            async def __aenter__(self):
                return None
            async def __aexit__(self, *args):
                return False

        try:
            await self.bot.invoke(ctx)
        except Exception as e:
            return web.json_response({"ok": False, "error": f"{type(e).__name__}: {e}"}, status=500)

        return web.json_response({"ok": True, "output": "\n\n".join(captured).strip()})

    async def ep_apply(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        reader = await request.multipart()
        saved, reloaded, failed, skipped = [], [], [], []
        while True:
            part = await reader.next()
            if part is None:
                break
            if part.name != "file" or not part.filename:
                continue
            fname = os.path.basename(part.filename)
            raw = await part.read(decode=False)
            low = fname.lower()

            if low.endswith(".zip"):
                try:
                    zf = zipfile.ZipFile(io.BytesIO(raw))
                except Exception as e:
                    failed.append(f"{fname}: zip không hợp lệ ({e})")
                    continue
                with zf:
                    for info in zf.infolist():
                        if info.is_dir():
                            continue
                        rel = os.path.normpath(info.filename).lstrip("/\\")
                        if rel.startswith("..") or os.path.isabs(rel) or rel.lower().endswith(".json"):
                            skipped.append(info.filename)
                            continue
                        os.makedirs(os.path.dirname(rel) or ".", exist_ok=True)
                        with open(rel, "wb") as f:
                            f.write(zf.read(info.filename))
                        saved.append(rel)
                        if rel.startswith("cogs" + os.sep) and rel.endswith(".py"):
                            ext = "cogs." + os.path.splitext(os.path.basename(rel))[0]
                            try:
                                if ext in self.bot.extensions:
                                    await self.bot.reload_extension(ext)
                                else:
                                    await self.bot.load_extension(ext)
                                reloaded.append(ext)
                            except Exception as e:
                                failed.append(f"{ext} ({e})")
            elif low.endswith(".py"):
                rel = os.path.join("cogs", fname)
                os.makedirs("cogs", exist_ok=True)
                with open(rel, "wb") as f:
                    f.write(raw)
                saved.append(rel)
                ext = "cogs." + os.path.splitext(fname)[0]
                try:
                    if ext in self.bot.extensions:
                        await self.bot.reload_extension(ext)
                    else:
                        await self.bot.load_extension(ext)
                    reloaded.append(ext)
                except Exception as e:
                    failed.append(f"{ext} ({e})")
            else:
                skipped.append(fname)

        if not saved and not failed and not skipped:
            return web.json_response({"ok": False, "error": "Chưa nhận được file nào."}, status=400)
        return web.json_response({
            "ok": True,
            "saved": saved,
            "reloaded": reloaded,
            "failed": failed,
            "skipped": skipped,
        })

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

    _SENSITIVE_JSON = {"mail_accounts.json", "dashboard_config.json", "bot_api_config.json"}

    async def ep_commands(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        cmds = []
        for c in sorted(self.bot.commands, key=lambda x: ((x.cog_name or "Khác"), x.name)):
            if not c.enabled:
                continue
            help_txt = (c.short_doc or c.help or "").strip().splitlines()[0] if (c.short_doc or c.help) else ""
            cmds.append({
                "name": c.name,
                "aliases": list(c.aliases),
                "signature": c.signature or "",
                "help": help_txt,
                "cog": c.cog_name or "Khác",
                "hidden": bool(c.hidden),
            })
        slash = []
        try:
            for sc in self.bot.tree.get_commands():
                slash.append({
                    "name": sc.name,
                    "description": getattr(sc, "description", "") or "",
                })
        except Exception:
            pass
        return web.json_response({"ok": True, "commands": cmds, "slash_commands": slash})

    async def ep_json_files(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        json_dir = "json"
        files = []
        if os.path.isdir(json_dir):
            for name in sorted(os.listdir(json_dir)):
                if not name.endswith(".json"):
                    continue
                fp = os.path.join(json_dir, name)
                if not os.path.isfile(fp):
                    continue
                files.append({
                    "name": name,
                    "size": os.path.getsize(fp),
                    "sensitive": name in self._SENSITIVE_JSON,
                })
        return web.json_response({"ok": True, "files": files})

    async def ep_json_get(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        name = os.path.basename(request.match_info.get("name", ""))
        if not name.endswith(".json"):
            return web.json_response({"ok": False, "error": "invalid_name"}, status=400)
        if name in self._SENSITIVE_JSON:
            return web.json_response({"ok": False, "error": "File bảo mật bị khoá không cho xem qua web."}, status=403)
        fp = os.path.join("json", name)
        if not os.path.isfile(fp):
            return web.json_response({"ok": False, "error": "not_found"}, status=404)
        try:
            with open(fp, "r", encoding="utf-8") as f:
                raw = f.read()
            try:
                raw = json.dumps(json.loads(raw), indent=2, ensure_ascii=False)
            except Exception:
                pass
            return web.json_response({"ok": True, "name": name, "content": raw, "size": os.path.getsize(fp)})
        except Exception as e:
            return web.json_response({"ok": False, "error": str(e)}, status=500)

    async def ep_json_save(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        name = os.path.basename(request.match_info.get("name", ""))
        if not name.endswith(".json"):
            return web.json_response({"ok": False, "error": "invalid_name"}, status=400)
        if name in self._SENSITIVE_JSON:
            return web.json_response({"ok": False, "error": "File bảo mật bị khoá không cho sửa qua web."}, status=403)
        body = await self._read_json(request)
        content = body.get("content", "")
        if not isinstance(content, str):
            return web.json_response({"ok": False, "error": "invalid_content"}, status=400)
        try:
            parsed = json.loads(content)
        except Exception as e:
            return web.json_response({"ok": False, "error": f"JSON lỗi: {e}"}, status=400)
        os.makedirs("json", exist_ok=True)
        fp = os.path.join("json", name)
        try:
            if os.path.isfile(fp):
                shutil.copy2(fp, fp + ".bak")
            with open(fp, "w", encoding="utf-8") as f:
                json.dump(parsed, f, indent=2, ensure_ascii=False)
            return web.json_response({"ok": True, "name": name, "size": os.path.getsize(fp)})
        except Exception as e:
            return web.json_response({"ok": False, "error": str(e)}, status=500)

    async def ep_snapshot(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.json_response({"ok": False, "error": "unauthorized"}, status=401)
        cid = request.match_info.get("channel_id", "")
        if not cid.isdigit():
            return web.json_response({"ok": False, "error": "invalid_channel"}, status=400)
        try:
            limit = max(1, min(40, int(request.query.get("limit", "15"))))
        except ValueError:
            limit = 15
        try:
            ch = self.bot.get_channel(int(cid)) or await self.bot.fetch_channel(int(cid))
            msgs = []
            async for m in ch.history(limit=limit):
                color = "#f2f3f5"
                if isinstance(m.author, discord.Member) and m.author.color and m.author.color.value:
                    color = f"#{m.author.color.value:06x}"
                reply_to = None
                if m.reference and isinstance(m.reference.resolved, discord.Message):
                    rm = m.reference.resolved
                    reply_to = {"author": rm.author.display_name, "content": rm.clean_content[:120]}
                atts = []
                for a in m.attachments:
                    ct = (a.content_type or "").lower()
                    is_img = ct.startswith("image/") or a.filename.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif"))
                    atts.append({"url": a.url, "filename": a.filename, "is_image": is_img})
                embeds = []
                for em in m.embeds:
                    ec = f"#{em.color.value:06x}" if (em.color and em.color.value) else "#5865f2"
                    embeds.append({"title": em.title or "", "description": (em.description or "")[:600], "color": ec})
                reacts = [{"emoji": str(r.emoji), "count": r.count} for r in m.reactions[:8]]
                av = m.author.display_avatar.replace(size=128).url if m.author.display_avatar else ""
                msgs.append({
                    "id": str(m.id),
                    "author_name": m.author.display_name,
                    "username": str(m.author),
                    "author_id": str(m.author.id),
                    "bot": bool(m.author.bot),
                    "avatar_url": av,
                    "role_color": color,
                    "timestamp": m.created_at.strftime("%H:%M %d/%m/%Y"),
                    "content": m.clean_content or "",
                    "reply_to": reply_to,
                    "attachments": atts,
                    "embeds": embeds,
                    "reactions": reacts,
                })
            msgs.reverse()
            g = getattr(ch, "guild", None)
            return web.json_response({
                "ok": True,
                "guild": {"name": g.name if g else "DM", "icon": g.icon.url if (g and g.icon) else ""},
                "channel": {"id": str(ch.id), "name": getattr(ch, "name", str(ch.id))},
                "captured_at": time.strftime("%H:%M:%S %d/%m/%Y"),
                "messages": msgs,
            })
        except Exception as e:
            return web.json_response({"ok": False, "error": str(e)}, status=500)

    async def ep_img_proxy(self, request: web.Request) -> web.Response:
        if not self._check_auth(request):
            return web.Response(status=401, text="unauthorized")
        url = request.query.get("url", "").strip()
        if not url.startswith(("https://cdn.discordapp.com/", "https://media.discordapp.net/")):
            return web.Response(status=403, text="blocked host")
        try:
            import aiohttp
            async with aiohttp.ClientSession() as sess:
                async with sess.get(url, timeout=aiohttp.ClientTimeout(total=8)) as resp:
                    if resp.status != 200:
                        return web.Response(status=resp.status)
                    data = await resp.read()
                    ct = resp.headers.get("Content-Type", "image/png")
                    return web.Response(body=data, content_type=ct.split(";")[0])
        except Exception:
            return web.Response(status=502)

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
            r.add_post("/dash/api/finduser", self.ep_finduser)
            r.add_post("/dash/api/runcmd", self.ep_runcmd)
            r.add_post("/dash/api/apply", self.ep_apply)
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
            r.add_get("/dash/api/commands", self.ep_commands)
            r.add_get("/dash/api/json_files", self.ep_json_files)
            r.add_get("/dash/api/json_file/{name}", self.ep_json_get)
            r.add_post("/dash/api/json_file/{name}", self.ep_json_save)
            r.add_get("/dash/api/snapshot/{channel_id}", self.ep_snapshot)
            r.add_get("/dash/api/img_proxy", self.ep_img_proxy)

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
